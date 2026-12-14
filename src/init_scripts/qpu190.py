"""
Initialization script for TII QPU190.

Author: Juan Villegas, TII QRC
Version: 1.0
Date: 2026-10-06 (YYYY/DD/MM)

This script sets up the hardware configuration, instrument connections, and quantum
device representation for the TII QPU190. Platform-specific constants are defined at
the top; shared boilerplate is delegated to :mod:`init_scripts._common`.
"""

CLUSTER_IP    = "192.168.0.22"  # IP address of the cluster.
PLATFORM_NAME = "qpu190"        # Used for the data directory and device config file name.
LOAD_CFG_FILE = True           # Set True to load hardware config from the saved JSON file.
from init_scripts.hw_configs.cfg_qpu190 import HW_CONFIG_DICT

HW_CONFIG_DICT['hardware_description']['cluster']['ip']= CLUSTER_IP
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

# cluster0 = setup_cluster("qblox_scheduler", CLUSTER_IP)
instrument_coordinator = setup_instrument_coordinator()
meas_ctrl, nested_meas_ctrl = setup_utilities()

############################################
# 3. Initialization function
############################################

def initialize(
    platform_name: str = PLATFORM_NAME,
    load_cfg_file: bool = LOAD_CFG_FILE,
    load_defaults: bool = True,
) -> QuantumDevice:
    """
    Initialize QPU186 and return the configured QuantumDevice.

    The cluster, instrument coordinator, and measurement controls are shared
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
        print('Loading hardware configuration form dictionnary')
        quantum_device.setup_config(HW_CONFIG_DICT)
        
    # Explicitly bind instruments — required by SCQT calibration routines
    quantum_device.instr_instrument_coordinator(instrument_coordinator.name)
    quantum_device.instr_measurement_control(meas_ctrl.name)
    quantum_device.instr_nested_measurement_control(nested_meas_ctrl.name)

    # -- Qubit elements --
    helper_configure_ladder(quantum_device, num_qubits=8, feedlines={"f0": ["q0", "q1", "q2", "q3"], "f1": ["q4", "q5", "q6","q7"]})

    # -- Initial values for qubit parameters, these should be loaded from snapshots after calibration
    if load_defaults:
        helper_defaults(
            quantum_device,
            clocks=[3.654e9, 3.805e9, 3.744e9, 4.063e9, 3.88e9, 3.705e9, 3.907e9, 4.328e9],
            readouts=[7.0454e9, 7.1238e9, 7.2181e9, 7.3131e9, 7.0166e9, 7.1178e9, 7.2236e9, 7.3211e9],
        )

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
qubits = [quantum_device.get_element(f"q{i}") for i in range(8)]
q0, q1, q2, q3, q4, q5, q6, q7 = qubits
feedlines = [quantum_device.get_element(f"f{i}") for i in range(2)]
f0, f1 = feedlines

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

# addresses = ['192.168.0.39', '192.168.0.37']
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

if __name__ == "__main__":    
    pass