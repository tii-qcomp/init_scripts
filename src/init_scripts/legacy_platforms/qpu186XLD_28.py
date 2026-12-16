"""
Initialization script for TII QPU186.

Author: Juan Villegas, TII QRC
Version: 1.0
Date: 2026-08-03 (YYYY/DD/MM)

This script sets up the hardware configuration, instrument connections, and quantum
device representation for the TII QPU186. Platform-specific constants are defined at
the top; shared boilerplate is delegated to :mod:`init_scripts._common`.
"""

CLUSTER_IP    = "192.168.0.3"  # IP address of the cluster.
PLATFORM_NAME = "qpu186XLD_28"        # Used for the data directory and device config file name.
LOAD_CFG_FILE = True           # Set True to load hardware config from the saved JSON file.
from init_scripts.hw_configs.cfg_qpu186XLD_28 import HW_CONFIG_DICT
from init_scripts._telemetry import setup_telemetry, telemetry_connector  # Nokhada; also patches update_qoi

HW_CONFIG_DICT['hardware_description']['cluster0']['ip']= CLUSTER_IP
############################################
# 1. Imports
############################################

"""
Common imports and utility functions shared across all QPU init scripts.

All generic imports live here so that per-QPU scripts only need a single
``from init_scripts._common import (...)`` block.  The ``quantify`` package
is preferred where available; the code falls back to ``quantify_core``
automatically if it is not installed.
"""

# ---------------------------------------------------------------------------
# Standard library
# ---------------------------------------------------------------------------
import logging
import os
import time
import json
from contextlib import suppress
from importlib import reload
from pathlib import Path
from typing import Union
from pydantic import BaseModel, Field


# ---------------------------------------------------------------------------
# Numeric / Visualization
# ---------------------------------------------------------------------------
import matplotlib.pyplot as plt
import networkx as nx
import numpy as np
from IPython.display import SVG, display

# ---------------------------------------------------------------------------
# QCoDeS
# ---------------------------------------------------------------------------
from qcodes.instrument.base import Instrument

# ---------------------------------------------------------------------------
# Qblox instruments
# ---------------------------------------------------------------------------
import qblox_instruments as qblox
from qblox_instruments import Cluster

# ---------------------------------------------------------------------------
# Quantify – prefer the `quantify` package, fall back to `quantify_core`
# ---------------------------------------------------------------------------
try:
    import quantify
    from quantify.data.handling import get_datadir, set_datadir
    from quantify.utilities.experiment_helpers import load_settings_onto_instrument
except ImportError as e:
    print("Cannot import quantify, using quantify_core")
    print(e)
    import quantify_core as quantify
    from quantify_core.data.handling import get_datadir, set_datadir
    import quantify_core.visualization.pyqt_plotmon as pqm #Stilll needs to be handled
    from quantify_core.utilities.experiment_helpers import load_settings_onto_instrument
    from quantify_core.visualization.instrument_monitor import InstrumentMonitor #Stilll needs to be handled

import quantify_scheduler

# ---------------------------------------------------------------------------
# Quantify scheduler
# ---------------------------------------------------------------------------
from quantify_scheduler.backends.qblox_backend import constants as qblox_constants
qblox_constants.NUMBER_OF_QBLOX_ACQ_BINS = 2**16
from quantify_scheduler.instrument_coordinator.components.qblox import ClusterComponent
from quantify_scheduler.instrument_coordinator.components.generic import (
    GenericInstrumentCoordinatorComponent,
)
from quantify_scheduler.instrument_coordinator.instrument_coordinator import (
    InstrumentCoordinator,
)
from quantify_scheduler.instrument_coordinator.utility import search_settable_param

# ---------------------------------------------------------------------------
# Quantify Pydantic Types
# ---------------------------------------------------------------------------
from quantify.backends.types.common import ( 
    Connectivity,
)
from quantify_scheduler.backends.types.qblox import (
    ClusterSettings, AnalogModuleSettings, RFModuleSettings,
    QbloxHardwareDescription, ClusterDescription, ClusterModuleDescription, QbloxHardwareOptions,
    QRMDescription, QCMDescription, QRMRFDescription, QCMRFDescription, QTMDescription, 
    QbloxHardwareDistortionCorrection, QbloxMixerCorrections, ComplexInputGain, InputAttenuation, OutputAttenuation 
)
from quantify_scheduler.backends.types.common import (
    ModulationFrequencies
)

from quantify_scheduler.backends.qblox_backend import QbloxHardwareCompilationConfig

