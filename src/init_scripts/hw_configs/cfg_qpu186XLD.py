# For for Pydantic V2 is to define the configuration entirely as a native Python dictionary without instantiating the Pydantic models at all

drive_modules = ["9", "8", "7", "6"]
probe_module = ["18", "20"]
num_qubits = 8

qubit_names = [f'q{i}' for i in range(num_qubits)]  # ["q0", "q1", ...]

# Define as a pure dictionary to bypass Pydantic instantiation conflicts
HW_CONFIG_DICT = {
    "config_type" : "superconducting_qubit_tools.backends.hardware_description.QbloxHardwareCompilationConfig",
    "hardware_description": {
        "cluster": {
            "instrument_type": "Cluster",
            "ref": "internal",
            "sequence_to_file": False,
            "modules": {
                **{
                    str(slot): {
                        "instrument_type": "QCM_RF",
                        "complex_output_0": {"distortion_correction_latency_compensation": 0}, # 0 maps to NO_DELAY_COMP
                        "complex_output_1": {"distortion_correction_latency_compensation": 0}
                    }
                    for slot in drive_modules
                },
                **{
                    str(slot): {
                        "instrument_type": "QRM_RF",
                        "complex_output_0": {"distortion_correction_latency_compensation": 0},
                        "complex_input_0": {"distortion_correction_latency_compensation": 0}
                    }
                    for slot in probe_module
                },
            }
        }
    },
    "hardware_options": {
        "latency_corrections": {},
        "modulation_frequencies": {
            # e.g "q0:res-q0.ro": {"lo_freq": 7.26e9}, ...
            **{
                f"q{i}:{tipo1}-q{i}.{tipo2}": {"lo_freq": 7.1e9 if tipo1 == "res" and tipo2 == "ro" else 5.65e9}
                for (tipo1, tipo2) in [("res", "ro"), ("mw", "01"), ("mw", "12")]
                for i in range(num_qubits)
            },
            **{
                # For cross resonance
                f'{control}:{tipo1}-{target}.{tipo2}': {"lo_freq": 5.65e9}
                for a, b in zip(qubit_names, qubit_names[1:])
                for control, target in ((a, b), (b, a))
                for (tipo1, tipo2) in [("mw", "01")]
            },
            "f0:in-f0.ro": {"lo_freq": 7.1e9},
            "f1:in-f1.ro": {"lo_freq": 7.26e9},
        }, 
        "output_att": {
            # e.g "q0:res-q0.ro": 36, ...
            **{
                f"q{i}:{tipo1}-q{i}.{tipo2}": 36 if tipo1 == "res" and tipo2 == "ro" else 10
                for (tipo1, tipo2) in [("res", "ro"), ("mw", "01"), ("mw", "12")]
                for i in range(num_qubits)
            },
        },
        "input_gain": {
            # e.g "q0:res-q0.ro": {'gain_I':0, 'gain_Q':0), ...
            f"q{i}:{tipo1}-q{i}.{tipo2}": {"gain_I": 0, "gain_Q": 0}
            for (tipo1, tipo2) in [("res", "ro")]
            for i in range(num_qubits)
        },
        "mixer_corrections": {
            **{
                f"q{i}:{tipo1}-q{i}.{tipo2}": {
                    "dc_offset_i": 0.0,
                    "dc_offset_q": 0.0,
                    "auto_lo_cal": "off",
                    "auto_sideband_cal": "on_interm_freq_change"
                }
                for (tipo1, tipo2) in [("res", "ro"), ("mw", "01"), ("mw", "12")]
                for i in range(num_qubits)
            },
            # For cross resonance
            **{
                f"{control}:{tipo1}-{target}.{tipo2}": {
                    "dc_offset_i": 0.0,
                    "dc_offset_q": 0.0,
                    "auto_lo_cal": "off",
                    "auto_sideband_cal": "on_interm_freq_change"
                }
                for a, b in zip(qubit_names, qubit_names[1:])
                for control, target in ((a, b), (b, a))
                for (tipo1, tipo2) in [("mw", "01")]
            }
        },
    },
    "connectivity": {
        "graph": [
            ("cluster.module9.complex_output_0", "q0:mw"),
            ("cluster.module9.complex_output_1", "q1:mw"),
            ("cluster.module8.complex_output_0", "q2:mw"),
            ("cluster.module8.complex_output_1", "q3:mw"),
            ("cluster.module7.complex_output_0", "q4:mw"),
            ("cluster.module7.complex_output_1", "q5:mw"),
            ("cluster.module6.complex_output_0", "q6:mw"),
            ("cluster.module6.complex_output_1", "q7:mw"),
            ("cluster.module20.complex_output_0", "q0:res"),
            ("cluster.module20.complex_output_0", "q1:res"),
            ("cluster.module20.complex_output_0", "q2:res"),
            ("cluster.module20.complex_output_0", "q3:res"),
            ("cluster.module18.complex_output_0", "q4:res"),
            ("cluster.module18.complex_output_0", "q5:res"),
            ("cluster.module18.complex_output_0", "q6:res"),
            ("cluster.module18.complex_output_0", "q7:res"),
            ("cluster.module18.complex_output_0", "f1:in"),
            ("cluster.module20.complex_output_0", "f0:in"),
        ]
    }
}