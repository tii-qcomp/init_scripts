# init_scripts

Initialization scripts for TII QPU platforms.  Each script connects to the
physical cluster, creates the shared utility instruments, and builds a fully
configured `QuantumDevice` that can be imported by measurement notebooks or
service processes.

---

## Repository layout

```
src/init_scripts/
├── _common.py          # All shared imports and helper functions
├── qpu156.py           # Init script for QPU156
├── qpu164.py           # Init script for QPU164
├── qpu165.py           # Init script for QPU165
└── hw_configs/
    ├── __init__.py     # Re-exports all HW_CONFIG_DICT aliases
    ├── cfg_qpu156.py   # Qblox hardware compilation config for QPU156
    ├── cfg_qpu164.py   # Qblox hardware compilation config for QPU164
    └── cfg_qpu165.py   # Qblox hardware compilation config for QPU165
```

---

## How to use an existing script

### Import the ready-made `QuantumDevice`

```python
from init_scripts.qpu165 import quantum_device
```

Importing the module connects to the cluster and initializes the device
automatically.  The qubit convenience aliases are also available at module level,
as well as generic imports like numpy (`np`) and scqt (`scqt`, `meas`, `cal`)

```python
from init_scripts.qpu165 import quantum_device, q0, q1, q2, q3, q4, f0
```

### Re-initialize the device (without reconnecting instruments)

The cluster, `InstrumentCoordinator`, and `MeasurementControl` instances are
created **once** when the module is first imported.  Calling `initialize()`
again only recreates the `QuantumDevice` and its element tree, reusing the
existing hardware connections:

```python
from init_scripts.qpu165 import initialize

quantum_device = initialize()                        # default settings
quantum_device = initialize(load_cfg_file=False)     # skip JSON config file
quantum_device = initialize(load_defaults=False)     # skip default frequencies
```

### Start the Grace calibration service

```python
from init_scripts.qpu165 import quantum_device, start_grace
start_grace(quantum_device)
```

### Set up telemetry (once per user)

Lab-wide settings are already built in; you only need the packages and your own token.

1. **Get a token.** On the Nokhada dashboard, open *Settings > API and MCP access > API*
   and create a token with level `telemetry` and writes ticked.
2. **Install the packages.** The `nokhada` extra of `scqt_tools` pulls both the SDK
   (`nokhada-client`) and the experiment records (`nokhada-records`):
   ```toml
   dependencies = ["scqt_tools[nokhada]", "init_scripts"]
   ```
   or locally: `pip install -e "..\scqt_tools[nokhada]"`.
3. **Store the token.**
   - Windows: `setx NOKHADA_TOKEN "qpumcp_..."` then open a new terminal / restart the kernel.
   - Juice OS JupyterHub (or any Linux machine):
     ```bash
     mkdir -p ~/.config/nokhada && chmod 700 ~/.config/nokhada
     echo "qpumcp_..." > ~/.config/nokhada/token && chmod 600 ~/.config/nokhada/token
     ```
4. **Check it works:**
   ```python
   from init_scripts.qpu189 import quantum_device, telemetry
   telemetry.client.ping()   # {"status": "ok", ...}
   ```
   If `telemetry` is `None`, the log shows a warning saying why (no token or a missing package).