# ---------------------------------------------------------------------------
# SCQT
# ---------------------------------------------------------------------------
try: 
    import superconducting_qubit_tools as scqt
    from superconducting_qubit_tools import calibration_functions as cal
    from superconducting_qubit_tools import measurement_functions as meas
    from superconducting_qubit_tools.automation.graph_generation import generate_calibration_graph
    from superconducting_qubit_tools.device_under_test.feedline_element import FeedlineElement
    from superconducting_qubit_tools.device_under_test.quantum_device import QuantumDevice
    from superconducting_qubit_tools.device_under_test.sudden_nz_edge import SuddenNetZeroEdge
    from superconducting_qubit_tools.device_under_test.transmon_element import (
        BasicTransmonElement,
        TransmonElementPurcell,
    )
    from superconducting_qubit_tools.device_under_test.tunable_coupler_transmon_element import (
        TunableCouplerTransmonElement,
    )
except ImportError:
    import warnings
    warnings.warn("superconducting_qubit_tools not found. SCQT-dependent helpers will raise ImportError when called.")
    scqt = cal = meas = generate_calibration_graph = None
    FeedlineElement = SuddenNetZeroEdge = None
    BasicTransmonElement = TransmonElementPurcell = TunableCouplerTransmonElement = None
    try:
        from quantify.device_under_test.quantum_device import QuantumDevice
    except ImportError:
        QuantumDevice = None

try:
    import grace
except ImportError:
    import warnings
    warnings.warn("grace not found. grace-dependent functionality will raise ImportError when called.")
    grace = None

# ---------------------------------------------------------------------------
# OrangeQS / Juice
# ---------------------------------------------------------------------------

try:
    from orangeqs.juice.identifiers import new_id as new_run_id
    from quantify.juice.measurement_control.measurement_control import MeasurementControl 
    from quantify.juice.insmon import InstrumentMonitorPublisher
    from grace.juice import register_calibration_graph

except ImportError:
    import warnings
    warnings.warn("orangeqs.juice_ext not found. OrangeQS/Juice-dependent helpers will raise ImportError when called.")
    new_run_id = InstrumentMonitorPublisher = MeasurementControl = register_calibration_graph = None
except Exception as e:
    raise e


# ---------------------------------------------------------------------------
# Instrument setup helpers
# ---------------------------------------------------------------------------

def setup_instrument_coordinator(clusters: list, add_default_generic_icc = False) -> InstrumentCoordinator:
    """
    Return (or create) the singleton InstrumentCoordinator and attach cluster components.

    If an InstrumentCoordinator named ``"instrument_coordinator"`` already exists it is
    reused, avoiding duplicate-instrument errors when a notebook cell is re-run.

    Args:
        clusters: List of :class:`~qblox_instruments.Cluster` instances to add.

    Returns:
        The configured :class:`~quantify_scheduler.instrument_coordinator.InstrumentCoordinator`.
    """
    active_ics = InstrumentCoordinator.instances()
    if len(active_ics) > 0:
        print(f"Running IC: {active_ics}")
        ic_names = [ic.name for ic in active_ics]
        if "instrument_coordinator" in ic_names:
            ic = active_ics[ic_names.index("instrument_coordinator")]
            if not all(cluster.name in ic.components() for cluster in clusters):
                raise RuntimeError(
                    "An InstrumentCoordinator named 'instrument_coordinator' already exists, but it does not contain all the required clusters. This is not handled, please restrat your Kernel."
                )
            else:
                return ic # Reuse existing instance

    instrument_coordinator = InstrumentCoordinator(
        "instrument_coordinator",
        add_default_generic_icc=add_default_generic_icc,
    )
    ic_clusters = []
    for cluster in clusters:
        ic_cluster = ClusterComponent(cluster)
        ic_clusters.append(ic_cluster)
        instrument_coordinator.add_component(ic_cluster)
    return instrument_coordinator

def setup_utilities() -> tuple:
    """
    Return (or create) the MeasurementControl and nested MeasurementControl singletons.

    Returns:
        Tuple of ``(meas_ctrl, nested_meas_ctrl)``.

    Raises:
        ImportError: If ``orangeqs.juice_ext`` is not installed.
    """
    global MeasurementControl
    
    if MeasurementControl is None:
        import warnings
        warnings.warn(
            "Juice MeasurementControl is not available. Install orangeqs.juice_ext to use setup_utilities(). Importing from quantify."
        )
        from quantify.measurement.control import MeasurementControl
        
    active_mc = MeasurementControl.instances()
    mc_names = [mc.name for mc in active_mc]
    if "meas_ctrl" in mc_names and "nested_meas_ctrl" in mc_names:
        meas_ctrl = active_mc[mc_names.index("meas_ctrl")]
        nested_meas_ctrl = active_mc[mc_names.index("nested_meas_ctrl")]
    else:
        meas_ctrl = MeasurementControl("meas_ctrl")
        nested_meas_ctrl = MeasurementControl("nested_meas_ctrl")
        meas_ctrl.attach_plotmon()        
    return meas_ctrl, nested_meas_ctrl
        

