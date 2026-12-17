# ---------------------------------------------------------------------------
# Quantify Pydantic Types
# ---------------------------------------------------------------------------
from quantify.backends.types.common import Connectivity, ModulationFrequencies
from quantify.backends.qblox_scheduler.types import QbloxHardwareDescription, QbloxMixerCorrections, QbloxRealInputGain
from quantify.backends.qblox_scheduler import QbloxHardwareOptions

from qblox_scheduler.backends.types.qblox import (
    QRMRFDescription, QCMRFDescription,
)
from qblox_scheduler.backends.types.qblox import ComplexChannelDescription
from qblox_scheduler.backends.qblox.enums import DistortionCorrectionLatencyEnum, LoCalEnum, SidebandCalEnum
from scqt_tools.utils import import_first

# SCQT's config, or quantify's when superconducting_qubit_tools does not import
QbloxHardwareCompilationConfig = import_first(
    "superconducting_qubit_tools.backends.hardware_description:QbloxHardwareCompilationConfig",
    "quantify.backends.qblox_scheduler:QbloxSchedulerHardwareCompilationConfig",
)
drive_modules = ["8", "10", "12", "14"]
probe_module = ["18", "20"]
num_qubits = 8
qubit_names = [f"q{i}" for i in range(num_qubits)]