From then on, every init script streams parameter changes and publishes calibration results
automatically. See [Nokhada telemetry](#nokhada-telemetry) for details and overrides.

---

## Environment variables

| Variable        | Default                             | Purpose                                              |
|-----------------|-------------------------------------|------------------------------------------------------|
| `CAL_DATA_DIR`  | `~/shared/Calibration/<platform>`   | Quantify data directory root                         |
| `HDW_CNFG_DIR`  | `~/shared/device_configs`           | Directory searched for `<platform>_config.json`      |
| `NOKHADA_URL`   | `LAB_DEFAULTS` in `_telemetry.py`   | Nokhada dashboard URL (`http://` dev, `https://` lab)|
| `NOKHADA_TOKEN` | unset (telemetry off)               | Per-user write-capable `telemetry` API token         |
| `NOKHADA_TOKEN_FILE` | `~/.config/nokhada/token`, `~/.nokhada_token` | File read when `NOKHADA_TOKEN` is unset  |
| `NOKHADA_QPU`   | the platform name                   | QPU id on the dashboard                              |
| `NOKHADA_VERIFY` | `LAB_DEFAULTS`                     | `0` accepts a self-signed certificate                |
| `NOKHADA_PUBLISH` | `LAB_DEFAULTS`                    | `1`: `scqt_tools.save()` also publishes              |
| `NOKHADA_RECORDS_ROOT` | `LAB_DEFAULTS` (the NAS share) | Where `nokhada_records` writes experiment records    |
| `NOKHADA_RECORDS_TZ` | `LAB_DEFAULTS` (`Asia/Dubai`)   | Zone of the naive TUID timestamps                    |
| `NOKHADA_RECORDS` | unset (on)                        | `0` switches record publishing off                   |

When `LOAD_CFG_FILE = True` and `<platform>_config.json` exists in
`HDW_CNFG_DIR`, the hardware config is loaded from that file.  Otherwise the
hard-coded `HW_CONFIG_DICT` in `hw_configs/cfg_<platform>.py` is used.

### Nokhada telemetry

The `NOKHADA_*` names are the ones every Nokhada package shares (`nokhada_client.env`:
`NOKHADA_URL`, `NOKHADA_TOKEN`, `NOKHADA_TOKEN_FILE`, `NOKHADA_QPU`, `NOKHADA_VERIFY`), so the same
environment serves the SDK, `nokhada_records` and `scqt_tools`. The lab-wide settings (URL, TLS, publish-on-save, the records root and time zone) live in
`LAB_DEFAULTS` in `src/init_scripts/_telemetry.py` and are applied with `os.environ.setdefault`,
so a variable already set in the environment wins (they also take precedence over a
`nokhada-records configure` file, which `nokhada_records` ranks below the environment). Only
the token is per user; when it comes from the user's token file it is exported as
`NOKHADA_TOKEN` so the SDK, `nokhada_records` and its CLI all see it. With a token
available, every init script attaches a
`nokhada_client` connector to the `QuantumDevice` (`scqt_tools.telemetry.connect`):
each parameter `set()` is streamed to the dashboard tagged with the current TUID,
and `QuantumDevice.update_qoi()` is patched (`_telemetry.py`, applied from `_common.py`) so that
after each call the experiment's **record** (dataset, fits, figures, snapshot, device YAML)
is published with [`nokhada_records`](https://github.com/tii-qcomp/nokhada_records) under the
measurement's TUID, listing the `qoi.*` values just written as its parameter updates, and
the telemetry is flushed under that same TUID. Records need `nokhada_records` installed
(`pip install -e ..\nokhada_records`) and a reachable records root; without them only the
telemetry is sent. The connector is
exposed as `telemetry` next to `quantum_device` (`None` when the variables are
unset or `nokhada_client` is not installed; the script then runs as before and
logs one warning).

```powershell
pip install -e ..\nokhada_client            # the SDK (not on PyPI yet)
pip install -e ..\nokhada_records           # optional: experiment records (pulls the SDK from GitHub)
setx NOKHADA_TOKEN "qpumcp_..."              # Settings > API and MCP access > API, level telemetry, writes ticked
# per session instead of persisting: $env:NOKHADA_TOKEN = "..."
# anything else (NOKHADA_URL, NOKHADA_QPU, ...) only to override LAB_DEFAULTS / the platform name
```

On the Juice OS JupyterHub, the `lab` extension's `pyproject.toml` installs `init_scripts`
but cannot pass environment variables, and a spawned kernel only inherits what the
spawner forwards. Each user therefore puts their own token in their home directory and
nothing else is needed:

```bash
mkdir -p ~/.config/nokhada && chmod 700 ~/.config/nokhada
echo "qpumcp_..." > ~/.config/nokhada/token && chmod 600 ~/.config/nokhada/token
```

If the hub admin prefers a variable, JupyterHub forwards it with
`c.Spawner.environment = {"NOKHADA_TOKEN": "..."}` per user, or `c.Spawner.env_keep`
when the hub process already has it; `NOKHADA_TOKEN` takes precedence over the file.

```python
from init_scripts.qpu189 import quantum_device, telemetry
telemetry.client.ping()                      # {"status": "ok", ...}
with telemetry:                              # baseline on enter, flush on exit
    cal.calibrate_t1(quantum_device, "q0")   # the values stream as they are set
```

---

## Adding a new platform

Follow these steps to add, for example, **QPU999**.

### Step 1 — Create the hardware config file

Create `src/init_scripts/hw_configs/cfg_qpu999.py`.  Use an existing config
as a template (e.g. `cfg_qpu165.py`) and adjust:

- `drive_modules` — slot numbers of the QCM-RF modules.
- `probe_module` — slot number(s) of the QRM-RF module(s).
- `num_qubits` — number of qubits on the chip.
- `modulation_frequencies` — per-port LO and IF frequencies.
- `hardware_options` — mixer corrections, attenuation, distortion, etc.

You can use a dictionnary, or use a pydantic definition of an object of type
`QbloxHardwareCompilationConfig` and dump it to a dictionnary.

```python
# src/init_scripts/hw_configs/cfg_qpu999.py

from quantify_scheduler.backends.qblox_backend import QbloxHardwareCompilationConfig
# ... (same imports as the other cfg_ files)

drive_modules = ["10", "12"]   # adjust to your rack layout
probe_module  = ["16"]
num_qubits    = 3

HW_CONFIG_DICT = {
    'config_type': "quantify_scheduler.backends.qblox_backend.QbloxHardwareCompilationConfig",
    **QbloxHardwareCompilationConfig(
        hardware_description={ ... },
        hardware_options={ ... },
        connectivity={ ... },
    ).model_dump(mode="json"),
}
```

### Step 2 — Register the config in `hw_configs/__init__.py`

```python
# src/init_scripts/hw_configs/__init__.py
from .cfg_qpu156 import HW_CONFIG_DICT as HW_CFG_QPU156
from .cfg_qpu164 import HW_CONFIG_DICT as HW_CFG_QPU164
from .cfg_qpu165 import HW_CONFIG_DICT as HW_CFG_QPU165
from .cfg_qpu999 import HW_CONFIG_DICT as HW_CFG_QPU999  # add this line
```

### Step 3 — Create the init script

Create `src/init_scripts/qpu999.py` by copying `qpu189.py`. The script only holds the
platform's values and its elements; `@init_script` (in `_common.py`) turns the decorated
function into `initialize()`, which does the shared setup: versions, logging, data
directory, instruments, hardware config, instrument monitor and telemetry.

```python
# src/init_scripts/qpu999.py
import numpy as np  # noqa: F401  (re-exported for notebooks)

from init_scripts._common import (
    helper_configure_ladder, helper_defaults, init_script, optional_import, start_grace, telemetry_connector,  # noqa: F401
)
from init_scripts.hw_configs.cfg_qpu999 import HW_CONFIG_DICT

CLUSTER_IP    = "192.168.0.X"   # IP address of the QPU999 cluster
PLATFORM_NAME = "qpu999"
LOAD_CFG_FILE = True
HW_CONFIG_DICT["hardware_description"]["cluster"]["ip"] = CLUSTER_IP

scqt = optional_import("superconducting_qubit_tools")
cal = optional_import("superconducting_qubit_tools.calibration_functions")
meas = optional_import("superconducting_qubit_tools.measurement_functions")


@init_script(PLATFORM_NAME, HW_CONFIG_DICT, load_cfg_file=LOAD_CFG_FILE)
def initialize(quantum_device, load_defaults=True):
    helper_configure_ladder(quantum_device, num_qubits=3)   # match your chip
    if load_defaults:
        helper_defaults(
            quantum_device,
            clocks=[4.0e9, 4.1e9, 4.2e9],     # drive frequencies per qubit
            readouts=[7.0e9, 7.1e9, 7.2e9],   # readout frequencies per qubit
        )


quantum_device = initialize()
telemetry = telemetry_connector(quantum_device)
qubits = [quantum_device.get_element(f"q{i}") for i in range(3)]
q0, q1, q2 = qubits
f0 = quantum_device.get_element("f0")
```

Each script imports what it uses. SCQT classes come from `_common`, where they are
resolved with `scqt_tools.utils.import_first` and fall back to `quantify` when
`superconducting_qubit_tools` does not import; `optional_import` returns `None` (with a
warning) for packages that may be missing.

### Step 4 — Verify

Run the script directly to confirm the hardware connects and the device is
configured correctly:

```bash
python -m init_scripts.qpu999
```

Or from a notebook:

```python
from init_scripts.qpu999 import quantum_device
print(quantum_device.elements())
```

---

## Helper reference (`_common.py`)

| Helper | Description |
|---|---|
| `@init_script(platform_name, hw_config, load_cfg_file=...)` | Turn the script's element builder into `initialize()` |
| `start_grace(quantum_device)` | Build and register the grace calibration graph |
| `optional_import(*targets)` | First target that imports (`"module:Name"` or a module), else `None` |
| `print_versions()` | Print the versions of SCQT, grace, quantify and qblox |
| `setup_cluster(name, ip)` | Connect to (or reuse) a Qblox Cluster |
| `setup_instrument_coordinator(clusters)` | Create (or reuse) the `InstrumentCoordinator` |
| `setup_utilities()` | Create (or reuse) `meas_ctrl` and `nested_meas_ctrl` |
| `setup_device(platform_name, ...)` | Create (or recreate) the `QuantumDevice` |
| `QuantumDevice.setup_config(hw_config)` | Load hardware config from a dict, Pydantic model, or JSON path |
| `helper_configure_ladder(qd, num_qubits)` | Add qubits, edges, and a feedline in a 1-D ladder topology |
| `helper_defaults(qd, clocks, readouts)` | Set default drive and readout frequencies on all qubits |