def setup_cluster(cluster_name: str, cluster_ip: str) -> Cluster:
    """
    Return (or create) a :class:`~qblox_instruments.Cluster` and enable NCO propagation delay
    compensation on every sequencer.

    Args:
        cluster_name: QCoDeS instrument name, e.g. ``"cluster0"``.
        cluster_ip:   IP address of the cluster, e.g. ``"192.168.0.2"``.

    Returns:
        The connected :class:`~qblox_instruments.Cluster` instance.
    """
    import logging
    logger = logging.getLogger(__name__)

    if cluster_name in Cluster._all_instruments:
        logger.info(f"Cluster '{cluster_name}' already exists — reusing existing instance.")
        return Cluster._all_instruments[cluster_name]

    cluster = Cluster(cluster_name, cluster_ip)
    logger.info(f"{cluster_name} connected: {cluster.get_system_status()}")
    cluster.ext_trigger_input_trigger_address(1) # Typically unused but needs to be set to a valid value (1-15)
    for module in cluster.modules:
        for sequencer in module.sequencers:
            sequencer.nco_prop_delay_comp_en(True)
    return cluster


# ---------------------------------------------------------------------------
# Quantum device setup
# ---------------------------------------------------------------------------

def setup_device(
    platform_name: str,
    meas_ctrl= None,
    nested_meas_ctrl=None,
    instrument_coordinator=None,
) -> QuantumDevice:
    """
    Create (or recreate) the :class:`~superconducting_qubit_tools.device_under_test.quantum_device.QuantumDevice`.

    If a device with the same *platform_name* is already registered it is closed first
    to avoid QCoDeS name conflicts when re-running the init script.
    Hardware configuration is applied separately via :meth:`QuantumDevice.setup_config`.

    Args:
        platform_name:          Name used for the QCoDeS instrument and data directory.
        meas_ctrl:              :class:`MeasurementControl` instance to attach.
        nested_meas_ctrl:       Nested :class:`MeasurementControl` instance to attach.
        instrument_coordinator: :class:`InstrumentCoordinator` instance to attach.

    Returns:
        The configured :class:`QuantumDevice`.
    """
    # Close any existing instance to avoid name conflicts on re-run
    active_qd = QuantumDevice.instances()
    qd_names = [qd.name for qd in active_qd]
    if platform_name in qd_names:
        qd: QuantumDevice = active_qd[qd_names.index(platform_name)]
        qd.close()

    qd = QuantumDevice(name=platform_name)

    qd.instr_measurement_control(meas_ctrl.name if meas_ctrl is not None else None)
    qd.instr_nested_measurement_control(
        nested_meas_ctrl.name if nested_meas_ctrl is not None else None
    )
    qd.instr_instrument_coordinator(
        instrument_coordinator.name if instrument_coordinator is not None else None
    )
    return qd

def setup_config(self, hw_config: Union[QbloxHardwareCompilationConfig, dict, str, Path]) -> None:
    """ Extended method for QuantumDevice to load hardware configuration from a dict or JSON file.
        arguments:
            hw_config:  Can be a QbloxHardwareCompilationConfig instance, a dict, or a path (str or Path)
                        to a JSON file containing the hardware configuration.
    """
    if isinstance(hw_config, (str, Path)):
        hw_config_path = Path(hw_config)
        if not hw_config_path.exists():
            raise FileNotFoundError(f"Hardware config file not found at {hw_config_path}")
        self.hardware_config.load_from_json_file(hw_config_path)
    elif isinstance(hw_config, dict) or isinstance(hw_config, QbloxHardwareCompilationConfig):
        # Normalise to plain dict (handles Pydantic models passed directly)
        if hasattr(hw_config, "model_dump"):
            hw_config = hw_config.model_dump(mode="json")
        # Ensure config_type is present — model_dump() silently drops it but
        # SCQT needs it to identify the Qblox backend when calling
        # generate_hardware_config() internally.
        if isinstance(hw_config, dict) and "config_type" not in hw_config:
            hw_config["config_type"] = (
                "quantify_scheduler.backends.qblox_backend.QbloxHardwareCompilationConfig"
            )
        self.hardware_config(hw_config)
    else:
        raise ValueError("hw_config must be a dict, QbloxHardwareCompilationConfig, or path to a JSON file.")

