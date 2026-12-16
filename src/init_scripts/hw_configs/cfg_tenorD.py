# ---------------------------------------------------------------------------
# Quantify Pydantic Types
# ---------------------------------------------------------------------------
from quantify.backends.types.common import Connectivity, ModulationFrequencies
from quantify.backends.qblox_scheduler.types import QbloxHardwareDescription, QbloxMixerCorrections, QbloxRealInputGain
from quantify.backends.qblox_scheduler import QbloxHardwareOptions

from qblox_scheduler.backends.types.qblox import (
    QRMRFDescription, QCMRFDescription, QCMDescription,
)
from qblox_scheduler.backends.types.qblox import ComplexChannelDescription, RealChannelDescription
from qblox_scheduler.backends.qblox.enums import DistortionCorrectionLatencyEnum, LoCalEnum, SidebandCalEnum
from scqt_tools.utils import import_first

# SCQT's config, or quantify's when superconducting_qubit_tools does not import
QbloxHardwareCompilationConfig = import_first(
    "superconducting_qubit_tools.backends.hardware_description:QbloxHardwareCompilationConfig",
    "quantify.backends.qblox_scheduler:QbloxSchedulerHardwareCompilationConfig",
)
drive_modules = ["5", "6", "7", "8","13", "14", "15", "16"]
probe_modules = ["18", "20"]
flux_modules = ["2", "3", "10", "11"]
rows = [1,2,3,4,5,6,7,8]
columns = ["A","B","C","D","E","F","G","H","I","J"]

