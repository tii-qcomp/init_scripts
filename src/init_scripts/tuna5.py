"""
Init script for TUNA-5 (Giulio Camillo, TII QRC, 2026-08-19).

Importing it creates ``quantum_device``; ``initialize()`` recreates it.
"""

import numpy as np  # noqa: F401  (for notebooks: from init_scripts.tuna5 import np)

from init_scripts._common import (
    FeedlineElement, TransmonElementPurcell, init_script, instruments, optional_import, start_grace, device_telemetry,  # noqa: F401
)
from init_scripts.hw_configs.cfg_tuna5 import HW_CONFIG_DICT

CLUSTER_IP    = "192.168.0.6"  # IP address of the cluster.
PLATFORM_NAME = "tuna5"        # Used for the data directory and device config file name.
LOAD_CFG_FILE = False          # Load the hardware config from the saved JSON file when it exists.
HW_CONFIG_DICT["hardware_description"]["cluster"]["ip"] = CLUSTER_IP

scqt = optional_import("superconducting_qubit_tools")
cal = optional_import("superconducting_qubit_tools.calibration_functions")
meas = optional_import("superconducting_qubit_tools.measurement_functions")
TunableCouplerTransmonElement = optional_import(
    "superconducting_qubit_tools.device_under_test.tunable_coupler_transmon_element:TunableCouplerTransmonElement"
)

QUBIT_FLUX = {"q0": "module8.out0", "q1": "module8.out1", "q2": "module8.out2", "q3": "module8.out3", "q4": "module6.out0"}
COUPLER_FLUX = {"02": "module4.out0", "12": "module4.out1", "23": "module4.out2", "24": "module4.out3"}


@init_script(PLATFORM_NAME, HW_CONFIG_DICT, load_cfg_file=LOAD_CFG_FILE)
def initialize(quantum_device):
    qubits = []
    for name in QUBIT_FLUX:
        quantum_device.add_element(q := TransmonElementPurcell(name))
        q.hardware_options.flux_bias_line.parameter(f"cluster.{QUBIT_FLUX[name]}_offset")
        qubits.append(q)

    for pair, channel in COUPLER_FLUX.items():
        quantum_device.add_edge(tc := TunableCouplerTransmonElement(
            name=f"tc{pair}", child_element_name=f"q{pair[0]}", parent_element_name=f"q{pair[1]}"))
        tc.hardware_options.flux_bias_line.parameter(f"cluster.{channel}_offset")

    quantum_device.add_element(feedline := FeedlineElement("f0"))
    quantum_device.add_connection(feedline, [q.ports.readout() for q in qubits])

    # Initial values, overridden by the calibration snapshots
    for q, f01, readout in zip(qubits, [5.347e9, 5.486e9, 5.515e9, 5.582e9, 5.710e9],
                               [7.01e9, 7.21e9, 7.40e9, 7.60e9, 7.79e9]):
        q.clock_freqs.f01(f01)
        q.clock_freqs.readout(readout)


quantum_device = initialize()
instrument_coordinator, meas_ctrl, nested_meas_ctrl = instruments(PLATFORM_NAME).values()  # module-level handles
telemetry = device_telemetry(quantum_device)  # Nokhada handle: .enabled, .ping(), .device_state(), .publish_update(a, ...)
qubits = [quantum_device.get_element(f"q{i}") for i in range(5)]
q0, q1, q2, q3, q4 = qubits
tunable_couplers = [quantum_device.get_element(f"tc{pair}") for pair in COUPLER_FLUX]
tc02, tc12, tc23, tc24 = tunable_couplers
f0 = quantum_device.get_element("f0")
feedlines = [f0]

# Turn on TWPAs
import pyvisa  # noqa: E402

addresses = ['192.168.0.36']
freqs = [6400]#[8468] #MHz
amps = [3.4]#[-13.8] #dB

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
