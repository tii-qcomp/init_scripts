"""
Initialization script for Tenor-D80.

Author: Giulio Camillo, TII QRC
Version: 1.0
Date: 2026-08-07 (YYYY/DD/MM)

This script sets up the hardware configuration, instrument connections, and quantum
device representation for the Quantum Ware Tenor-D80. Platform-specific constants are defined at
the top; shared boilerplate is delegated to :mod:`init_scripts._common`.
"""

PLATFORM_NAME = "tenorD"        # Used for the data directory and device config file name.
LOAD_CFG_FILE = True           # Set True to load hardware config from the saved JSON file.
from init_scripts.hw_configs.cfg_tenorD import HW_CONFIG_DICT

############################################
# 1. Imports
############################################

from init_scripts._common import (
    logging, time, os, Path, # stdlib
    np, plt, # numeric / visualization
    Instrument, Cluster, qblox, # instruments
    get_datadir, set_datadir, load_settings_onto_instrument,
    # quantify and SCQT
    quantify, qblox_scheduler,
    scqt, cal, meas, generate_calibration_graph,
    QuantumDevice, BasicTransmonElement, TransmonElementPurcell,
    TunableCouplerTransmonElement, FeedlineElement, SuddenNetZeroEdge,
    # OrangeQS / Juice
    grace, MeasurementControl, InstrumentMonitorPublisher,
    new_run_id, register_calibration_graph,
    # helpers
    setup_cluster, setup_device, setup_instrument_coordinator, setup_utilities, setup_logging,
    setup_telemetry, telemetry_connector,
    helper_configure_ladder, helper_defaults, 
)

############################################
# 2. Utilities (created once, reused across initialize() calls)
############################################

instrument_coordinator = setup_instrument_coordinator()
meas_ctrl, nested_meas_ctrl = setup_utilities()

############################################
# 3. Initialization function
############################################

number_of_feedlines = 10
rows = [1,2,3,4,5,6,7,8]
columns = ["A","B","C","D","E","F","G","H","I","J"]