HW_CONFIG_DICT = {
    'config_type': f"{QbloxHardwareCompilationConfig.__module__}.{QbloxHardwareCompilationConfig.__qualname__}",
    **QbloxHardwareCompilationConfig(
        hardware_description = {
            "cluster": QbloxHardwareDescription(
                instrument_type="Cluster",
                ref="internal", # The reference source for the instrument.
                ip = "192.168.0.20",
                sequence_to_file=False, # Write sequencer programs to files for (all modules in this) instrument.
                modules={
                    **{f"{slot}": QCMRFDescription(complex_output_0=ComplexChannelDescription(distortion_correction_latency_compensation=DistortionCorrectionLatencyEnum.NO_DELAY_COMP),
                                           complex_output_1=ComplexChannelDescription(distortion_correction_latency_compensation=DistortionCorrectionLatencyEnum.NO_DELAY_COMP))
                       for slot in drive_modules # QCMRF Modules
                    },
                    **{f"{slot}": QRMRFDescription(complex_output_0 = ComplexChannelDescription(distortion_correction_latency_compensation = DistortionCorrectionLatencyEnum.NO_DELAY_COMP), 
                                           complex_input_0 = ComplexChannelDescription(distortion_correction_latency_compensation = DistortionCorrectionLatencyEnum.NO_DELAY_COMP))
                       for slot in probe_modules # QRMRF Modules
                    },
                    **{f"{slot}": QCMDescription(real_output_0 = RealChannelDescription(distortion_correction_latency_compensation = DistortionCorrectionLatencyEnum.NO_DELAY_COMP),
                                                real_output_1 = RealChannelDescription(distortion_correction_latency_compensation = DistortionCorrectionLatencyEnum.NO_DELAY_COMP),
                                                real_output_2 = RealChannelDescription(distortion_correction_latency_compensation = DistortionCorrectionLatencyEnum.NO_DELAY_COMP),
                                                real_output_3 = RealChannelDescription(distortion_correction_latency_compensation = DistortionCorrectionLatencyEnum.NO_DELAY_COMP),)
                       for slot in flux_modules # QCM Modules
                    },
                }
            )
        },
        hardware_options = QbloxHardwareOptions(
            latency_corrections={},
            modulation_frequencies= {
                # e.g "q0:res-q0.ro": {"lo_freq": 7.26e9}, ...
                **{
                    f"q{c}{r}:{tipo1}-q{c}{r}.{tipo2}":
                        ModulationFrequencies(lo_freq=7.4e9) if tipo1 == "res" and tipo2 == "ro" else
                        ModulationFrequencies(lo_freq=5e9 )
                    for (tipo1, tipo2) in [("res", "ro"), ("mw", "01"), ("mw", "12")]
                    for c in columns for r in rows
                },
                **{
                    f"f{i+1}:in-f{i+1}.ro":ModulationFrequencies(lo_freq=7.4e9)
                    for i in range(10)
                },
            }, 
            output_att={
                # e.g "q0:res-q0.ro": 36, ...
                **{
                    f"q{c}{r}:{tipo1}-q{c}{r}.{tipo2}": 36 if tipo1 == "res" and tipo2 == "ro" else 10
                    for (tipo1, tipo2) in [("res", "ro"), ("mw", "01"), ("mw", "12")]
                    for c in columns for r in rows
                },
            },
            input_gain={
                # e.g "q0:res-q0.ro": {'gain_I':0, 'gain_Q':0), ...
                f"q{c}{r}:{tipo1}-q{c}{r}.{tipo2}": QbloxRealInputGain(gain_I=0, gain_Q=0)
                for (tipo1, tipo2) in [("res", "ro")]
                for c in columns for r in rows
            },
            mixer_corrections={
                f"q{c}{r}:{t1}-q{c}{r}.{t2}": QbloxMixerCorrections(
                    dc_offset_i = 0.0,
                    dc_offset_q = 0.0,
                    amp_ratio = 1.0,
                    phase_error = 0.0,
                    auto_lo_cal= LoCalEnum.OFF , #"on_lo_interm_freq_change",
                    auto_sideband_cal= SidebandCalEnum.OFF , #"on_interm_freq_change"
                ) 
                for (t1, t2) in [("res", "ro"), ("mw", "01"), ("mw", "12")]
                for c in columns for r in rows
            },
            # Parameters not defined nedd to be set as {} to avoid errors
            input_att = {},
            sequencer_options = {}, 
            digitization_thresholds = {},
            crosstalk = {}, 
            distortion_corrections = {},
        ),
        connectivity=Connectivity.model_validate(
            {"graph": [
                # first feedline
                # ("cluster.module18.complex_output_0", "f1:in"),
                # ("cluster.module18.complex_output_0", "qB1:res"),
                # ("cluster.module18.complex_output_0", "qC1:res"),
                # ("cluster.module18.complex_output_0", "qD1:res"),
                # ("cluster.module18.complex_output_0", "qA2:res"),
                # ("cluster.module18.complex_output_0", "qB2:res"),
                # ("cluster.module18.complex_output_0", "qC2:res"),
                # ("cluster.module18.complex_output_0", "qD2:res"),
                # ("cluster.module5.complex_output_1", "qB1:mw"),
                # ("cluster.module7.complex_output_0", "qC1:mw"),
                # ("cluster.module7.complex_output_1", "qD1:mw"),
                # ("cluster.module5.complex_output_0", "qA2:mw"),
                # ("cluster.module6.complex_output_0", "qB2:mw"),
                # ("cluster.module6.complex_output_1", "qC2:mw"),
                # ("cluster.module8.complex_output_0", "qD2:mw"),
                # ("cluster.module2.real_output_2", "qB1:fl"),
                # ("cluster.module2.real_output_3", "qC1:fl"),
                # ("cluster.module3.real_output_2", "qD1:fl"),
                # ("cluster.module2.real_output_0", "qA2:fl"),
                # ("cluster.module2.real_output_1", "qB2:fl"),
                # ("cluster.module3.real_output_0", "qC2:fl"),
                # ("cluster.module3.real_output_1", "qD2:fl"),
                # second feedline
                ("cluster.module20.complex_output_0", "f2:in"),
                ("cluster.module20.complex_output_0", "qA3:res"),
                ("cluster.module20.complex_output_0", "qB3:res"),
                ("cluster.module20.complex_output_0", "qC3:res"),
                ("cluster.module20.complex_output_0", "qD3:res"),
                ("cluster.module20.complex_output_0", "qA4:res"),
                ("cluster.module20.complex_output_0", "qB4:res"),
                ("cluster.module20.complex_output_0", "qC4:res"),
                ("cluster.module20.complex_output_0", "qD4:res"),
                ("cluster.module13.complex_output_0", "qA3:mw"),
                ("cluster.module14.complex_output_0", "qB3:mw"),
                ("cluster.module15.complex_output_0", "qC3:mw"),
                ("cluster.module16.complex_output_0", "qD3:mw"),
                ("cluster.module13.complex_output_1", "qA4:mw"),
                ("cluster.module14.complex_output_1", "qB4:mw"),
                ("cluster.module15.complex_output_1", "qC4:mw"),
                ("cluster.module16.complex_output_1", "qD4:mw"),
                ("cluster.module10.real_output_0", "qA3:fl"),
                ("cluster.module10.real_output_2", "qB3:fl"),
                ("cluster.module11.real_output_0", "qC3:fl"),
                ("cluster.module11.real_output_2", "qD3:fl"),
                ("cluster.module10.real_output_1", "qA4:fl"),
                ("cluster.module10.real_output_3", "qB4:fl"),
                ("cluster.module11.real_output_1", "qC4:fl"),
                ("cluster.module11.real_output_3", "qD4:fl"),
                # third feedline
                # ("cluster.module20.complex_output_0", "f3:in"),
                # ("cluster.module20.complex_output_0", "qA5:res"),
                # ("cluster.module20.complex_output_0", "qA6:res"),
                # ("cluster.module20.complex_output_0", "qB5:res"),
                # ("cluster.module20.complex_output_0", "qB6:res"),
                # ("cluster.module20.complex_output_0", "qC5:res"),
                # ("cluster.module20.complex_output_0", "qC6:res"),
                # ("cluster.module20.complex_output_0", "qD5:res"),
                # ("cluster.module20.complex_output_0", "qD6:res"),
                # ("cluster.module13.complex_output_1", "qA6:mw"),
                # ("cluster.module15.complex_output_0", "qC5:mw"),
                # ("cluster.module15.complex_output_1", "qC6:mw"),
                # ("cluster.module13.complex_output_0", "qA5:mw"),
                # ("cluster.module14.complex_output_0", "qB5:mw"),
                # ("cluster.module14.complex_output_1", "qB6:mw"),
                # ("cluster.module16.complex_output_0", "qD5:mw"),
                # ("cluster.module16.complex_output_1", "qD6:mw"),
                # ("cluster.module10.real_output_0", "qA5:fl"),
                # ("cluster.module10.real_output_1", "qA6:fl"),
                # ("cluster.module10.real_output_2", "qB5:fl"),
                # ("cluster.module10.real_output_3", "qB6:fl"),
                # ("cluster.module11.real_output_0", "qC5:fl"),
                # ("cluster.module11.real_output_1", "qC6:fl"),
                # ("cluster.module11.real_output_2", "qD5:fl"),
                # ("cluster.module11.real_output_3", "qD6:fl"),
                # fourth feedline
                ("cluster.module18.complex_output_0", "f4:in"),
                ("cluster.module18.complex_output_0", "qA7:res"),
                ("cluster.module18.complex_output_0", "qA8:res"),
                ("cluster.module18.complex_output_0", "qB7:res"),
                ("cluster.module18.complex_output_0", "qB8:res"),
                ("cluster.module18.complex_output_0", "qC7:res"),
                ("cluster.module18.complex_output_0", "qC8:res"),
                ("cluster.module18.complex_output_0", "qD7:res"),
                ("cluster.module18.complex_output_0", "qD8:res"),
                ("cluster.module5.complex_output_0", "qA7:mw"),
                ("cluster.module5.complex_output_1", "qA8:mw"),
                ("cluster.module6.complex_output_0", "qB7:mw"),
                ("cluster.module6.complex_output_1", "qB8:mw"),
                ("cluster.module7.complex_output_0", "qC7:mw"),
                ("cluster.module7.complex_output_1", "qC8:mw"),
                ("cluster.module8.complex_output_0", "qD7:mw"),
                ("cluster.module8.complex_output_1", "qD8:mw"),
                ("cluster.module2.real_output_0", "qA7:fl"),
                ("cluster.module2.real_output_1", "qA8:fl"),
                ("cluster.module2.real_output_2", "qB7:fl"),
                ("cluster.module2.real_output_3", "qB8:fl"),
                ("cluster.module3.real_output_0", "qC7:fl"),
                ("cluster.module3.real_output_1", "qC8:fl"),
                ("cluster.module3.real_output_2", "qD7:fl"),
                ("cluster.module3.real_output_3", "qD8:fl"),
                # sixth feedline
                # ("cluster.module18.complex_output_0", "f6:in"),
                # ("cluster.module18.complex_output_0", "qE5:res"),
                # ("cluster.module18.complex_output_0", "qE6:res"),
                # ("cluster.module18.complex_output_0", "qE7:res"),
                # ("cluster.module18.complex_output_0", "qE8:res"),
                # ("cluster.module18.complex_output_0", "qF5:res"),
                # ("cluster.module18.complex_output_0", "qF6:res"),
                # ("cluster.module18.complex_output_0", "qF7:res"),
                # ("cluster.module18.complex_output_0", "qF8:res"),
                # ("cluster.module6.complex_output_1", "qE5:mw"),
                # ("cluster.module6.complex_output_0", "qE6:mw"),
                # ("cluster.module5.complex_output_0", "qE7:mw"),
                # ("cluster.module5.complex_output_1", "qE8:mw"),
                # ("cluster.module7.complex_output_0", "qF5:mw"),
                # ("cluster.module7.complex_output_1", "qF6:mw"),
                # ("cluster.module8.complex_output_0", "qF7:mw"),
                # ("cluster.module8.complex_output_1", "qF8:mw"),
                # ("cluster.module3.real_output_0", "qE5:fl"),
                # ("cluster.module3.real_output_1", "qE6:fl"),
                # ("cluster.module3.real_output_2", "qE7:fl"),
                # ("cluster.module3.real_output_3", "qE8:fl"),
                # ("cluster.module2.real_output_0", "qF5:fl"),
                # ("cluster.module2.real_output_2", "qF6:fl"),
                # ("cluster.module2.real_output_1", "qF7:fl"),
                # ("cluster.module2.real_output_0", "qF8:fl"),
                # fifth feedline
                # ("cluster.module18.complex_output_0", "f5:in"),
                # ("cluster.module20.complex_output_0", "qE1:res"),
                # ("cluster.module20.complex_output_0", "qE2:res"),
                # ("cluster.module20.complex_output_0", "qE3:res"),
                # ("cluster.module20.complex_output_0", "qE4:res"),
                # ("cluster.module20.complex_output_0", "qF1:res"),
                # ("cluster.module20.complex_output_0", "qF2:res"),
                # ("cluster.module20.complex_output_0", "qF3:res"),
                # ("cluster.module18.complex_output_0", "qF4:res"),
                # ("cluster.module14.complex_output_0", "qE1:mw"),
                # ("cluster.module14.complex_output_1", "qE2:mw"),
                # ("cluster.module13.complex_output_0", "qE3:mw"),
                # ("cluster.module13.complex_output_1", "qE4:mw"),
                # ("cluster.module16.complex_output_0", "qF1:mw"),
                # ("cluster.module16.complex_output_1", "qF2:mw"),
                # ("cluster.module15.complex_output_0", "qF3:mw"),
                # ("cluster.module7.complex_output_0", "qF4:mw"),
                # ("cluster.module10.real_output_0", "qE1:fl"),
                # ("cluster.module10.real_output_1", "qE2:fl"),
                # ("cluster.module10.real_output_2", "qE3:fl"),
                # ("cluster.module10.real_output_3", "qE4:fl"),
                # ("cluster.module11.real_output_0", "qF1:fl"),
                # ("cluster.module11.real_output_1", "qF2:fl"),
                # ("cluster.module11.real_output_2", "qF3:fl"),
                # ("cluster.module2.real_output_0", "qF4:fl"),
                # seventh feedline
                # ("cluster.module18.complex_output_0", "f7:in"),
                # ("cluster.module18.complex_output_0", "qG1:res"),
                # ("cluster.module18.complex_output_0", "qG2:res"),
                # ("cluster.module18.complex_output_0", "qH1:res"),
                # ("cluster.module18.complex_output_0", "qH2:res"),
                # ("cluster.module18.complex_output_0", "qI1:res"),
                # ("cluster.module18.complex_output_0", "qI2:res"),
                # ("cluster.module18.complex_output_0", "qJ1:res"),
                # ("cluster.module18.complex_output_0", "qJ2:res"),
                # ("cluster.module5.complex_output_1", "qG1:mw"),
                # ("cluster.module5.complex_output_0", "qG2:mw"),
                # ("cluster.module6.complex_output_1", "qH1:mw"),
                # ("cluster.module6.complex_output_0", "qH2:mw"),
                # ("cluster.module7.complex_output_1", "qI1:mw"),
                # ("cluster.module7.complex_output_0", "qI2:mw"),
                # ("cluster.module8.complex_output_1", "qJ1:mw"),
                # ("cluster.module8.complex_output_0", "qJ2:mw"),
                # ("cluster.module2.real_output_3", "qG1:fl"),
                # ("cluster.module2.real_output_2", "qG2:fl"),
                # ("cluster.module2.real_output_1", "qH1:fl"),
                # ("cluster.module2.real_output_0", "qH2:fl"),
                # ("cluster.module3.real_output_3", "qI1:fl"),
                # ("cluster.module3.real_output_2", "qI2:fl"),
                # ("cluster.module3.real_output_1", "qJ1:fl"),
                # ("cluster.module3.real_output_0", "qJ2:fl"),
                # eigth feedline
                # ("cluster.module20.complex_output_0", "f8:in"),
                # ("cluster.module20.complex_output_0", "qG4:res"),
                # ("cluster.module20.complex_output_0", "qH4:res"),
                # ("cluster.module20.complex_output_0", "qI4:res"),
                # ("cluster.module20.complex_output_0", "qI3:res"),
                # ("cluster.module8.complex_output_0", "qG4:mw"),
                # ("cluster.module13.complex_output_1", "qH4:mw"),
                # ("cluster.module14.complex_output_0", "qI4:mw"),
                # ("cluster.module14.complex_output_1", "qI3:mw"),
                # ("cluster.module3.real_output_0", "qG4:fl"),
                # ("cluster.module10.real_output_1", "qH4:fl"),
                # ("cluster.module10.real_output_2", "qI4:fl"),
                # ("cluster.module10.real_output_3", "qI3:fl"),
                # ninth feedline 
                # ("cluster.module20.complex_output_0", "f9:in"),
                # ("cluster.module20.complex_output_0", "qG5:res"),
                # ("cluster.module18.complex_output_0", "qH5:res"),
                # ("cluster.module18.complex_output_0", "qI5:res"),
                # ("cluster.module18.complex_output_0", "qH6:res"),
                # ("cluster.module18.complex_output_0", "qI6:res"),
                # ("cluster.module8.complex_output_0", "qG5:mw"),
                # ("cluster.module7.complex_output_0", "qH5:mw"),
                # ("cluster.module8.complex_output_0", "qI5:mw"),
                # ("cluster.module7.complex_output_1", "qH6:mw"),
                # ("cluster.module8.complex_output_1", "qI6:mw"),
                # ("cluster.module3.real_output_0", "qG5:fl"),
                # ("cluster.module3.real_output_2", "qH5:fl"),
                # ("cluster.module3.real_output_0", "qI5:fl"),
                # ("cluster.module3.real_output_3", "qH6:fl"),
                # ("cluster.module3.real_output_1", "qI6:fl"),
                # tenth feedline
                # ("cluster.module20.complex_output_0", "f10:in"),
                # ("cluster.module20.complex_output_0", "qG7:res"),
                # ("cluster.module20.complex_output_0", "qH7:res"),
                # ("cluster.module20.complex_output_0", "qI7:res"),
                # ("cluster.module20.complex_output_0", "qG8:res"),
                # ("cluster.module20.complex_output_0", "qH8:res"),
                # ("cluster.module20.complex_output_0", "qI8:res"),
                # ("cluster.module14.complex_output_0", "qG7:mw"),
                # ("cluster.module15.complex_output_0", "qH7:mw"),
                # ("cluster.module16.complex_output_0", "qI7:mw"),
                # ("cluster.module14.complex_output_1", "qG8:mw"),
                # ("cluster.module15.complex_output_1", "qH8:mw"),
                # ("cluster.module16.complex_output_1", "qI8:mw"),
                # ("cluster.module10.real_output_0", "qG7:fl"),
                # ("cluster.module11.real_output_2", "qH7:fl"),
                # ("cluster.module11.real_output_0", "qI7:fl"),
                # ("cluster.module10.real_output_1", "qG8:fl"),
                # ("cluster.module11.real_output_3", "qH8:fl"),
                # ("cluster.module11.real_output_1", "qI8:fl"),
            ]}
        ).model_dump(),
    ).model_dump(),
}