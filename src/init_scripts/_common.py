"""
Helpers shared by the QPU init scripts.

Each init script imports what it uses itself; this module only holds the setup helpers and the
device classes they need. SCQT classes are resolved with ``scqt_tools.utils.import_first`` and
fall back to their ``quantify`` counterparts when ``superconducting_qubit_tools`` does not import;
classes without a counterpart are ``None`` and the helpers that need them raise ``ImportError``.
"""

import functools
import importlib
import inspect
import logging
import os
import time
import warnings
from contextlib import suppress
from datetime import datetime, timezone
from pathlib import Path
from typing import Union

import numpy as np
from qblox_instruments import Cluster
from qblox_scheduler import yaml_utils
from qblox_scheduler.backends.qblox_backend import constants as qblox_constants
from quantify.backends.qblox_scheduler import QbloxSchedulerHardwareCompilationConfig
from quantify.data.handling import get_datadir, set_datadir
from quantify.instrument_coordinator.components.qblox_scheduler import QbloxSchedulerInstrumentCoordinatorComponent
from quantify.instrument_coordinator.instrument_coordinator import InstrumentCoordinator
from ruamel.yaml import YAML
from scqt_tools.edges import CrossResonanceEdge
from scqt_tools.utils import import_first

from init_scripts.topologies import ladder

logger = logging.getLogger(__name__)

#: Strong references to the instruments ``initialize()`` creates, per platform.
#: QCoDeS keeps its registry in a ``WeakValueDictionary``: an InstrumentCoordinator or
#: MeasurementControl that only a local variable held would be garbage-collected mid-run
#: ("Instrument with name instrument_coordinator does not exist").
_INSTRUMENTS: dict[str, dict] = {}


def instruments(platform_name: str) -> dict:
    """The ``instrument_coordinator`` / ``meas_ctrl`` / ``nested_meas_ctrl`` handles ``initialize()`` created for ``platform_name``."""
    return _INSTRUMENTS[platform_name]

qblox_constants.NUMBER_OF_QBLOX_ACQ_BINS = 2**16
warnings.filterwarnings("ignore", message="reference_magnitude parameter not implemented")


def optional_import(*targets: str):
    """The first of ``targets`` that imports, or ``None`` (logged) when none does.

    Targets are ``"module:Name"`` (resolved with ``import_first``) or a bare module path.
    """
    for target in targets:
        try:
            return import_first(target) if ":" in target else importlib.import_module(target)
        except ImportError:
            continue
    logger.warning("Not available: %s", " / ".join(targets))
    return None


# ---------------------------------------------------------------------------
# Device classes: SCQT first, quantify fallback
# ---------------------------------------------------------------------------
_SCQT_DUT = "superconducting_qubit_tools.device_under_test"

QuantumDevice = import_first(
    f"{_SCQT_DUT}.quantum_device:QuantumDevice",
    "quantify.device_under_test.quantum_device:QuantumDevice",
)
BasicTransmonElement = import_first(
    f"{_SCQT_DUT}.transmon_element:BasicTransmonElement",
    "quantify.device_under_test.transmon_element:BasicTransmonElement",
)
QbloxHardwareCompilationConfig = import_first(
    "superconducting_qubit_tools.backends.hardware_description:QbloxHardwareCompilationConfig",
    "quantify.backends.qblox_scheduler:QbloxSchedulerHardwareCompilationConfig",
)
HW_CONFIG_TYPE = f"{QbloxHardwareCompilationConfig.__module__}.{QbloxHardwareCompilationConfig.__qualname__}"
MeasurementControl = import_first(
    "quantify.juice.measurement_control.measurement_control:MeasurementControl",
    "quantify.measurement.control:MeasurementControl",
)
# SCQT only (no quantify counterpart)
TransmonElementPurcell = optional_import(f"{_SCQT_DUT}.transmon_element:TransmonElementPurcell")
FeedlineElement = optional_import(f"{_SCQT_DUT}.feedline_element:FeedlineElement")
SuddenNetZeroEdge = optional_import(f"{_SCQT_DUT}.sudden_nz_edge:SuddenNetZeroEdge")
# OrangeQS / Juice / grace (only in the lab environment)
InstrumentMonitorPublisher = optional_import("quantify.juice.insmon:InstrumentMonitorPublisher")


def print_versions() -> None:
    """Print the versions of the main packages (``not installed`` for the missing ones)."""
    for label, module in (
        ("scqt", "superconducting_qubit_tools"),
        ("grace", "grace"),
        ("quantify", "quantify"),
        ("qblox-scheduler", "qblox_scheduler"),
        ("qblox-instruments", "qblox_instruments"),
    ):
        try:
            version = getattr(importlib.import_module(module), "__version__", "?")
        except ImportError:
            version = "not installed"
        print(f"{label + ' version':<24}: {version}")


