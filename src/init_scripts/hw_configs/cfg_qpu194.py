HW_CONFIG_DICT = {
    'config_type': 'superconducting_qubit_tools.backends.hardware_description.QbloxHardwareCompilationConfig',
    'hardware_description': {
        'cluster': {
            'instrument_type': 'Cluster',
            'ref': 'internal',
            "sequence_to_file": False,
            'modules': {
                '2': {
                    'instrument_type': 'QCM',
                    'real_output_0': {'distortion_correction_latency_compensation': 30},
                    'real_output_1': {'distortion_correction_latency_compensation': 30},
                    'real_output_2': {'distortion_correction_latency_compensation': 30},
                    'real_output_3': {'distortion_correction_latency_compensation': 30}
                },
                '6': {'instrument_type': 'QCM_RF'},
                '8': {'instrument_type': 'QCM_RF'},
                '20': {'instrument_type': 'QRM_RF'}
            }
        }
    },
    'hardware_options': {
        'modulation_frequencies': {
            'q0:res-q0.ro': {'lo_freq': 7.1958e9},
            'q1:res-q1.ro': {'lo_freq': 7.1958e9},
            'q2:res-q2.ro': {'lo_freq': 7.1958e9},
            'q3:res-q3.ro': {'lo_freq': 7.1958e9},
            'q0:mw-q0.01': {'lo_freq': 4.72e9},
            'q0:mw-q0.12': {'lo_freq': 4.72e9},
            'q1:mw-q1.01': {'lo_freq': 4.22e9},
            'q1:mw-q1.12': {'lo_freq': 4.22e9},
            'q2:mw-q2.01': {'lo_freq': 4.04e9},
            'q2:mw-q2.12': {'lo_freq': 4.04e9},
            'q3:mw-q3.01': {'lo_freq': 4.22e9},
            'q3:mw-q3.12': {'lo_freq': 4.22e9},
        },
        'output_att': {
            'q0:res-q0.ro': 50,
            'q1:res-q1.ro': 50,
            'q2:res-q2.ro': 50,
            'q3:res-q3.ro': 50,
            'q0:mw-q0.01': 8,
            'q0:mw-q0.12': 8,
            'q1:mw-q1.01': 8,
            'q1:mw-q1.12': 8,
            'q2:mw-q2.01': 8,
            'q2:mw-q2.12': 8,
            'q3:mw-q3.01': 8,
            'q3:mw-q3.12': 8,
            'f0:in-f0.ro': 10,
        },
        'mixer_corrections': {
            'q0:mw-q0.01': {
                'auto_lo_cal': 'off',
                'auto_sideband_cal': 'off',
                'dc_offset_i': 0,
                'dc_offset_q': 0,
                'amp_ratio': 1.0,
                'phase_error': 0
            },
            'q0:mw-q0.12': {
                'auto_lo_cal': 'off',
                'auto_sideband_cal': 'off',
                'dc_offset_i': 0,
                'dc_offset_q': 0,
                'amp_ratio': 1.0,
                'phase_error': 0.0
            },
            'q0:res-q0.ro': {
                'auto_lo_cal': 'off',
                'auto_sideband_cal': 'off',
                'dc_offset_i': 0,
                'dc_offset_q': 0,
                'amp_ratio': 1.0,
                'phase_error': 0.0
            },
            'q1:mw-q1.01': {
                'auto_lo_cal': 'off',
                'auto_sideband_cal': 'off',
                'dc_offset_i': 0,
                'dc_offset_q': 0,
                'amp_ratio': 1.0,
                'phase_error': 0.0
            },
            'q1:mw-q1.12': {
                'auto_lo_cal': 'on_lo_interm_freq_change',
                'auto_sideband_cal': 'on_interm_freq_change',
                'dc_offset_i': 0,
                'dc_offset_q': 0,
                'amp_ratio': 1.0,
                'phase_error': 0.0
            },
            'q1:res-q1.ro': {
                'auto_lo_cal': 'off',
                'auto_sideband_cal': 'off',
                'dc_offset_i': 0,
                'dc_offset_q': 0,
                'amp_ratio': 1.0,
                'phase_error': 0.0
            },
            'q2:mw-q2.01': {
                'auto_lo_cal': 'off',
                'auto_sideband_cal': 'off',
                'dc_offset_i': 0,
                'dc_offset_q': 0,
                'amp_ratio': 1.0,
                'phase_error': 0.0
            },
            'q2:mw-q2.12': {
                'auto_lo_cal': 'off',
                'auto_sideband_cal': 'off',
                'dc_offset_i': 0,
                'dc_offset_q': 0,
                'amp_ratio': 1.0,
                'phase_error': 0.0
            },
            'q2:res-q2.ro': {
                'auto_lo_cal': 'off',
                'auto_sideband_cal': 'off',
                'dc_offset_i': 0,
                'dc_offset_q': 0,
                'amp_ratio': 1.0,
                'phase_error': 0.0
            },
            'q3:mw-q3.01': {
                'auto_lo_cal': 'off',
                'auto_sideband_cal': 'off',
                'dc_offset_i': 0,
                'dc_offset_q': 0,
                'amp_ratio': 1.0,
                'phase_error': 0.0
            },
            'q3:mw-q3.12': {
                'auto_lo_cal': 'off',
                'auto_sideband_cal': 'off',
                'dc_offset_i': 0,
                'dc_offset_q': 0,
                'amp_ratio': 1.0,
                'phase_error': 0.0
            },
            'q3:res-q3.ro': {
                'auto_lo_cal': 'off',
                'auto_sideband_cal': 'off',
                'dc_offset_i': 0,
                'dc_offset_q': 0,
                'amp_ratio': 1.0,
                'phase_error': 0.0
            },
            'f0:in-f0.ro': {
                'auto_lo_cal': 'off',
                'auto_sideband_cal': 'off',
                'dc_offset_i': 0,
                'dc_offset_q': 0,
                'amp_ratio': 1.0,
                'phase_error': 0.0
            }
        },
        'latency_corrections': {
            'q0:mw-q0.01': 0.0,
            'q0:mw-q0.12': 0.0,
            'q1:mw-q1.01': 0.0,
            'q1:mw-q1.12': 0.0,
            'q2:mw-q2.01': 0.0,
            'q2:mw-q2.12': 0.0,
            'q3:mw-q3.01': 0.0,
            'q3:mw-q3.12': 0.0,
            'q0:fl-cl0.baseband': -3.2e-07,
            'q1:fl-cl0.baseband': -3.24e-07,
            'q2:fl-cl0.baseband': -3.26e-07,
            'q3:fl-cl0.baseband': -3.3e-07,
        },
        'distortion_corrections': {}
    },
    'connectivity': {
        'graph': [
            ['cluster.module6.complex_output_0', 'q0:mw'],
            ['cluster.module6.complex_output_1', 'q1:mw'],
            ['cluster.module8.complex_output_0', 'q2:mw'],
            ['cluster.module8.complex_output_1', 'q3:mw'],
            ['cluster.module20.complex_output_0', 'q0:res'],
            ['cluster.module20.complex_output_0', 'q1:res'],
            ['cluster.module20.complex_output_0', 'q2:res'],
            ['cluster.module20.complex_output_0', 'q3:res'],
            ['cluster.module20.complex_output_0', 'f0:in'],
            ['cluster.module2.real_output_0', 'q0:fl'],
            ['cluster.module2.real_output_1', 'q1:fl'],
            ['cluster.module2.real_output_2', 'q2:fl'],
            ['cluster.module2.real_output_3', 'q3:fl'],
        ]
    }
}