# ---------------------------------------------------------------------------
# Topology helpers
# ---------------------------------------------------------------------------

def helper_configure_ladder(
    qd,
    num_qubits: int = 5,
    feedlines: dict | None = None,
):
    """
    Populate a :class:`QuantumDevice` with a 1-D ladder of transmon qubits sharing
    one or more feedlines.

    Qubit names and their feedline assignments are controlled by *feedlines*, a dict
    mapping each feedline name to the ordered list of qubit names connected to it::

        {
            "f0": ["q0", "q1", "q2"],
            "f1": ["q3", "q4"],
        }

    Qubits appear in the global order they are first encountered across all feedline
    lists.  :class:`~superconducting_qubit_tools.device_under_test.sudden_nz_edge.SuddenNetZeroEdge`
    gates are created between every pair of adjacent qubits in that global order.

    When *feedlines* is ``None`` the call falls back to the legacy ``num_qubits`` /
    ``feedline_name`` parameters, preserving backward compatibility: all qubits
    ``q0 … q(num_qubits-1)`` are connected to a single feedline named *feedline_name*.

    Args:
        qd:           The quantum device to configure.
        num_qubits:   Number of qubits to add (used only when *feedlines* is ``None``).
        feedline_name: Feedline name (used only when *feedlines* is ``None``).
        feedlines:    Dict mapping feedline names to ordered lists of qubit names.
                      When provided, *num_qubits* and *feedline_name* are ignored.

    Returns:
        Tuple ``(qubits, edges, feedlines_dict)`` where *feedlines_dict* maps each
        feedline name to its :class:`FeedlineElement` instance.

    Raises:
        ImportError: If ``superconducting_qubit_tools`` is not installed.
    """
    if BasicTransmonElement is None or SuddenNetZeroEdge is None or FeedlineElement is None:
        raise ImportError(
            "SCQT device elements are not available. Install superconducting_qubit_tools to use helper_configure_ladder()."
        )

    # Build the feedlines dict from legacy parameters when not explicitly provided.
    if feedlines is None:
        feedlines = {'f0': [f"q{i}" for i in range(num_qubits)]}

    # Collect all qubit names in global order (first-seen across feedlines).
    seen: dict[str, None] = {}
    for qubit_names in feedlines.values():
        for name in qubit_names:
            seen[name] = None
    ordered_qubit_names = list(seen)

    # Create qubit elements.
    qubits = []
    for name in ordered_qubit_names:
        qd.add_element(q := BasicTransmonElement(name))
        qubits.append(q)

    # Create edges between adjacent qubits in the global order.
    edges = []
    for i in range(len(ordered_qubit_names) - 1):
        edge = SuddenNetZeroEdge(
            child_element_name=ordered_qubit_names[i],
            parent_element_name=ordered_qubit_names[i + 1],
        )
        qd.add_edge(edge)
        edges.append(edge)

    # Create feedline elements and wire them to their qubits.
    qubit_by_name = {q.name: q for q in qubits}
    feedlines_dict: dict[str, FeedlineElement] = {}
    for fl_name, qubit_names in feedlines.items():
        qd.add_element(fl := FeedlineElement(fl_name))
        qd.add_connection(fl, [qubit_by_name[n].ports.readout() for n in qubit_names])
        feedlines_dict[fl_name] = fl

    return qubits, edges, feedlines_dict


def helper_defaults(
    qd: QuantumDevice,
    clocks: list = [],
    readouts: list = [],
) -> None:
    """
    Apply default drive and readout clock frequencies to every qubit in *qd*.

    Frequencies in *clocks* and *readouts* are matched positionally to the qubit
    elements returned by :meth:`QuantumDevice.elements`. If the lists are shorter
    than the number of qubits, fallback values (``4 GHz + i×100 MHz`` and
    ``7 GHz + i×100 MHz``) are used for the remaining qubits.

    Args:
        qd:       The quantum device whose qubits to configure.
        clocks:   Drive frequencies (Hz) per qubit.
        readouts: Readout frequencies (Hz) per qubit.
    """
    for i, obj_name in enumerate(qd.elements()):
        qobj = qd.get_element(obj_name)
        if hasattr(qobj, "is_qubit") and qobj.is_qubit:
            qobj.clock_freqs.f01(clocks[i] if i < len(clocks) else 4e9 + i * 100e6)
            qobj.clock_freqs.readout(
                readouts[i] if i < len(readouts) else 7e9 + i * 100e6
            )
            