HW_CONFIG_DICT = {
    'config_type': f"{QbloxHardwareCompilationConfig.__module__}.{QbloxHardwareCompilationConfig.__qualname__}",
    **QbloxHardwareCompilationConfig(
        hardware_description = {
            "cluster": QbloxHardwareDescription(
                instrument_type="Cluster",
                ref="internal", # The reference source for the instrument.
                sequence_to_file=False, # Write sequencer programs to files for (all modules in this) instrument.
                modules={
                    **{f"{slot}": QCMRFDescription(complex_output_0=ComplexChannelDescription(distortion_correction_latency_compensation=DistortionCorrectionLatencyEnum.NO_DELAY_COMP),
                                           complex_output_1=ComplexChannelDescription(distortion_correction_latency_compensation=DistortionCorrectionLatencyEnum.NO_DELAY_COMP))
                       for slot in drive_modules # QCMRF Modules
                    },
                    **{f"{slot}": QRMRFDescription(complex_output_0 = ComplexChannelDescription(distortion_correction_latency_compensation = DistortionCorrectionLatencyEnum.NO_DELAY_COMP), 
                                           complex_input_0 = ComplexChannelDescription(distortion_correction_latency_compensation = DistortionCorrectionLatencyEnum.NO_DELAY_COMP))
                       for slot in probe_module # QRMRF Modules
                    },
                }
            )
        },
        hardware_options = QbloxHardwareOptions(
            latency_corrections={},
            modulation_frequencies= {
                # e.g "q0:res-q0.ro": {"lo_freq": 7.26e9}, ...
                **{
                    f"q{i}:{tipo1}-q{i}.{tipo2}":
                        ModulationFrequencies(lo_freq=7.1e9) if tipo1 == "res" and tipo2 == "ro" else
                        ModulationFrequencies(lo_freq=3.9e9 + i * 0.2e9)
                    for (tipo1, tipo2) in [("res", "ro"), ("mw", "01"), ("mw", "12")]
                    for i in range(num_qubits)
                },
                **{
                    # For cross resonance
                    f'q{control}:{tipo1}-q{target}.{tipo2}':
                        ModulationFrequencies(lo_freq=3.9e9)
                    for a, b in zip(qubit_names, qubit_names[1:])
                    for control, target in ((a, b), (b, a))
                    for (tipo1, tipo2) in [("mw", "01")]
                },
                "f0:in-f0.ro": ModulationFrequencies(lo_freq=7.1e9),
                "f1:in-f1.ro": ModulationFrequencies(lo_freq=7.26e9),
            }, 
            output_att={
                # e.g "q0:res-q0.ro": 36, ...
                **{
                    f"q{i}:{tipo1}-q{i}.{tipo2}": 36 if tipo1 == "res" and tipo2 == "ro" else 10
                    for (tipo1, tipo2) in [("res", "ro"), ("mw", "01"), ("mw", "12")]
                    for i in range(num_qubits)
                },
            },
            input_gain={
                # e.g "q0:res-q0.ro": {'gain_I':0, 'gain_Q':0), ...
                f"q{i}:{tipo1}-q{i}.{tipo2}": QbloxRealInputGain(gain_I=0, gain_Q=0)
                for (tipo1, tipo2) in [("res", "ro")]
                for i in range(num_qubits)
            },
            mixer_corrections={
                        **{
                            f"q{i}:{tipo1}-q{i}.{tipo2}": QbloxMixerCorrections(
                                dc_offset_i = 0.0,
                                dc_offset_q = 0.0,
                                amp_ratio = None,
                                phase_error = None,
                                auto_lo_cal= LoCalEnum.OFF , #"on_lo_interm_freq_change",
                                auto_sideband_cal= SidebandCalEnum.ON_INTERM_FREQ_CHANGE , #"on_interm_freq_change"
                            )
                            for (tipo1, tipo2) in [("res", "ro"), ("mw", "01"), ("mw", "12")]
                            for i in range(num_qubits)
                        },
                        # For cross resonance
                        **{
                            f"q{control}:{tipo1}-q{target}.{tipo2}": QbloxMixerCorrections(
                                dc_offset_i = 0.0,
                                dc_offset_q = 0.0,
                                amp_ratio = None,
                                phase_error = None,
                                auto_lo_cal= LoCalEnum.OFF , #"on_lo_interm_freq_change",
                                auto_sideband_cal= SidebandCalEnum.ON_INTERM_FREQ_CHANGE , #"on_interm_freq_change"
                            )
                            
                            for a, b in zip(qubit_names, qubit_names[1:])
                            for control, target in ((a, b), (b, a))
                            for (tipo1, tipo2) in [("mw", "01")]
                        }
            },
            # Parameters not defined nedd to be set as {} to avoid errors
            input_att = {},
            sequencer_options = {}, 
            digitization_thresholds = {},
            crosstalk = {}, 
            distortion_corrections = {}, 
            # Distortions correction for flux lines (example, modify as needed)
            # distortion_corrections = {
            #     f"q{i}:fl-cl0.baseband": QbloxHardwareDistortionCorrection(
            #         filter_func="scipy.signal.lfilter",
            #             input_var_name="x",
            #             kwargs={
            #                 "b": [0, 0.25, 0.5],
            #                 "a": [1]
            #             },
            #             clipping_values=[-2.5, 2.5]
            #         ) for i in range(num_qubits)
            # },
        ),
        connectivity=Connectivity.model_validate(
            {"graph": [
                ("cluster.module14.complex_output_0", "q0:mw"),
                ("cluster.module14.complex_output_1", "q1:mw"),
                ("cluster.module12.complex_output_0", "q2:mw"),
                ("cluster.module12.complex_output_1", "q3:mw"),
                ("cluster.module10.complex_output_0", "q4:mw"),
                ("cluster.module10.complex_output_1", "q5:mw"),
                ("cluster.module8.complex_output_0", "q6:mw"),
                ("cluster.module8.complex_output_1", "q7:mw"),
                ("cluster.module18.complex_output_0", "q0:res"),
                ("cluster.module18.complex_output_0", "q1:res"),
                ("cluster.module18.complex_output_0", "q2:res"),
                ("cluster.module18.complex_output_0", "q3:res"),
                ("cluster.module20.complex_output_0", "q4:res"),
                ("cluster.module20.complex_output_0", "q5:res"),
                ("cluster.module20.complex_output_0", "q6:res"),
                ("cluster.module20.complex_output_0", "q7:res"),
                ("cluster.module20.complex_output_0", "f1:in"),
                ("cluster.module18.complex_output_0", "f0:in"),
            ]}
        ).model_dump(),
    ).model_dump(),
}