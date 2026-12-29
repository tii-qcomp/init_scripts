"""
Nokhada telemetry for the init scripts.

Configured with the ``NOKHADA_*`` environment variables (see the README); lab-wide values
are in ``LAB_DEFAULTS``, only the token is per user. If nothing is configured or the
optional packages are missing, everything here is a no-op that logs one warning.

Importing this module patches ``QuantumDevice.update_qoi`` so each quantity of interest,
and the experiment's record, is published under the measurement's TUID.
"""

import logging
import os

logger = logging.getLogger(__name__)

from superconducting_qubit_tools.device_under_test.quantum_device import QuantumDevice


# Lab-wide settings, applied with ``os.environ.setdefault`` so a variable already set in the
# user's environment (or passed to ``setup_telemetry``) wins.  Only the token is per user:
# it comes from the user's ``NOKHADA_TOKEN`` variable or, on a JupyterHub / Juice spawn that
# does not forward variables, from ``~/.config/nokhada/token`` in the user's home.
# ``NOKHADA_QPU`` is left out on purpose: it defaults to the platform (device) name.
LAB_DEFAULTS = {
    "NOKHADA_URL": "https://192.168.1.93:8765",   # <- the lab dashboard
    "NOKHADA_VERIFY": "0",                       # self-signed certificate
    "NOKHADA_PUBLISH": "1",                      # scqt_tools.save() also publishes
    # experiment records (nokhada_records): the NAS share as mounted on the machine running the
    # kernel; the Windows UNC path is its own default, Juice OS mounts the share under ~/shared
    "NOKHADA_RECORDS_ROOT": (r"\\192.168.128.40\characterization\0_quantum_data\05_records" if os.name == "nt"
                             else os.path.expanduser("~/nas_shared/0_quantum_data/05_records")),
    "NOKHADA_RECORDS_TZ": "Asia/Dubai",          # zone of the naive TUID timestamps
}


def apply_lab_defaults(**overrides) -> None:
    """Set the ``NOKHADA_*`` variables that are still unset: ``overrides`` first, then ``LAB_DEFAULTS``.

    The per-user token is exported too: when ``NOKHADA_TOKEN`` is unset but the user's token
    file exists, its value is put in the environment so every consumer (``nokhada_client``,
    ``nokhada_records``, the CLI) sees the same token.
    """
    for name, value in {**LAB_DEFAULTS, **{k: v for k, v in overrides.items() if v is not None}}.items():
        os.environ.setdefault(name, str(value))
    if not os.environ.get("NOKHADA_TOKEN"):
        value = find_token()
        if value:
            os.environ["NOKHADA_TOKEN"] = value


def find_token():
    """The user's token: ``NOKHADA_TOKEN``, a token file, else the ``nokhada-records configure`` file.

    ``nokhada_client`` / ``scqt_tools`` only read the variable and the token files;
    ``nokhada_records`` also reads ``~/.nokhada_records/config.toml``. Looking there too keeps
    the connector and the records on the same footing: a token that lets a record be
    registered also streams the telemetry.
    """
    try:
        from scqt_tools.telemetry import token
    except ImportError:
        token = None
    value = token() if token is not None else None
    if value:
        return value
    try:
        from nokhada_records import load_config
    except ImportError:
        return None
    try:
        return load_config().token or None
    except Exception:
        return None


# Parameters the hooks must not stream: bookkeeping scqt writes on every element during a
# run (the hardware config class path, the device name). Streaming them adds a row per
# element to whatever experiment is current without carrying any calibration information.
SKIP_PARAMETERS = frozenset({"name", "hardware_options.config", "qoi.quantum_device"})


def _topology_elements(connector):
    """Element ids of the dashboard's reference topology, or ``None`` when it has none / is unreachable."""
    try:
        topo = connector.client.topology()
    except Exception:
        logger.warning("Nokhada: could not read the topology of %s", connector.client.qpu_id, exc_info=True)
        return None
    if not topo or not topo.get("defined"):
        return None
    return {str(item["id"]) for group in ("qubits", "edges", "feedlines") for item in (topo.get(group) or [])}


def _prepare_connector(connector, skip=SKIP_PARAMETERS) -> None:
    """Leave bookkeeping parameters and elements unknown to the dashboard out of the telemetry.

    The dashboard rejects a whole batch when one point names an element outside its reference
    topology (the init script creates both directions of every edge; the dashboard may list one),
    so those elements are filtered from the connector's components. Hooks are reinstalled so
    both filters apply to streamed ``set()`` calls as well as to snapshots.
    """
    hooked = bool(getattr(connector, "_originals", None))
    if hooked:
        connector.uninstall()
    getattr(connector, "skip", set()).update(skip)
    known = _topology_elements(connector)
    if known is not None:
        components = connector.components
        unknown = sorted(name for name, _ in components() if name not in known)
        if unknown:
            logger.warning("Nokhada: %s not in the dashboard topology of %s, their values are not sent",
                           ", ".join(unknown), connector.client.qpu_id)
            connector.components = lambda: [(n, c) for n, c in components() if n in known]
    if hooked:
        connector.install()


def _initial_sync(connector, timeout: float = 10.0) -> None:
    """Send the device state as initialised, with no experiment id, and make it the baseline.

    Without this the first flush (at the first ``update_qoi``) would carry every difference
    between the freshly loaded device and the dashboard under that experiment's TUID.
    """
    try:
        state = connector.snapshot()
        points = connector.diff(None, state)
        connector.client.set_experiment(None)
        connector.client.send_many(points)
        summary = connector.client.flush(timeout=timeout)
        connector._baseline = state
        logger.info("Nokhada: initial state of %s sent (%d values%s)", connector.client.qpu_id, len(points),
                    f", errors: {summary.errors}" if getattr(summary, "errors", None) else "")
    except Exception:
        logger.warning("Nokhada: initial state sync failed", exc_info=True)