def initialize(
    platform_name: str = PLATFORM_NAME,
    load_cfg_file: bool = LOAD_CFG_FILE,
    load_defaults: bool = True,
) -> QuantumDevice:
    """
    Initialize Tenor-D80 and return the configured QuantumDevice.

    The clusters, instrument coordinator, and measurement controls are shared
    module-level singletons created once on import.  Calling ``initialize()``
    again safely recreates only the QuantumDevice (and its element tree) while
    reusing those existing utilities.

    Args:
        platform_name: Name used for the data directory and device
                       config file (default: ``PLATFORM_NAME``).
        load_cfg_file: When ``True`` the hardware config is loaded from the
                       JSON file in ``$HDW_CNFG_DIR`` if it exists
                       (default: ``LOAD_CFG_FILE``).

    Returns:
        The fully configured :class:`QuantumDevice`.  Qubit elements are
        accessible via ``quantum_device.get_element("q0")`` etc.
    """
    # -- Version checks --
    print(f"scqt version            : {scqt.__version__}")
    print(f"grace version           : {grace.__version__}")
    print(f"quantify version        : {quantify.__version__}")
    print(f"qblox-scheduler ver     : {qblox_scheduler.__version__}")
    print(f"qblox-instruments ver   : {qblox.__version__}")

    # Benchmarking start
    t0 = time.time()

    # -- Logging setup --
    setup_logging(platform_name)
    logger = logging.getLogger(platform_name)

    # -- Data directory --
    _cal_data_dir = Path(os.getenv("CAL_DATA_DIR", Path.home() / "shared" / "Calibration")) / platform_name
    set_datadir(_cal_data_dir)  # Set quantify data directory to the platform-specific calibration directory
    logger.info("Data directory set to: {}".format(get_datadir()))
    print("Data directory set to: {}".format(get_datadir()))

    t1 = time.time()
    logger.info(f"Finished imports and configuration in {t1 - t0:.2f} s")

    # -- Quantum device --
    quantum_device = setup_device(
        platform_name=platform_name,
        meas_ctrl=meas_ctrl,
        nested_meas_ctrl=nested_meas_ctrl,
        instrument_coordinator=instrument_coordinator,
    )

    # Setup Device Hardware Configuration
    _hw_cfg_path = Path(os.environ.get("HDW_CNFG_DIR", Path.home() / "shared" / "device_configs")) / f"{platform_name}_config.json"
    if load_cfg_file and _hw_cfg_path.is_file():
        quantum_device.setup_config(_hw_cfg_path)
    else:
        print('Loading hardware configuration form dictionary')
        quantum_device.setup_config(HW_CONFIG_DICT)
        
    # Explicitly bind instruments — required by SCQT calibration routines
    quantum_device.instr_instrument_coordinator(instrument_coordinator.name)
    quantum_device.instr_measurement_control(meas_ctrl.name)
    quantum_device.instr_nested_measurement_control(nested_meas_ctrl.name)

    # -- Qubit elements --
    for r in rows:
        for i in range(len(columns)):
            quantum_device.add_element(q:=BasicTransmonElement(f"q{columns[i]}{r}"))
            q.visualization.position((i,r))

    # -- Feedline elements --
    for i in range(number_of_feedlines):
        quantum_device.add_element(FeedlineElement(f"f{i+1}"))
    quantum_device.add_connection(quantum_device.get_element("f1"), [quantum_device.get_element(f"q{c}{r}").ports.readout() for r in rows[0:2] for c in columns[0:4]])
    quantum_device.add_connection(quantum_device.get_element("f2"), [quantum_device.get_element(f"q{c}{r}").ports.readout() for r in rows[2:4] for c in columns[0:4]])
    quantum_device.add_connection(quantum_device.get_element("f3"), [quantum_device.get_element(f"q{c}{r}").ports.readout() for r in rows[4:6] for c in columns[0:4]])
    quantum_device.add_connection(quantum_device.get_element("f4"), [quantum_device.get_element(f"q{c}{r}").ports.readout() for r in rows[6:] for c in columns[0:4]])
    quantum_device.add_connection(quantum_device.get_element("f7"), [quantum_device.get_element(f"q{c}{r}").ports.readout() for r in rows[0:2] for c in columns[6:]])
    quantum_device.add_connection(quantum_device.get_element("f8"), [quantum_device.get_element(f"q{c}{r}").ports.readout() for r in rows[2:4] for c in columns[6:]])
    quantum_device.add_connection(quantum_device.get_element("f9"), [quantum_device.get_element(f"q{c}{r}").ports.readout() for r in rows[4:6] for c in columns[6:]])
    quantum_device.add_connection(quantum_device.get_element("f10"), [quantum_device.get_element(f"q{c}{r}").ports.readout() for r in rows[6:] for c in columns[6:]])
    quantum_device.add_connection(quantum_device.get_element("f5"), [quantum_device.get_element(f"q{c}{r}").ports.readout() for r in rows[0:4] for c in columns[4:6]])
    quantum_device.add_connection(quantum_device.get_element("f6"), [quantum_device.get_element(f"q{c}{r}").ports.readout() for r in rows[4:] for c in columns[4:6]])

    # -- Initial values for qubit parameters, these should be loaded from snapshots after calibration
    pattern = [2,1,0,1,2,1,0,1,2,1] # 0,1,2 for low, mid, and high frequency labels respectively
    pattern_current = pattern
    for r in rows:
        if r != 1:
            pattern_current.pop()
            pattern_current = [pattern[r-1]]+pattern_current
        for i in range(len(columns)):
            if pattern_current[i] == 0:
                quantum_device.get_element(f"q{columns[i]}{r}").clock_freqs.f01(4.9e9)
                quantum_device.get_element(f"q{columns[i]}{r}").clock_freqs.f12(4.7e9)
                quantum_device.get_element(f"q{columns[i]}{r}").visualization.color("green")
            elif pattern_current[i] == 1:
                quantum_device.get_element(f"q{columns[i]}{r}").clock_freqs.f01(5.7e9)
                quantum_device.get_element(f"q{columns[i]}{r}").clock_freqs.f01(5.5e9)
                quantum_device.get_element(f"q{columns[i]}{r}").visualization.color("blue")
            else:
                quantum_device.get_element(f"q{columns[i]}{r}").clock_freqs.f01(6.5e9)
                quantum_device.get_element(f"q{columns[i]}{r}").clock_freqs.f01(6.3e9)
                quantum_device.get_element(f"q{columns[i]}{r}").visualization.color("red")
    
    # -- edges --
    # horizontal
    for r in rows:
        for i in range(len(columns[:-1])):
            q1 = quantum_device.get_element(f"q{columns[i]}{r}")
            q2 = quantum_device.get_element(f"q{columns[i+1]}{r}")
            hf_q = q1
            lf_q = q2
            if q2.clock_freqs.f01() > q1.clock_freqs.f01():
                hf_q = q2
                lf_q = q1
            quantum_device.add_edge(SuddenNetZeroEdge(child_element_name=lf_q.name, parent_element_name=hf_q.name))
    # vertical
    for c in columns:
        for i in range(len(rows[:-1])):
            q1 = quantum_device.get_element(f"q{c}{rows[i]}")
            q2 = quantum_device.get_element(f"q{c}{rows[i+1]}")
            hf_q = q1
            lf_q = q2
            if q2.clock_freqs.f01() > q1.clock_freqs.f01():
                hf_q = q2
                lf_q = q1
            quantum_device.add_edge(SuddenNetZeroEdge(child_element_name=lf_q.name, parent_element_name=hf_q.name))

    # manual removal of non-existing connections
    quantum_device.remove_edge("qA1_qB1")
    quantum_device.remove_edge("qA1_qA2")
    quantum_device.remove_edge("qI8_qJ8")
    quantum_device.remove_edge("qJ7_qJ8")

    # -- Instrument monitor --
    publisher = InstrumentMonitorPublisher()
    publisher.start()

    # -- Nokhada telemetry (no-op unless NOKHADA_URL / NOKHADA_TOKEN are set) --
    setup_telemetry(quantum_device, meas_ctrl)

    return quantum_device

