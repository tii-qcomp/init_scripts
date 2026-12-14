"""
Nokhada telemetry for the init scripts (``scqt_tools.telemetry`` on the optional
``nokhada-client`` SDK).

Configured through ``NOKHADA_URL`` / ``NOKHADA_TOKEN`` / ``NOKHADA_QPU`` (see the README);
when they are unset, or ``nokhada_client`` is not installed, everything here is a no-op
that logs one warning.

Importing this module patches ``QuantumDevice.update_qoi`` so every quantity of
interest a calibration node writes is published under the measurement's TUID.
``_common`` re-exports the helpers; the self-contained scripts import them from here.
"""

import logging
import os

logger = logging.getLogger(__name__)

try:
    from superconducting_qubit_tools.device_under_test.quantum_device import QuantumDevice
except ImportError:  # the quantify fallback has no update_qoi: nothing to patch
    QuantumDevice = None


# Lab-wide settings, applied with ``os.environ.setdefault`` so a variable already set in the
# user's environment (or passed to ``setup_telemetry``) wins.  Only the token is per user:
# it comes from the user's ``NOKHADA_TOKEN`` variable or, on a JupyterHub / Juice spawn that
# does not forward variables, from ``~/.config/nokhada/token`` in the user's home.
# ``NOKHADA_QPU`` is left out on purpose: it defaults to the platform (device) name.
LAB_DEFAULTS = {
    "NOKHADA_URL": "https://nokhada.lab:8765",   # <- the lab dashboard
    "NOKHADA_VERIFY_TLS": "0",                   # self-signed certificate
    "NOKHADA_PUBLISH": "1",                      # scqt_tools.save() also publishes
}


def apply_lab_defaults(**overrides) -> None:
    """Set the ``NOKHADA_*`` variables that are still unset: ``overrides`` first, then ``LAB_DEFAULTS``."""
    for name, value in {**LAB_DEFAULTS, **{k: v for k, v in overrides.items() if v is not None}}.items():
        os.environ.setdefault(name, str(value))


def setup_telemetry(quantum_device, meas_ctrl=None, *, url=None, qpu=None, verify_tls=None):
    """Attach the Nokhada connector to the device (``None`` when not configured or not installed).

    Every parameter ``set()`` is streamed to the dashboard with the current TUID as
    experiment id. Re-running ``initialize()`` calls this again, which replaces the
    previous connector of the same device name. ``url`` / ``qpu`` / ``verify_tls`` are
    per-platform settings that fill in for unset variables (``LAB_DEFAULTS`` after them).
    """
    apply_lab_defaults(NOKHADA_URL=url, NOKHADA_QPU=qpu,
                       NOKHADA_VERIFY_TLS=None if verify_tls is None else ("1" if verify_tls else "0"))
    try:
        from scqt_tools.telemetry import connect
    except ImportError as exc:
        logger.warning("Nokhada telemetry off: %s", exc)
        return None
    try:
        return connect(quantum_device, measurement_control=meas_ctrl)
    except Exception:
        logger.warning("Nokhada telemetry off: could not connect", exc_info=True)
        return None


def telemetry_connector(quantum_device):
    """The connector ``setup_telemetry`` attached to the device, or ``None``."""
    try:
        from scqt_tools.telemetry import connector_for
    except ImportError:
        return None
    return connector_for(quantum_device)


def _publish_qoi(quantum_device, analysis_obj) -> None:
    """Publish after ``update_qoi``; silent when telemetry is neither connected nor configured."""
    try:
        from scqt_tools.telemetry import configured, connector_for, publish
    except ImportError:
        return
    try:
        if connector_for(quantum_device) is None and not configured():
            return
        publish(quantum_device, experiment_id=getattr(analysis_obj, "tuid", None))
    except Exception:
        logger.warning("Nokhada: publishing after update_qoi failed", exc_info=True)


def patch_update_qoi(device_class=QuantumDevice) -> None:
    """Make ``device_class.update_qoi`` publish the quantities it wrote (idempotent)."""
    original = getattr(device_class, "update_qoi", None)
    if original is None or getattr(original, "_nokhada_patched", False):
        return

    def patched_update_qoi(self, analysis_obj, qoi_map, condition=None, elements_names=None, edges_names=None):
        result = original(self, analysis_obj, qoi_map, condition, elements_names, edges_names)
        _publish_qoi(self, analysis_obj)
        return result

    patched_update_qoi.__doc__ = original.__doc__
    patched_update_qoi._nokhada_patched = True
    device_class.update_qoi = patched_update_qoi


patch_update_qoi()
