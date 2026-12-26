<p align="center">
  <img src="assets/banner.svg" alt="ellmos-tray banner" width="100%">
</p>

# 201miles-tray (`mile201 Tray`)

[![Version](https://img.shields.io/badge/Version-0.1.3-blue.svg)](pyproject.toml)
[![Python](https://img.shields.io/badge/Python-3.11%20%7C%203.12%20%7C%203.13-blue.svg)](pyproject.toml)
[![License](https://img.shields.io/badge/License-MIT-green.svg)](LICENSE)
[![Last Checked](https://img.shields.io/badge/Last%20Checked-2026--11--23-teal.svg)](CHANGELOG.md)

**Language / Sprache:** **English** | [Deutsch](README_de.md) · **LLM / Agent:** [llms.txt](llms.txt) · [SKILL.md](SKILL.md)

**Pluggable System Tray and Desktop Control Client for mile201 and mile200 (Legacy BACH)**

`201miles-tray` (Python package `ellmos-tray`) provides a cross-platform (Windows, macOS, Linux) system tray application and quick-control interface for local AI environments. It extracts the proven, high-utility desktop tray capabilities of mile200 (legacy BACH OS) into a clean, standalone, decoupled module.

---

## Key Features

1. **Pluggable Branding & Theming**
   - Built-in presets for **mile201** (`--brand mile201`, default, `open201miles` logo) and **mile200** (`--brand mile200`, legacy BACH), with backward-compatible `ellmos`, `bach`, and `ocean` preset aliases.
   - Fully customizable application IDs, menu labels, notification titles, and lock files.
   - Dynamic RGBA status icons reflecting operational state (Safe Mode, Full/Write Mode, Active Processing, Disconnected).

2. **Decoupled Architecture & Process Ownership (v0.1.2)**
   - Clean separation between UI state observation and background task execution.
   - **Start/Attach Detection:** Automatically detects whether backend is already running (`ATTACHED`) or launched by tray (`SPAWNED`).
   - **Clear Process Ownership:** Graceful termination on shutdown only for managed child processes; pre-existing backends are left untouched.
   - Optional pluggable execution runners (`TaskExecutionDelegate`, `LegacyBachIdleRunner`) for full backward compatibility without hardcoded user paths.

3. **Resilience & Recovery (v0.1.2)**
   - **Auto-Reconnect:** State machine (`CONNECTED`, `DISCONNECTED`, `RECONNECTING`) with exponential backoff and connection restored notifications.
   - **Crash- & Sleep-Recovery:** Detects machine suspend/resume cycles, refreshes sockets and states without deadlocking or stalls.
   - **Device Acceptance Check:** Built-in environment verification probing loopback network sockets, service ports, and storage permissions.

4. **Performance & Caching (v0.1.2)**
   - **Icon & Thumbnail Cache:** `IconCache` and `ThumbnailCache` eliminate redundant PIL allocations, font disk loads, and repaints.
   - **Adaptive Polling:** Dynamic polling frequencies (active 2s during processing, normal 5s when idle, backed off up to 30s when reconnecting).

5. **Robust Single-Instance Guarantees**
   - Fail-closed single-instance enforcement via OS byte-range locks (`msvcrt` on Windows, `fcntl.flock` on POSIX).
   - Crash-resilient: Locks are held at the OS kernel file handle level and are immediately freed if a process terminates.

6. **Windows Store & MSIX Readiness (v0.1.2)**
   - Preflight validation tool `tools/store_readiness.py` verifying MSIX manifests, publisher/identity formatting, store assets, WACK criteria, and loopback documentation.

---

## Installation

```bash
pip install -e .
```

### Copyable LLM install prompt

> Create an isolated virtual environment and install this checkout into it: `python -m venv .venv`, activate it (`.venv/Scripts/activate` on Windows, `source .venv/bin/activate` elsewhere), then `python -m pip install -e ".[dev]"`. Verify with `ellmos-tray --help` and `python -m pytest -q`. Do not install into the system interpreter and do not store credentials in the checkout.

Dependencies: `pystray>=0.19.5`, `Pillow>=10.0.0` (see [THIRD_PARTY_LICENSES.md](THIRD_PARTY_LICENSES.md) for Level-1 SBOM and LGPLv3 runtime import notes).

---

## CLI Usage

Run with default mile201 branding:
```bash
ellmos-tray
```

Run with legacy mile200 (BACH) branding and settings:
```bash
ellmos-tray --brand mile200
```

Run with explicit mile201 preset:
```bash
ellmos-tray --brand mile201
```

Device environment acceptance check:
```bash
ellmos-tray --check-device
```

### Desktop requirements for a paired tray

Use Python 3.11 or later with `pystray>=0.19.5` and `Pillow>=10.0.0`.
Pairing and starting with `--mile201-origin` require the `device` extra
(`keyring>=25,<26`). Keep the platform dependencies in offline packages.

- Windows needs Credential Manager, `pywin32-ctypes` and Python with Tcl/Tk for the device window.
- macOS needs a graphical login, an unlocked Keychain and the Quartz and Cocoa frameworks via PyObjC.
- Linux needs an active desktop tray, a session D-Bus and an unlocked Secret Service with
  `SecretStorage` and `jeepney`. Install `python-xlib` for X11. For full menus use a
  GTK or AppIndicator backend with the corresponding system libraries and PyGObject.

The paired tray reads the backend and selected model from the signed-in host at
`/api/status`. It does not probe port 11434 or unload models directly. Selection
alone does not show whether a model is loaded.
Choose **Modellliste beim Host abrufen** to request the model list. This can cause the host to contact a model provider.
The legacy BACH tray without
`--mile201-origin` still checks its configured Ollama service.

In device mode the acceptance check uses the paired address family (for example
`http://127.0.0.1:8000` or `http://[::1]:8000`) for loopback and checks the directory of
`~/.mile201/tray.lock` for every brand. Use **Agenten verwalten…** to manage agents on
the paired host. Missing or stale slot data cannot enable legacy worker controls.
Talk displays only the model reported by `/api/talk/config`. An empty or missing value
shows **kein Modell angegeben**, even after an earlier selection.

### Pair with the local mile201 host

Install the required `device` extra (`python -m pip install ".[device]"` from the checkout).
In a local terminal, generate a one-time code for the running host's workspace:

```bash
mile201 devices pair --workspace /path/to/workspace
ellmos-tray --mile201-origin http://127.0.0.1:8000 --pair-device
ellmos-tray --mile201-origin http://127.0.0.1:8000
```

Use the same loopback address in the desktop connection window. The tray opens Chat, Agents and Roles
on this instance. Closing the tray leaves the service running. Device mode shares one icon lock across
brands and rejects `--start-backend` and `--idle-worker legacy`. Start and stop the service with its installer.

Enter the code at the hidden prompt. Use the host's actual main port, including
when it also provides a separate Control port. The tray uses the configured
numeric loopback origin for its authenticated requests and stores the credential
in the native Windows Credential Manager, macOS Keychain, or Linux Secret Service.
If the native vault is unavailable, pairing stops.

To revoke the device and remove its vault entry, run
`ellmos-tray --mile201-origin http://127.0.0.1:8000 --unpair-device`.
You can also revoke the device from the host with `mile201 devices list` and
`mile201 devices revoke` against the same workspace.

Windows Store & MSIX readiness preflight check:
```bash
ellmos-tray --store-preflight
# or directly:
python tools/store_readiness.py --json
```

Diagnostic smoke test for PromptBoard integration:
```bash
ellmos-tray --smoke-promptboard
```

---

## Python API Usage

```python
from ellmos_tray import TrayApp, TrayBranding, check_device_acceptance

# 1. Using predefined brandings
app = TrayApp(branding=TrayBranding.mile201())

# 2. Run device environment check
report = check_device_acceptance(branding=app.branding)
print(f"Device acceptance passed: {report.passed}")

# 3. Run the system tray
app.run()
```

---

## Testing

```bash
pytest
ruff check .
python tools/store_readiness.py
```

---

## License & Governance

MIT License. Copyright (c) 2026 Lukas Geiger.

- **Third-Party Licenses & SBOM:** [THIRD_PARTY_LICENSES.md](THIRD_PARTY_LICENSES.md)
- **Contributing:** [CONTRIBUTING.md](CONTRIBUTING.md) · **Code of Conduct:** [CODE_OF_CONDUCT.md](CODE_OF_CONDUCT.md)
- **Security & Privacy:** [SECURITY.md](SECURITY.md) · [PRIVACY_POLICY.md](PRIVACY_POLICY.md)
- **Agent / LLM Entrypoints:** [SKILL.md](SKILL.md) · [llms.txt](llms.txt)

---

## Security & Preflight Claim Boundaries

- **Authenticated Control API Redirect, Header & Size Boundary (`#510`):** Authenticated Control API calls attach Bearer tokens strictly to `base_url`, reject `CR`/`LF`/`NUL` header characters (`CWE-113`), cap response payloads to `4 MiB` (`CWE-400`), disable HTTP redirect following (`_NoControlRedirect`), and reject cross-origin redirect targets fail-closed. Browser quick links enforce explicit `http`/`https` schemes (`is_safe_http_url`) before calling `webbrowser.open`.
- **Privacy, Store Preflight & LGPLv3 Boundary (`#511`):** Default connections use local loopback (`127.0.0.1`); remote hosts are only contacted when explicitly configured via `--host` / `--gui-url`. `tools/store_readiness.py` (`--store-preflight`) reports `claim_boundary: "source_and_metadata_preflight_only"` and enumerates external release gates (`msix_package_build`, `authenticode_certificate_signing`, `wack_binary_certification_run`, `partner_center_submission`). See [SECURITY.md](SECURITY.md) (`48h` ack / `5` business days triage / `30` calendar days remediation SLA) and [THIRD_PARTY_LICENSES.md](THIRD_PARTY_LICENSES.md).