############################################
# 3. Script entry point
############################################

# Extend the QuantumDevice class with the initialize function, so that it can be called as QuantumDevice.initialize() to get a fully configured QuantumDevice instance.
quantum_device = initialize()
telemetry = telemetry_connector(quantum_device)  # the Nokhada connector, or None
qubits = {(c,r):quantum_device.get_element(f"q{c}{r}") for r in rows for c in columns}
feedlines = [quantum_device.get_element(f"f{i+1}") for i in range(number_of_feedlines)]

# manual inclusion of initial values for readout frequencies, it should be loaded from snapshot later
#feedline 1
qubits[("A",1)].clock_freqs.readout(7.780e9)
qubits[("B",1)].clock_freqs.readout(7.300e9)
qubits[("C",1)].clock_freqs.readout(7.060e9)
qubits[("D",1)].clock_freqs.readout(7.420e9)
qubits[("A",2)].clock_freqs.readout(7.540e9)
qubits[("B",2)].clock_freqs.readout(7.900e9)
qubits[("C",2)].clock_freqs.readout(7.660e9)
qubits[("D",2)].clock_freqs.readout(7.180e9)

#feedline 2
qubits[("A",3)].clock_freqs.readout(7.059e9)
qubits[("B",3)].clock_freqs.readout(7.300e9)
qubits[("C",3)].clock_freqs.readout(7.781e9)
qubits[("D",3)].clock_freqs.readout(7.417e9)
qubits[("A",4)].clock_freqs.readout(7.535e9)
qubits[("B",4)].clock_freqs.readout(7.181e9)
qubits[("C",4)].clock_freqs.readout(7.659e9)
qubits[("D",4)].clock_freqs.readout(7.899e9)

#feedline 3
qubits[("A",5)].clock_freqs.readout(7.780e9)
qubits[("B",5)].clock_freqs.readout(7.296e9)
qubits[("C",5)].clock_freqs.readout(7.057e9)
qubits[("D",5)].clock_freqs.readout(7.418e9)
qubits[("A",6)].clock_freqs.readout(7.538e9)
qubits[("B",6)].clock_freqs.readout(7.897e9)
qubits[("C",6)].clock_freqs.readout(7.659e9)
qubits[("D",6)].clock_freqs.readout(7.180e9)