# ---------------------------------------------------------------------------
# Instrument setup helpers
# ---------------------------------------------------------------------------

def setup_instrument_coordinator(clusters: list = [], add_default_generic_icc = False) -> InstrumentCoordinator:
    """
    Return (or create) the singleton InstrumentCoordinator and attach cluster components.

    If an InstrumentCoordinator named ``"instrument_coordinator"`` already exists it is
    reused, avoiding duplicate-instrument errors when a notebook cell is re-run.

    Args:
        clusters: List of :class:`~qblox_instruments.Cluster` instances to add.

    Returns:
        The configured :class:`~qblox_scheduler.instrument_coordinator.InstrumentCoordinator`.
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
    # ic_clusters = []
    # for cluster in clusters:
    #     print(cluster)
    #     ic_cluster = QbloxSchedulerInstrumentCoordinatorComponent(cluster)
    #     ic_clusters.append(ic_cluster)
    #     instrument_coordinator.add_component(ic_cluster)
    instrument_coordinator.add_component(
        QbloxSchedulerInstrumentCoordinatorComponent()
    )
    return instrument_coordinator

def setup_utilities() -> tuple:
    """
    Return (or create) the MeasurementControl and nested MeasurementControl singletons.

    Uses the Juice ``MeasurementControl`` when available, the quantify one otherwise.

    Returns:
        Tuple of ``(meas_ctrl, nested_meas_ctrl)``.
    """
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
        cluster_name: QCoDeS instrument name, e.g. ``"cluster"``.
        cluster_ip:   IP address of the cluster, e.g. ``"192.168.0.2"``.

    Returns:
        The connected :class:`~qblox_instruments.Cluster` instance.
    """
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

def setup_config(self, hw_config: Union[QbloxSchedulerHardwareCompilationConfig, QbloxHardwareCompilationConfig, dict, str, Path]) -> None:
    """ Extended method for QuantumDevice to load hardware configuration from a dict or JSON file.
        arguments:
            hw_config:  Can be a QbloxSchedulerHardwareCompilationConfig instance, a dict, or a path (str or Path)
                        to a JSON file containing the hardware configuration.
    """
    if isinstance(hw_config, (str, Path)):
        hw_config_path = Path(hw_config)
        if not hw_config_path.exists():
            raise FileNotFoundError(f"Hardware config file not found at {hw_config_path}")
        self.hardware_config.load_from_json_file(hw_config_path)
    elif isinstance(hw_config, dict) or isinstance(hw_config, QbloxSchedulerHardwareCompilationConfig) or isinstance(hw_config, QbloxHardwareCompilationConfig):
        # Normalise to plain dict (handles Pydantic models passed directly)
        if hasattr(hw_config, "model_dump"):
            hw_config = hw_config.model_dump(mode="json")
        
        if isinstance(hw_config, dict):
            hw_config["config_type"] = HW_CONFIG_TYPE
        self.hardware_config(hw_config)
    else:
        raise ValueError("hw_config must be a dict, QbloxSchedulerHardwareCompilationConfig, or path to a JSON file.")

# ---------------------------------------------------------------------------
# The initialize() decorator
# ---------------------------------------------------------------------------

