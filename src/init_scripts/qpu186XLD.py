"""
Init script for TII QPU186XLD (Juan Villegas, TII QRC, 2026-08-03).

Importing it creates ``quantum_device``; ``initialize()`` recreates it.
"""

import numpy as np  # noqa: F401  (for notebooks: from init_scripts.qpu186XLD import np)

from init_scripts._common import (
    helper_configure_ladder, helper_defaults, init_script, instruments, optional_import, start_grace, device_telemetry,  # noqa: F401
)
from init_scripts.hw_configs.cfg_qpu186XLD import HW_CONFIG_DICT

CLUSTER_IP    = "192.168.0.3"  # IP address of the cluster.
PLATFORM_NAME = "qpu186XLD"        # Used for the data directory and device config file name.
NOKHADA_QPU   = "qpu186"           # QPU id on the Nokhada dashboard (the platform name when None).
LOAD_CFG_FILE = True            # Load the hardware config from the saved JSON file when it exists.
HW_CONFIG_DICT["hardware_description"]["cluster"]["ip"] = CLUSTER_IP

scqt = optional_import("superconducting_qubit_tools")
cal = optional_import("superconducting_qubit_tools.calibration_functions")
meas = optional_import("superconducting_qubit_tools.measurement_functions")


@init_script(PLATFORM_NAME, HW_CONFIG_DICT, load_cfg_file=LOAD_CFG_FILE, dashboard_qpu=NOKHADA_QPU)
def initialize(quantum_device, load_defaults=True):
    helper_configure_ladder(quantum_device, feedlines={"f0": ["q0", "q1", "q2", "q3"], "f1": ["q4", "q5", "q6", "q7"]})
    if load_defaults:  # initial values, overridden by the calibration snapshots
        helper_defaults(
            quantum_device,
            clocks=[3.654e9, 3.805e9, 3.744e9, 4.063e9, 3.88e9, 3.705e9, 3.907e9, 4.328e9],
            readouts=[7.0454e9, 7.1238e9, 7.2181e9, 7.3131e9, 7.0166e9, 7.1178e9, 7.2236e9, 7.3211e9],
        )


quantum_device = initialize()
instrument_coordinator, meas_ctrl, nested_meas_ctrl = instruments(PLATFORM_NAME).values()  # module-level handles
telemetry = device_telemetry(quantum_device)  # Nokhada handle: .enabled, .ping(), .device_state(), .publish_update(a, ...)
qubits = [quantum_device.get_element(f"q{i}") for i in range(8)]
q0, q1, q2, q3, q4, q5, q6, q7 = qubits
feedlines = [quantum_device.get_element(f"f{i}") for i in range(2)]
f0, f1 = feedlines

# Turn on TWPAs
import pyvisa

addresses = ['192.168.0.39', '192.168.0.37']
freqs = [6360, 6470] #MHz
amps = [-0.1, -0.8] #dB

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