#feedline 4
qubits[("A",7)].clock_freqs.readout(7.060e9)
qubits[("B",7)].clock_freqs.readout(7.300e9)
qubits[("C",7)].clock_freqs.readout(7.780e9)
qubits[("D",7)].clock_freqs.readout(7.420e9)
qubits[("A",8)].clock_freqs.readout(7.540e9)
qubits[("B",8)].clock_freqs.readout(7.180e9)
qubits[("C",8)].clock_freqs.readout(7.660e9)
qubits[("D",8)].clock_freqs.readout(7.900e9)

#feedline 5
qubits[("E",1)].clock_freqs.readout(7.783e9)
qubits[("F",1)].clock_freqs.readout(7.300e9)
qubits[("E",2)].clock_freqs.readout(7.420e9)
qubits[("F",2)].clock_freqs.readout(7.896e9)
qubits[("E",3)].clock_freqs.readout(7.062e9)
qubits[("F",3)].clock_freqs.readout(7.544e9)
qubits[("E",4)].clock_freqs.readout(7.662e9)
qubits[("F",4)].clock_freqs.readout(7.181e9)

#feedline 6
qubits[("E",5)].clock_freqs.readout(7.780e9)
qubits[("F",5)].clock_freqs.readout(7.300e9)
qubits[("E",6)].clock_freqs.readout(7.420e9)
qubits[("F",6)].clock_freqs.readout(7.900e9)
qubits[("E",7)].clock_freqs.readout(7.060e9)
qubits[("F",7)].clock_freqs.readout(7.540e9)
qubits[("E",8)].clock_freqs.readout(7.660e9)
qubits[("F",8)].clock_freqs.readout(7.180e9)

#feedline 7
qubits[("G",1)].clock_freqs.readout(7.060e9)
qubits[("H",1)].clock_freqs.readout(7.300e9)
qubits[("I",1)].clock_freqs.readout(7.780e9)
qubits[("J",1)].clock_freqs.readout(7.420e9)
qubits[("G",2)].clock_freqs.readout(7.540e9)
qubits[("H",2)].clock_freqs.readout(7.180e9)
qubits[("I",2)].clock_freqs.readout(7.660e9)
qubits[("J",2)].clock_freqs.readout(7.900e9)

#feedline 8
qubits[("G",3)].clock_freqs.readout(7.780e9)
qubits[("H",3)].clock_freqs.readout(7.300e9)
qubits[("I",3)].clock_freqs.readout(7.060e9)
qubits[("J",3)].clock_freqs.readout(7.420e9)
qubits[("G",4)].clock_freqs.readout(7.540e9)
qubits[("H",4)].clock_freqs.readout(7.900e9)
qubits[("I",4)].clock_freqs.readout(7.660e9)
qubits[("J",4)].clock_freqs.readout(7.180e9)

#feedline 9
qubits[("G",5)].clock_freqs.readout(7.060e9)
qubits[("H",5)].clock_freqs.readout(7.300e9)
qubits[("I",5)].clock_freqs.readout(7.780e9)
qubits[("J",5)].clock_freqs.readout(7.420e9)
qubits[("G",6)].clock_freqs.readout(7.540e9)
qubits[("H",6)].clock_freqs.readout(7.180e9)
qubits[("I",6)].clock_freqs.readout(7.660e9)
qubits[("J",6)].clock_freqs.readout(7.900e9)

#feedline 10
qubits[("G",7)].clock_freqs.readout(7.780e9)
qubits[("H",7)].clock_freqs.readout(7.300e9)
qubits[("I",7)].clock_freqs.readout(7.060e9)
qubits[("J",7)].clock_freqs.readout(7.420e9)
qubits[("G",8)].clock_freqs.readout(7.540e9)
qubits[("H",8)].clock_freqs.readout(7.900e9)
qubits[("I",8)].clock_freqs.readout(7.660e9)
qubits[("J",8)].clock_freqs.readout(7.180e9)

# Setup DC flux offsets with the QCM
# qubits[("B",1)].hardware_options.flux_bias_line.parameter("cluster.module2.out2_offset")
# qubits[("C",1)].hardware_options.flux_bias_line.parameter("cluster.module2.out3_offset")
# qubits[("D",1)].hardware_options.flux_bias_line.parameter("cluster.module3.out2_offset")
# qubits[("A",2)].hardware_options.flux_bias_line.parameter("cluster.module2.out0_offset")
# qubits[("B",2)].hardware_options.flux_bias_line.parameter("cluster.module2.out1_offset")
# qubits[("C",2)].hardware_options.flux_bias_line.parameter("cluster.module3.out0_offset")
# qubits[("D",2)].hardware_options.flux_bias_line.parameter("cluster.module3.out1_offset")