def init_script(platform_name: str, hw_config, *, load_cfg_file: bool = True, clusters: list | None = None,
                dashboard_qpu: str | None = None):
    """Turn an init script's element builder into its ``initialize()``.

    The decorated function receives the new ``QuantumDevice`` (and ``load_defaults`` when it
    declares it) and only adds the platform's elements. Everything else is done here::

        @init_script(PLATFORM_NAME, HW_CONFIG_DICT, load_cfg_file=LOAD_CFG_FILE)
        def initialize(quantum_device, load_defaults=True):
            helper_configure_ladder(quantum_device, num_qubits=4)

        quantum_device = initialize()

    ``dashboard_qpu`` is the QPU id (or resource id) the telemetry is filed under when it
    differs from ``platform_name``; a ``NOKHADA_QPU`` already in the environment wins.
    """
    def decorator(build):
        passes_defaults = "load_defaults" in inspect.signature(build).parameters

        def initialize(platform_name: str = platform_name, load_cfg_file: bool = load_cfg_file,
                       load_defaults: bool = True):
            """Create the platform's ``QuantumDevice`` and return it.

            Prints the package versions, sets up logging and the quantify data directory
            (``$CAL_DATA_DIR/<platform_name>``), reuses or creates the instrument coordinator
            and measurement controls, loads the hardware config (``$HDW_CNFG_DIR/<platform_name>_config.json``
            when ``load_cfg_file`` and it exists, the script's dict otherwise), adds the
            platform's elements, starts the instrument monitor and attaches the Nokhada telemetry.
            Calling it again recreates only the device; the instruments are reused.
            """
            t0 = time.time()
            print_versions()
            setup_logging(platform_name)
            log = logging.getLogger(platform_name)

            set_datadir(Path(os.getenv("CAL_DATA_DIR", Path.home() / "shared" / "Calibration")) / platform_name)
            log.info("Data directory set to: %s", get_datadir())
            print(f"Data directory set to: {get_datadir()}")

            instrument_coordinator = setup_instrument_coordinator(clusters or [])
            meas_ctrl, nested_meas_ctrl = setup_utilities()
            quantum_device = setup_device(platform_name, meas_ctrl, nested_meas_ctrl, instrument_coordinator)
            _INSTRUMENTS[platform_name] = {  # keep them alive for the kernel's lifetime (weak qcodes registry)
                "instrument_coordinator": instrument_coordinator,
                "meas_ctrl": meas_ctrl,
                "nested_meas_ctrl": nested_meas_ctrl,
            }

            cfg_path = Path(os.getenv("HDW_CNFG_DIR", Path.home() / "shared" / "device_configs")) / f"{platform_name}_config.json"
            if load_cfg_file and cfg_path.is_file():
                quantum_device.setup_config(cfg_path)
            else:
                print("Loading hardware configuration from dictionary")
                quantum_device.setup_config(hw_config)

            # Bind the instruments again after the config: required by the SCQT calibration routines
            quantum_device.instr_instrument_coordinator(instrument_coordinator.name)
            quantum_device.instr_measurement_control(meas_ctrl.name)
            quantum_device.instr_nested_measurement_control(nested_meas_ctrl.name)

            if passes_defaults:
                build(quantum_device, load_defaults=load_defaults)
            else:
                build(quantum_device)

            if InstrumentMonitorPublisher is not None:
                InstrumentMonitorPublisher().start()
            setup_telemetry(quantum_device, meas_ctrl, qpu=dashboard_qpu)  # no-op unless Nokhada is configured
            log.info("Initialized %s in %.2f s", platform_name, time.time() - t0)
            return quantum_device

        functools.update_wrapper(initialize, build, assigned=("__module__", "__name__", "__qualname__"))
        return initialize
    return decorator


def start_grace(quantum_device, **run_id_kwargs):
    """Build the calibration graph of ``quantum_device`` and register it with grace (service use)."""
    from grace.juice import register_calibration_graph
    from orangeqs.juice.identifiers import new_id as new_run_id
    from superconducting_qubit_tools.automation.graph_generation import generate_calibration_graph

    graph = generate_calibration_graph(quantum_device=quantum_device)
    graph.set_all_node_states("needs calibration")
    new_run_id(**({"prefix": ""} | run_id_kwargs))
    register_calibration_graph(graph)
    return graph


# ---------------------------------------------------------------------------
# Topology helpers
# ---------------------------------------------------------------------------

def cross_resonance_edges(control: str, target: str) -> list:
    """Edge factory: a ``CrossResonanceEdge`` in both directions (fixed-frequency qubits)."""
    return [CrossResonanceEdge(control, target), CrossResonanceEdge(target, control)]


def sudden_net_zero_edge(child: str, parent: str):
    """Edge factory: a ``SuddenNetZeroEdge`` (``parent`` is the higher-frequency qubit)."""
    if SuddenNetZeroEdge is None:
        raise ImportError("SuddenNetZeroEdge needs superconducting_qubit_tools.")
    return SuddenNetZeroEdge(child_element_name=child, parent_element_name=parent)


def tunable_coupler_edge(child: str, parent: str, name: str | None = None):
    """Edge factory: a ``TunableCouplerTransmonElement`` named ``tc_<child>_<parent>`` by default."""
    cls = import_first(f"{_SCQT_DUT}.tunable_coupler_transmon_element:TunableCouplerTransmonElement")
    return cls(name=name or f"tc_{child}_{parent}", child_element_name=child, parent_element_name=parent)