def setup_telemetry(quantum_device, meas_ctrl=None, *, url=None, qpu=None, verify=None):
    """Attach the Nokhada connector to the device (``None`` when not configured or not installed).

    Every parameter ``set()`` is streamed to the dashboard with the current TUID as
    experiment id. Re-running ``initialize()`` calls this again, which replaces the
    previous connector of the same device name. ``url`` / ``qpu`` / ``verify`` are
    per-platform settings that fill in for unset variables (``LAB_DEFAULTS`` after them).
    """
    apply_lab_defaults(NOKHADA_URL=url, NOKHADA_QPU=qpu,
                       NOKHADA_VERIFY=None if verify is None else ("1" if verify else "0"))
    try:
        from scqt_tools.telemetry import connect
    except ImportError as exc:
        logger.warning("Nokhada telemetry off: %s", exc)
        return None
    if not os.environ.get("NOKHADA_TOKEN"):
        logger.warning("Nokhada telemetry off: no token in NOKHADA_TOKEN, %s, ~/.config/nokhada/token, "
                       "~/.nokhada_token or ~/.nokhada_records/config.toml (see the README)",
                       os.environ.get("NOKHADA_TOKEN_FILE") or "$NOKHADA_TOKEN_FILE")
        return None
    try:
        connector = connect(quantum_device, measurement_control=meas_ctrl)
    except Exception:
        logger.warning("Nokhada telemetry off: could not connect to %s", os.environ.get("NOKHADA_URL"), exc_info=True)
        return None
    if connector is None:
        logger.warning("Nokhada telemetry off: NOKHADA_URL / NOKHADA_TOKEN not set")
    else:
        _prepare_connector(connector)
        _initial_sync(connector)
        logger.info("Nokhada telemetry on: %s -> %s (qpu %s)", quantum_device.name,
                       connector.client.base_url, connector.client.qpu_id)
    return connector


def telemetry_connector(quantum_device):
    """The connector ``setup_telemetry`` attached to the device, or ``None``."""
    try:
        from scqt_tools.telemetry import connector_for
    except ImportError:
        return None
    return connector_for(quantum_device)



def device_telemetry(quantum_device):
    """``scqt_tools.telemetry.DeviceTelemetry`` of the device (the notebook ``telemetry`` handle); ``None`` without scqt_tools."""
    try:
        from scqt_tools.telemetry import DeviceTelemetry
    except ImportError:
        return None
    return DeviceTelemetry(quantum_device)


def _qoi_updates(quantum_device, analysis_obj, qoi_map) -> list:
    """The ``qoi.<name>`` values ``update_qoi`` wrote for ``analysis_obj``: those whose TUID metadata matches."""
    tuid = str(getattr(analysis_obj, "tuid", "") or "")
    rows = []
    for group in ("elements", "edges"):
        getter = getattr(quantum_device, "get_element" if group == "elements" else "get_edge", None)
        names = getattr(quantum_device, group, None)
        if getter is None or names is None:
            continue
        for name in names():
            qoi = getattr(getter(name), "qoi", None)
            for key in qoi_map:
                parameter = getattr(qoi, key, None)
                if parameter is None:
                    continue
                if tuid and str((getattr(parameter, "metadata", None) or {}).get("TUID", "")) != tuid:
                    continue
                rows.append({"element_id": name, "parameter_name": f"qoi.{key}", "value": parameter(),
                             "native_name": qoi_map[key]})
    return rows


def _publish_qoi(quantum_device, analysis_obj, qoi_map=None, **options) -> None:
    """Record and publish after ``update_qoi``; silent when nothing is connected or configured.

    The experiment record goes first (``nokhada_records``, under the analysis TUID, with the
    quantities ``update_qoi`` wrote as its updates); then the telemetry is flushed, which is
    what pushes the values, tagged with the same TUID. ``options`` go to
    ``nokhada_records.publish``: a record that already exists under the TUID is kept unless
    ``on_exist="update"`` (re-analysing a dataset with another analysis class).
    """
    try:
        from scqt_tools.telemetry import configured, connector_for, publish, record, records_configured
    except ImportError:
        return
    tuid = getattr(analysis_obj, "tuid", None)
    if tuid and records_configured():
        try:
            record(analysis_obj, quantum_device, updates=_qoi_updates(quantum_device, analysis_obj, qoi_map or {}),
                   push=False, **options)
        except Exception:
            logger.warning("Nokhada: publishing the record of %s failed", tuid, exc_info=True)
    try:
        if connector_for(quantum_device) is None and not configured():
            return
        publish(quantum_device, experiment_id=tuid)
    except Exception:
        logger.warning("Nokhada: publishing after update_qoi failed", exc_info=True)


def patch_update_qoi(device_class=QuantumDevice) -> None:
    """Make ``device_class.update_qoi`` publish the quantities it wrote (idempotent)."""
    original = getattr(device_class, "update_qoi", None)
    if original is None or getattr(original, "_nokhada_patched", False):
        return

    def patched_update_qoi(self, analysis_obj, qoi_map, condition=None, elements_names=None, edges_names=None,
                           *, on_exist="skip"):
        """SCQT ``update_qoi`` + Nokhada publication; ``on_exist="update"`` rewrites an existing record."""
        result = original(self, analysis_obj, qoi_map, condition, elements_names, edges_names)
        _publish_qoi(self, analysis_obj, qoi_map, on_exist=on_exist)
        return result

    patched_update_qoi.__doc__ = original.__doc__
    patched_update_qoi._nokhada_patched = True
    device_class.update_qoi = patched_update_qoi


patch_update_qoi()