qubits[("A",3)].hardware_options.flux_bias_line.parameter("cluster.module10.out0_offset")
qubits[("B",3)].hardware_options.flux_bias_line.parameter("cluster.module10.out2_offset")
qubits[("C",3)].hardware_options.flux_bias_line.parameter("cluster.module11.out0_offset")
qubits[("D",3)].hardware_options.flux_bias_line.parameter("cluster.module11.out2_offset")
qubits[("A",4)].hardware_options.flux_bias_line.parameter("cluster.module10.out1_offset")
qubits[("B",4)].hardware_options.flux_bias_line.parameter("cluster.module10.out3_offset")
qubits[("C",4)].hardware_options.flux_bias_line.parameter("cluster.module11.out1_offset")
qubits[("D",4)].hardware_options.flux_bias_line.parameter("cluster.module11.out3_offset")

# qubits[("A",5)].hardware_options.flux_bias_line.parameter("cluster.module10.out0_offset")
# qubits[("A",6)].hardware_options.flux_bias_line.parameter("cluster.module10.out1_offset")
# qubits[("B",5)].hardware_options.flux_bias_line.parameter("cluster.module10.out2_offset")
# qubits[("B",6)].hardware_options.flux_bias_line.parameter("cluster.module10.out3_offset")
# qubits[("C",5)].hardware_options.flux_bias_line.parameter("cluster.module11.out0_offset")
# qubits[("C",6)].hardware_options.flux_bias_line.parameter("cluster.module11.out1_offset")
# qubits[("D",5)].hardware_options.flux_bias_line.parameter("cluster.module11.out2_offset")
# qubits[("D",6)].hardware_options.flux_bias_line.parameter("cluster.module11.out3_offset")

qubits[("A",7)].hardware_options.flux_bias_line.parameter("cluster.module2.out0_offset")
qubits[("A",8)].hardware_options.flux_bias_line.parameter("cluster.module2.out1_offset")
qubits[("B",7)].hardware_options.flux_bias_line.parameter("cluster.module2.out2_offset")
qubits[("B",8)].hardware_options.flux_bias_line.parameter("cluster.module2.out3_offset")
qubits[("C",7)].hardware_options.flux_bias_line.parameter("cluster.module3.out0_offset")
qubits[("C",8)].hardware_options.flux_bias_line.parameter("cluster.module3.out1_offset")
qubits[("D",7)].hardware_options.flux_bias_line.parameter("cluster.module3.out2_offset")
qubits[("D",8)].hardware_options.flux_bias_line.parameter("cluster.module3.out3_offset")

# qubits[("E",5)].hardware_options.flux_bias_line.parameter("cluster.module3.out0_offset")
# qubits[("E",6)].hardware_options.flux_bias_line.parameter("cluster.module3.out1_offset")
# qubits[("E",7)].hardware_options.flux_bias_line.parameter("cluster.module3.out2_offset")
# qubits[("E",8)].hardware_options.flux_bias_line.parameter("cluster.module3.out3_offset")
# qubits[("F",5)].hardware_options.flux_bias_line.parameter("cluster.module2.out0_offset")
# qubits[("F",6)].hardware_options.flux_bias_line.parameter("cluster.module2.out2_offset")
# qubits[("F",7)].hardware_options.flux_bias_line.parameter("cluster.module2.out1_offset")
# qubits[("F",8)].hardware_options.flux_bias_line.parameter("cluster.module2.out0_offset")