def helper_configure_topology(
    qd,
    topology,
    feedlines: dict | None = None,
    *,
    qubit_class=None,
    element_classes: dict | None = None,
    edge_factory=cross_resonance_edges,
) -> tuple:
    """Add the qubits, couplings and feedlines of a :class:`~init_scripts.topologies.Topology` to ``qd``.

    ``feedlines`` maps each feedline name to the qubits it reads out (default: one ``f0`` with
    all of them). Qubits are ``qubit_class`` (``BasicTransmonElement``) unless ``element_classes``
    gives another class for their role (``{"data": TransmonElementPurcell}``). ``edge_factory(a, b)``
    returns the edge(s) for each coupling: :func:`cross_resonance_edges`, :func:`sudden_net_zero_edge`,
    :func:`tunable_coupler_edge` or your own. Qubit positions are passed to ``visualization.position``.

    Returns ``(qubits, edges, feedlines)``: the element list, the edge list and a name -> feedline dict.
    """
    if FeedlineElement is None:
        raise ImportError("FeedlineElement needs superconducting_qubit_tools (helper_configure_topology).")
    qubit_class = qubit_class or BasicTransmonElement
    element_classes = element_classes or {}

    qubits = {}
    for name in topology.qubits:
        cls = element_classes.get(topology.roles.get(name), qubit_class)
        qd.add_element(q := cls(name))
        qubits[name] = q
        if name in topology.positions:
            with suppress(AttributeError):
                q.visualization.position(topology.positions[name])

    edges = []
    for a, b in topology.edges:
        made = edge_factory(a, b)
        for edge in made if isinstance(made, (list, tuple)) else [made]:
            qd.add_edge(edge)
            edges.append(edge)

    feedlines_dict = {}
    for fl_name, names in (feedlines or {"f0": list(topology.qubits)}).items():
        qd.add_element(fl := FeedlineElement(fl_name))
        qd.add_connection(fl, [qubits[n].ports.readout() for n in names])
        feedlines_dict[fl_name] = fl

    return list(qubits.values()), edges, feedlines_dict


def _ladder_names(num_qubits: int, feedlines: dict | None) -> tuple[list, dict]:
    """The ladder's qubit names (first seen across ``feedlines``) and the feedlines dict."""
    feedlines = feedlines or {"f0": [f"q{i}" for i in range(num_qubits)]}
    return list(dict.fromkeys(q for names in feedlines.values() for q in names)), feedlines


def helper_configure_ladder(qd, num_qubits: int = 5, feedlines: dict | None = None):
    """A 1-D ladder of ``BasicTransmonElement`` qubits with cross-resonance edges between neighbours.

    ``feedlines`` maps feedline names to the ordered qubit names they read out
    (``{"f0": ["q0", "q1"], "f1": ["q2"]}``); the ladder follows the order the qubits are first
    seen. Without it, ``q0 .. q{num_qubits-1}`` share one feedline ``f0``.
    Returns ``(qubits, edges, feedlines)`` like :func:`helper_configure_topology`.
    """
    names, feedlines = _ladder_names(num_qubits, feedlines)
    return helper_configure_topology(qd, ladder(names), feedlines)


def purcell_helper_configure_ladder(qd, num_qubits: int = 5, feedlines: dict | None = None):
    """:func:`helper_configure_ladder` with ``TransmonElementPurcell`` qubits and sudden-net-zero edges."""
    if TransmonElementPurcell is None:
        raise ImportError("TransmonElementPurcell needs superconducting_qubit_tools.")
    names, feedlines = _ladder_names(num_qubits, feedlines)
    return helper_configure_topology(
        qd, ladder(names), feedlines, qubit_class=TransmonElementPurcell, edge_factory=sudden_net_zero_edge
    )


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
      ``qblox_scheduler.instrument_coordinator.utility`` only, with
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
    
    qs_logger = logging.getLogger("qblox_scheduler.instrument_coordinator.utility")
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

# Patch `to_yaml_file` with new quantify get_datadir and ruamel reset with representers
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
        
    # Ensure we are extracting the directory so we can append the custom filename
    directory = path if os.path.isdir(path) else os.path.dirname(path)
    if not directory:
        directory = "."
        
    # 1. Generate the exact filename format
    if add_timestamp:
        # Formats the UTC time as YYYY-MM-DD_HH-MM-SS
        timestamp = datetime.now(timezone.utc).strftime("%Y-%m-%d_%H-%M-%S")
        filename = f"{self.name}_{timestamp}_UTC.yaml"
    else:
        filename = f"{self.name}.yaml"
        
    full_filepath = os.path.join(directory, filename)
        
    # 2. Write to the file using your patched yaml configuration
    with open(full_filepath, "w") as file:
        yaml_utils.yaml.dump(self, file)
    return full_filepath
QuantumDevice.to_yaml_file = patched_to_yaml_file


# ---------------------------------------------------------------------------
# Nokhada telemetry (init_scripts._telemetry: helpers + the update_qoi publish patch)
# ---------------------------------------------------------------------------
# Configured through NOKHADA_URL / NOKHADA_TOKEN / NOKHADA_QPU (see README); when
# they are unset the helpers are no-ops that log a warning. Importing applies the patch.
from init_scripts._telemetry import setup_telemetry, telemetry_connector, patch_update_qoi  # noqa: E402,F401

patch_update_qoi(QuantumDevice)

