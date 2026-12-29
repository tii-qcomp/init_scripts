"""
Init script for qpu194 (Sarah and Juan, TII QRC, 2026-12-23).

Importing it creates ``quantum_device``; ``initialize()`` recreates it.
"""

PLATFORM_NAME = 'qpu194'
CLUSTER_IP = "192.168.0.22" 
QUBIT_FLUX = {"q0": "module2.out0", "q1": "module2.out1", "q2": "module2.out2", "q3": "module2.out3"}
EDGES = {'01','12','23'}
LOAD_CFG_FILE = True

from init_scripts.hw_configs.cfg_qpu194 import HW_CONFIG_DICT
HW_CONFIG_DICT["hardware_description"]["cluster"]["ip"] = CLUSTER_IP

import logging
import os
from contextlib import suppress
from pathlib import Path

import numpy as np  # noqa: F401  (for notebooks: from init_scripts.qw5q import np)
from qcodes.instrument import Instrument
from quantify.data.handling import get_datadir, set_datadir
from quantify.instrument_coordinator.utility import search_settable_param

from init_scripts._common import (
    BasicTransmonElement, FeedlineElement, InstrumentMonitorPublisher, SuddenNetZeroEdge,
    optional_import, print_versions, setup_cluster, setup_device, setup_instrument_coordinator,
    init_script, instruments, start_grace, device_telemetry,
    setup_logging, setup_telemetry, setup_utilities,
)

scqt = optional_import("superconducting_qubit_tools")
cal = optional_import("superconducting_qubit_tools.calibration_functions")
meas = optional_import("superconducting_qubit_tools.measurement_functions")

print_versions()

# -- Logging setup --
setup_logging(PLATFORM_NAME)
logger = logging.getLogger(PLATFORM_NAME)


@init_script(PLATFORM_NAME, HW_CONFIG_DICT, load_cfg_file=LOAD_CFG_FILE)
def initialize(quantum_device):
    qubits = []
    for name in QUBIT_FLUX:
        quantum_device.add_element(q := BasicTransmonElement(name))
        q.hardware_options.flux_bias_line.parameter(f"cluster.{QUBIT_FLUX[name]}_offset")
        qubits.append(q)

    for pair in EDGES:
        quantum_device.add_edge(edge := SuddenNetZeroEdge(
            child_element_name=f"q{pair[0]}", 
            parent_element_name=f"q{pair[1]}"))

    quantum_device.add_element(feedline := FeedlineElement("f0"))
    quantum_device.add_connection(feedline, [q.ports.readout() for q in qubits])

    # Initial values, overridden by the calibration snapshots
    for q, f01, readout in zip(qubits, # quit names
                               [4.79e9, 4.29e9, 4.11e9, 4.29e9], # qubit frequencies
                               [7.04e9, 7.14e9, 7.24e9, 7.35e9]): # readout frequencies
        q.clock_freqs.f01(f01)
        q.clock_freqs.readout(readout)

# Actual initialization
quantum_device = initialize()
instrument_coordinator, meas_ctrl, nested_meas_ctrl = instruments(PLATFORM_NAME).values()  # module-level handles
telemetry = device_telemetry(quantum_device)  # Nokhada handle: .enabled, .ping(), .device_state(), .publish_update(a, ...)

# Objects you can import to make life easy
qubits = [quantum_device.get_element(f"q{i}") for i in range(4)]
q0, q1, q2, q3 = qubits

# turn on TWPA pump
import pyvisa

ip_address = '192.168.0.32'
rm = pyvisa.ResourceManager()
sgs = rm.open_resource(f'TCPIP0::{ip_address}::inst0::INSTR')
print(sgs.query('OUTP?'))
sgs.close()


#Remove npoisy wanrting
import warnings

warnings.filterwarnings(
    "ignore",
    message=r"Exact capabilities for ISA version .* not found, using capabilities for version .*\.",
    category=UserWarning,
    module=r"^qblox_scheduler\.backends\.qblox\.compiler_abc$",
)