def setup_logging(platform: str):
    """
    Configure file-based logging for calibration and instrument messages.

    This helper attaches file handlers to several loggers:

    * ``calibration_logs.log`` records INFO-and-above messages from the
      logger named by *platform* and from ``superconducting_qubit_tools``,
      both with propagation enabled.
    * ``instrument_logs.log`` records WARNING-and-above messages from
      ``quantify_scheduler.instrument_coordinator.utility`` only, with
      propagation disabled to avoid duplicate console output.
    """
    global _calibration_file_handler, _instrument_file_handler

    formatter = logging.Formatter(
        "%(asctime)s - %(name)s - %(levelname)s - %(message)s"
    )

    if _calibration_file_handler is None:
        _calibration_file_handler = logging.FileHandler("calibration_logs.log")
        _calibration_file_handler.setFormatter(formatter)
    handler = _calibration_file_handler

    if _instrument_file_handler is None:
        _instrument_file_handler = logging.FileHandler("instrument_logs.log")
        _instrument_file_handler.setFormatter(formatter)
    handler_ic = _instrument_file_handler

    logger = logging.getLogger(platform)
    logger.propagate = True
    logger.setLevel(logging.INFO)
    if handler not in logger.handlers:
        logger.addHandler(handler)

    scqt_logger = logging.getLogger("superconducting_qubit_tools")
    scqt_logger.setLevel(logging.INFO)
    scqt_logger.propagate = True
    if handler not in scqt_logger.handlers:
        scqt_logger.addHandler(handler)
    
    qs_logger = logging.getLogger("quantify_scheduler.instrument_coordinator.utility")
    qs_logger.propagate = False  # Prevent it from printing to console
    qs_logger.setLevel(logging.WARNING)
    if handler_ic not in qs_logger.handlers:
        qs_logger.addHandler(handler_ic)


QuantumDevice.setup_config = setup_config
_calibration_file_handler = None
_instrument_file_handler = None

# ---------------------------------------------------------------------------
# Patches
# ---------------------------------------------------------------------------

from quantify_scheduler.yaml_utils import YAMLSerializable
from quantify_scheduler import yaml_utils
from ruamel.yaml import YAML

#Patch `to_yaml_file` with new quantify get_datadir and ruamel reset with representers
def patched_to_yaml_file(self, path: str | Path | None = None, add_timestamp: bool = True) -> str:
    yaml_utils.yaml = YAML(typ="rt")
    yaml_utils.yaml.representer.add_multi_representer(np.floating, lambda r, d: r.represent_float(float(d)))
    yaml_utils.yaml.representer.add_multi_representer(np.integer,  lambda r, d: r.represent_int(int(d)))
    yaml_utils.yaml.representer.add_multi_representer(np.ndarray,  lambda r, d: r.represent_list(d.tolist()))
    # Handle the default path logic
    if path is None:
        path = get_datadir() 
    if isinstance(path, Path):
        path = str(path)
    return YAMLSerializable.to_yaml_file(self, path=path, add_timestamp=add_timestamp)
QuantumDevice.to_yaml_file = patched_to_yaml_file


############################################
# 2. Utilities (created once, reused across initialize() calls)
############################################

cluster0 = setup_cluster("cluster0", CLUSTER_IP)
instrument_coordinator = setup_instrument_coordinator(clusters=[cluster0])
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
    Initialize QPU185 and return the configured QuantumDevice.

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
    print(f"quantify-scheduler ver  : {quantify_scheduler.__version__}")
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
            clocks=[3.654e9, 3.805e9, 3.744e9, 4.063, 3.88e9, 3.705e9, 3.907e9, 4.328],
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
import pyvisa

addresses = ['192.168.0.39', '192.168.0.37']
freqs = [6360, 6424] #MHz
amps = [-0.1, 0.4] #dB

for i, ip_address in enumerate(addresses):
    rm = pyvisa.ResourceManager()
    sgs = rm.open_resource(f'TCPIP0::{ip_address}::inst0::INSTR')
    print(sgs.query('*IDN?'))
    sgs.write('OUTP OFF')
    sgs.write(f':SOUR:FREQ {freqs[i]}MHz')
    sgs.write(f':SOUR:POW:LEV:IMM:AMPL {amps[i]}')
    print(f'MWSOUR::{ip_address}: freq: {sgs.query(':SOURce:FREQuency?')}amp: {sgs.query(':SOUR:POW:LEV:IMM:AMPL?')}')
    sgs.write('OUTP ON')
    sgs.close()

if __name__ == "__main__":    
    pass