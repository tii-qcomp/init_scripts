HW_CONFIG_DICT = {
    'config_type': 'quantify_scheduler.backends.qblox_backend.QbloxHardwareCompilationConfig',
    'hardware_description': {
        'cluster': {
            'instrument_type': 'Cluster',
            'ref': 'internal',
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
            'q0:res-q0.ro': {'lo_freq': 7192516850.0},
            'q1:res-q1.ro': {'lo_freq': 7192516850.0},
            'q2:res-q2.ro': {'lo_freq': 7192516850.0},
            'q3:res-q3.ro': {'lo_freq': 7192516850.0},
            'q0:mw-q0.01': {'lo_freq': 4232960499.0},
            'q0:mw-q0.12': {'lo_freq': 4232960499.0},
            'q1:mw-q1.01': {'lo_freq': 3639000000.0},
            'q1:mw-q1.12': {'lo_freq': 3639000000.0},
            'q2:mw-q2.01': {'lo_freq': 3668852717.0},
            'q2:mw-q2.12': {'lo_freq': 3668852717.0},
            'q3:mw-q3.01': {'lo_freq': 3822547704.0},
            'q3:mw-q3.12': {'lo_freq': 3822547704.0},
        },
        'output_att': {
            'q0:res-q0.ro': 48,
            'q1:res-q1.ro': 48,
            'q2:res-q2.ro': 48,
            'q3:res-q3.ro': 48,
            'q0:mw-q0.01': 6,
            'q0:mw-q0.12': 6,
            'q1:mw-q1.01': 6,
            'q1:mw-q1.12': 6,
            'q2:mw-q2.01': 10,
            'q2:mw-q2.12': 10,
            'q3:mw-q3.01': 6,
            'q3:mw-q3.12': 6,
            'f0:in-f0.ro': 48,
        },
        'mixer_corrections': {
            'q0:mw-q0.01': {
                'auto_lo_cal': 'on_lo_interm_freq_change',
                'auto_sideband_cal': 'off',
                'dc_offset_i': None,
                'dc_offset_q': None,
                'amp_ratio': 1.0,
                'phase_error': -0.0
            },
            'q0:mw-q0.12': {
                'auto_lo_cal': 'on_lo_interm_freq_change',
                'auto_sideband_cal': 'off',
                'dc_offset_i': None,
                'dc_offset_q': None,
                'amp_ratio': 1.0,
                'phase_error': 0.0
            },
            'q0:res-q0.ro': {
                'auto_lo_cal': 'on_lo_interm_freq_change',
                'auto_sideband_cal': 'off',
                'dc_offset_i': None,
                'dc_offset_q': None,
                'amp_ratio': 1.0,
                'phase_error': 0.0
            },
            'q1:mw-q1.01': {
                'auto_lo_cal': 'on_lo_interm_freq_change',
                'auto_sideband_cal': 'off',
                'dc_offset_i': None,
                'dc_offset_q': None,
                'amp_ratio': 1.0,
                'phase_error': -0.0
            },
            'q1:mw-q1.12': {
                'auto_lo_cal': 'on_lo_interm_freq_change',
                'auto_sideband_cal': 'off',
                'dc_offset_i': None,
                'dc_offset_q': None,
                'amp_ratio': 1.0,
                'phase_error': 0.0
            },
            'q1:res-q1.ro': {
                'auto_lo_cal': 'on_lo_interm_freq_change',
                'auto_sideband_cal': 'off',
                'dc_offset_i': None,
                'dc_offset_q': None,
                'amp_ratio': 1.0,
                'phase_error': 0.0
            },
            'q2:mw-q2.01': {
                'auto_lo_cal': 'on_lo_interm_freq_change',
                'auto_sideband_cal': 'off',
                'dc_offset_i': None,
                'dc_offset_q': None,
                'amp_ratio': 1.0,
                'phase_error': -0.0
            },
            'q2:mw-q2.12': {
                'auto_lo_cal': 'on_lo_interm_freq_change',
                'auto_sideband_cal': 'off',
                'dc_offset_i': None,
                'dc_offset_q': None,
                'amp_ratio': 1.0,
                'phase_error': 0.0
            },
            'q2:res-q2.ro': {
                'auto_lo_cal': 'on_lo_interm_freq_change',
                'auto_sideband_cal': 'off',
                'dc_offset_i': None,
                'dc_offset_q': None,
                'amp_ratio': 1.0,
                'phase_error': 0.0
            },
            'q3:mw-q3.01': {
                'auto_lo_cal': 'on_lo_interm_freq_change',
                'auto_sideband_cal': 'off',
                'dc_offset_i': None,
                'dc_offset_q': None,
                'amp_ratio': 1,
                'phase_error': 0.0
            },
            'q3:mw-q3.12': {
                'auto_lo_cal': 'on_lo_interm_freq_change',
                'auto_sideband_cal': 'on_interm_freq_change',
                'dc_offset_i': None,
                'dc_offset_q': None,
                'amp_ratio': 1.0,
                'phase_error': 0.0
            },
            'q3:res-q3.ro': {
                'auto_lo_cal': 'on_lo_interm_freq_change',
                'auto_sideband_cal': 'off',
                'dc_offset_i': None,
                'dc_offset_q': None,
                'amp_ratio': 1.0,
                'phase_error': 0.0
            },
            'f0:in-f0.ro': {
                'auto_lo_cal': 'on_lo_interm_freq_change',
                'auto_sideband_cal': 'on_interm_freq_change',
                'dc_offset_i': None,
                'dc_offset_q': None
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
            'q0:fl-cl0.baseband': -3.26e-07,
            'q1:fl-cl0.baseband': -3.26e-07,
            'q2:fl-cl0.baseband': -3.26e-07,
            'q3:fl-cl0.baseband': -3.26e-07,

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