# qubits[("E",1)].hardware_options.flux_bias_line.parameter("cluster.module10.out0_offset")
# qubits[("E",2)].hardware_options.flux_bias_line.parameter("cluster.module10.out1_offset")
# qubits[("E",3)].hardware_options.flux_bias_line.parameter("cluster.module10.out2_offset")
# qubits[("E",4)].hardware_options.flux_bias_line.parameter("cluster.module10.out3_offset")
# qubits[("F",1)].hardware_options.flux_bias_line.parameter("cluster.module11.out0_offset")
# qubits[("F",2)].hardware_options.flux_bias_line.parameter("cluster.module11.out1_offset")
# qubits[("F",3)].hardware_options.flux_bias_line.parameter("cluster.module11.out2_offset")
# qubits[("F",4)].hardware_options.flux_bias_line.parameter("cluster.module2.out0_offset")

# qubits[("G",1)].hardware_options.flux_bias_line.parameter("cluster.module2.out3_offset")
# qubits[("G",2)].hardware_options.flux_bias_line.parameter("cluster.module2.out2_offset")
# qubits[("H",1)].hardware_options.flux_bias_line.parameter("cluster.module2.out1_offset")
# qubits[("H",2)].hardware_options.flux_bias_line.parameter("cluster.module2.out0_offset")
# qubits[("I",1)].hardware_options.flux_bias_line.parameter("cluster.module3.out3_offset")
# qubits[("I",2)].hardware_options.flux_bias_line.parameter("cluster.module3.out2_offset")
# qubits[("J",1)].hardware_options.flux_bias_line.parameter("cluster.module3.out1_offset")
# qubits[("J",2)].hardware_options.flux_bias_line.parameter("cluster.module3.out0_offset")

# qubits[("G",4)].hardware_options.flux_bias_line.parameter("cluster.module3.out0_offset")
# qubits[("H",4)].hardware_options.flux_bias_line.parameter("cluster.module10.out1_offset")
# qubits[("I",4)].hardware_options.flux_bias_line.parameter("cluster.module10.out2_offset")
# qubits[("I",3)].hardware_options.flux_bias_line.parameter("cluster.module10.out3_offset")

# qubits[("G",5)].hardware_options.flux_bias_line.parameter("cluster.module3.out0_offset")
# qubits[("H",5)].hardware_options.flux_bias_line.parameter("cluster.module3.out2_offset")
# qubits[("I",5)].hardware_options.flux_bias_line.parameter("cluster.module3.out0_offset")
# qubits[("H",6)].hardware_options.flux_bias_line.parameter("cluster.module3.out3_offset")
# qubits[("I",6)].hardware_options.flux_bias_line.parameter("cluster.module3.out1_offset")

# qubits[("G",7)].hardware_options.flux_bias_line.parameter("cluster.module10.out0_offset")
# qubits[("H",7)].hardware_options.flux_bias_line.parameter("cluster.module11.out2_offset")
# qubits[("I",7)].hardware_options.flux_bias_line.parameter("cluster.module11.out0_offset")
# qubits[("G",8)].hardware_options.flux_bias_line.parameter("cluster.module10.out1_offset")
# qubits[("H",8)].hardware_options.flux_bias_line.parameter("cluster.module11.out3_offset")
# qubits[("I",8)].hardware_options.flux_bias_line.parameter("cluster.module11.out1_offset")

def start_grace():
    # -- Calibration graph --
    graph = generate_calibration_graph(quantum_device = quantum_device)
    graph.set_all_node_states("needs calibration")

    # When used as a service, generates unique run identifiers (not for interactive use):
    new_run_id(prefix='')
    register_calibration_graph(graph)
    return graph

# Turn on TWPAs
# import pyvisa

# addresses = ['192.168.0.31', '192.168.0.37']
# freqs = [6360, 6424] #MHz
# amps = [-0.1, 0.4] #dB

# for i, ip_address in enumerate(addresses):
#     rm = pyvisa.ResourceManager()
#     sgs = rm.open_resource(f'TCPIP0::{ip_address}::inst0::INSTR')
#     print(sgs.query('*IDN?'))
#     sgs.write('OUTP OFF')
#     sgs.write(f':SOUR:FREQ {freqs[i]}MHz')
#     sgs.write(f':SOUR:POW:LEV:IMM:AMPL {amps[i]}')
#     print(f'MWSOUR::{ip_address}: freq: {sgs.query(':SOURce:FREQuency?')}amp: {sgs.query(':SOUR:POW:LEV:IMM:AMPL?')}')
#     sgs.write('OUTP ON')
#     sgs.close()

# if __name__ == "__main__":    
#     pass