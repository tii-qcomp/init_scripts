"""
Init script for <PLATFORM> (<author>, TII QRC, <YYYY-MM-DD>).

Importing it creates ``quantum_device``; ``initialize()`` recreates it.
Copy this file to ``src/init_scripts/<platform>.py`` and fill in the marked values.
"""

import numpy as np  # noqa: F401  (for notebooks: from init_scripts.<platform> import np)

from init_scripts._common import (  # noqa: F401
    cross_resonance_edges, helper_configure_topology, helper_defaults, init_script, instruments, optional_import,
    start_grace, sudden_net_zero_edge, telemetry_connector, tunable_coupler_edge,
)
from init_scripts.hw_configs.cfg_<platform> import HW_CONFIG_DICT
from init_scripts.topologies import heavy_hex, hexagonal, ladder, square, star, surface_code  # noqa: F401

CLUSTER_IP    = "192.168.0.X"   # IP address of the cluster.
PLATFORM_NAME = "<platform>"    # Used for the data directory and device config file name.
NOKHADA_QPU   = None            # QPU id on the Nokhada dashboard when it differs from PLATFORM_NAME.
LOAD_CFG_FILE = True            # Load the hardware config from the saved JSON file when it exists.
HW_CONFIG_DICT["hardware_description"]["cluster"]["ip"] = CLUSTER_IP

scqt = optional_import("superconducting_qubit_tools")
cal = optional_import("superconducting_qubit_tools.calibration_functions")
meas = optional_import("superconducting_qubit_tools.measurement_functions")

# -- Topology: pick one (see init_scripts.topologies) --
TOPOLOGY = ladder(5)                         # q0 - q1 - q2 - q3 - q4
# TOPOLOGY = square(rows=2, cols=4)          # grid, q0 .. q7
# TOPOLOGY = hexagonal(rows=3, cols=4)       # honeycomb, up to three neighbours each
# TOPOLOGY = heavy_hex(rows=2, cols=5)       # IBM-style heavy hexagon
# TOPOLOGY = star(5, centre=2)               # q2 coupled to q0, q1, q3, q4
# TOPOLOGY = surface_code(distance=3, n_logical=2)   # 21 data + 12 X + 8 Z qubits (arXiv:2611.23165)
FEEDLINES = {"f0": TOPOLOGY.qubits}          # feedline name -> qubits it reads out
EDGE = cross_resonance_edges                 # or sudden_net_zero_edge / tunable_coupler_edge (child, parent)


@init_script(PLATFORM_NAME, HW_CONFIG_DICT, load_cfg_file=LOAD_CFG_FILE, dashboard_qpu=NOKHADA_QPU)
def initialize(quantum_device, load_defaults=True):
    helper_configure_topology(quantum_device, TOPOLOGY, FEEDLINES, edge_factory=EDGE)
    if load_defaults:  # initial values, overridden by the calibration snapshots
        helper_defaults(
            quantum_device,
            clocks=[4.0e9, 4.1e9, 4.2e9, 4.3e9, 4.4e9],
            readouts=[7.0e9, 7.1e9, 7.2e9, 7.3e9, 7.4e9],
        )


quantum_device = initialize()
instrument_coordinator, meas_ctrl, nested_meas_ctrl = instruments(PLATFORM_NAME).values()  # module-level handles
telemetry = telemetry_connector(quantum_device)  # the Nokhada connector, or None
qubits = [quantum_device.get_element(q) for q in TOPOLOGY.qubits]
feedlines = {name: quantum_device.get_element(name) for name in FEEDLINES}
globals().update({q.name: q for q in qubits})    # q0, q1, ... (or d1, x1, z1, ...) at module level
