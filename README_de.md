<p align="center">
  <img src="assets/banner.svg" alt="ellmos-tray banner" width="100%">
</p>

# 201miles-tray (`mile201 Tray`)

[![Version](https://img.shields.io/badge/Version-0.1.3-blue.svg)](pyproject.toml)
[![Python](https://img.shields.io/badge/Python-3.11%20%7C%203.12%20%7C%203.13-blue.svg)](pyproject.toml)
[![Lizenz](https://img.shields.io/badge/Lizenz-MIT-green.svg)](LICENSE)

**Sprache / Language:** [English](README.md) | **Deutsch** · **LLM / Agent:** [llms.txt](llms.txt) · [SKILL.md](SKILL.md)

**Pluggbarer System-Tray und Desktop-Steuerungs-Client für mile201 und mile200 (Legacy BACH)**

`201miles-tray` (Python-Paket `ellmos-tray`) bietet eine plattformübergreifende (Windows, macOS, Linux) System-Tray-Anwendung und Schnellsteuerungs-Schnittstelle für lokale KI-Umgebungen. Es überführt die bewährten Desktop-Tray-Funktionen aus mile200 (Legacy BACH OS) in ein sauberes, eigenständiges und entkoppeltes Modul.

---

## Kernfunktionen

1. **Pluggables Branding & Erscheinungsbild**
   - Vorkonfigurierte Presets für **mile201** (`--brand mile201`, Standard mit `open201miles`-Logo) und **mile200** (`--brand mile200`, Legacy BACH) sowie abwärtskompatible Aliase (`ellmos`, `bach`, `ocean`).
   - Vollständig anpassbare Anwendungs-IDs, Menübeschriftungen, Benachrichtigungstitel und Lock-Pfade.
   - Dynamische RGBA-Status-Icons, die den Betriebsstatus visualisieren (Safe-Modus = Grün, Full/Schreibrechte = Orange, Aktiv/Arbeitet = Blau, Getrennt = Rot).

2. **Entkoppelte Architektur & Prozessbesitz (v0.1.2)**
   - Saubere Trennung zwischen Anzeige/Bedienung und Hintergrund-Aufgabenausführung.
   - **Start/Attach-Erkennung:** Erkennt automatisch, ob das Backend bereits aktiv war (`ATTACHED`) oder vom Tray als Kindprozess gestartet wurde (`SPAWNED`).
   - **Klarer Prozessbesitz:** Beim Beenden wird nur ein selbst gestarteter Kindprozess beendet; vorbestehende Backends laufen ungestört weiter.
   - Standardmäßig passiver Beobachter-Modus ohne zusätzliche Last und ohne hartkodierte Benutzerpfade.

3. **Robustheit & Wiederverbindung (v0.1.2)**
   - **Intelligente Reconnect-Automatik:** Zustandsautomat (`CONNECTED`, `DISCONNECTED`, `RECONNECTING`) mit exponentiellem Backoff und Wiederverbindungs-Benachrichtigung.
   - **Crash- & Sleep-Recovery:** Erkennt System-Standby/Ruhezustände und aktualisiert Sockets und Zustände ohne Stillstand.
   - **Integrierte Geräteabnahme:** Prüft eigenständig Loopback-Netzwerk-Sockets (`127.0.0.1`), Service-Ports und Dateisystemberechtigungen.

4. **Performance & Caching-Optimierung (v0.1.2)**
   - **Icon- & Thumbnail-Cache:** `IconCache` und `ThumbnailCache` vermeiden redundante PIL-Allokationen, Font-Ladevorgänge und unnötige Repaints.
   - **Adaptives Polling:** Dynamische Abfrageintervalle (2s bei aktiver Aufgabenverarbeitung, 5s im Normalbetrieb, bis zu 30s Backoff bei Verbindungsunterbrechung).

5. **Zuverlässige Single-Instance-Garantie**
   - Fail-closed Single-Instance-Sperre über OS-Byte-Range-Locks (`msvcrt` unter Windows, `fcntl.flock` unter POSIX).
   - Absturzsicher: Die Sperre wird auf Betriebssystem-Ebene am Dateihandle gehalten und beim Prozessende automatisch vom Kernel freigegeben.

6. **Windows Store & MSIX-Vorbereitung (v0.1.2)**
   - Prüfwerkzeug `tools/store_readiness.py` prüft Manifest, Publisher/Identity-Platzhalter, Store-Icons, WACK-Kriterien und Loopback-Deklarationen maschinenlesbar.

---

## Installation

```bash
pip install -e .
```

### Kopierbarer LLM-Installationsauftrag

> Lege eine isolierte virtuelle Umgebung an und installiere diesen Checkout hinein: `python -m venv .venv`, aktivieren (`.venv/Scripts/activate` unter Windows, sonst `source .venv/bin/activate`), dann `python -m pip install -e ".[dev]"`. Prüfe mit `ellmos-tray --help` und `python -m pytest -q`. Nicht in den System-Interpreter installieren, keine Zugangsdaten im Checkout ablegen.

Abhängigkeiten: `pystray>=0.19.5`, `Pillow>=10.0.0` (siehe [THIRD_PARTY_LICENSES.md](THIRD_PARTY_LICENSES.md) für Level-1-SBOM und LGPLv3-Laufzeitimport-Hinweise).

---

## CLI-Nutzung

Standard-Start mit mile201-Branding:
```bash
ellmos-tray
```

Start mit Legacy-mile200-Branding (ehemals BACH):
```bash
ellmos-tray --brand mile200
```

Expliziter Start mit mile201-Branding:
```bash
ellmos-tray --brand mile201
```

Geräteabnahme-Check durchführen:
```bash
ellmos-tray --check-device
```

### Desktop-Voraussetzungen für ein gekoppeltes Tray

Nutze Python ab 3.11 mit `pystray>=0.19.5` und `Pillow>=10.0.0`.
Für die Kopplung und den Start mit `--mile201-origin` brauchst du das Extra
`device` (`keyring>=25,<26`). Nimm die Plattformabhängigkeiten auch ins Offline-Paket auf.

- Windows benötigt die Anmeldeinformationsverwaltung, `pywin32-ctypes` und Python mit Tcl/Tk für das Gerätefenster.
- macOS benötigt eine grafische Sitzung, den entsperrten Schlüsselbund und die Frameworks Quartz und Cocoa über PyObjC.
- Linux benötigt eine grafische Sitzung mit Tray-Unterstützung, einen D-Bus-Sitzungsbus und einen entsperrten
  Secret Service mit `SecretStorage` und `jeepney`. Installiere für X11 `python-xlib`.
  Für vollständige Menüs nutze GTK oder AppIndicator mit den zugehörigen Systembibliotheken und PyGObject.

Das gekoppelte Tray liest Backend und ausgewähltes Modell am angemeldeten Host über
`/api/status`. Es fragt Port 11434 nicht ab und entlädt keine Modelle direkt. Aus der
Auswahl allein lässt sich nicht ableiten, ob das Modell geladen ist.
Mit **Modellliste beim Host abrufen** forderst du die Liste ausdrücklich an. Dabei kann der Host einen Modellanbieter kontaktieren.
Das bisherige BACH-Tray ohne `--mile201-origin` prüft weiterhin seinen konfigurierten Ollama-Dienst.

Im Gerätemodus prüft die Geräteabnahme die gekoppelte Loopback-Adresse mit der passenden
Adressfamilie (zum Beispiel `http://127.0.0.1:8000` oder `http://[::1]:8000`) und bei allen
Marken das Verzeichnis von `~/.mile201/tray.lock`. Über **Agenten verwalten…** öffnest du die
Agentenverwaltung des gekoppelten Hosts. Fehlende oder veraltete Slot-Daten schalten die
früheren Worker-Aktionen nicht frei. Talk zeigt nur das von `/api/talk/config` gemeldete
Modell. Bei leerem oder fehlendem Wert erscheint **kein Modell angegeben**, auch nach einer
früheren Auswahl.

### Mit dem lokalen mile201-Host koppeln

Installiere das benötigte Extra `device` (`python -m pip install ".[device]"` aus dem Quellordner).
Erzeuge in einem lokalen Terminal einen Einmalcode für den Workspace des laufenden Hosts:

```bash
mile201 devices pair --workspace /pfad/zum/workspace
ellmos-tray --mile201-origin http://127.0.0.1:8000 --pair-device
ellmos-tray --mile201-origin http://127.0.0.1:8000
```

Gib im Verbindungsfenster der Desktop-App dieselbe Loopback-Adresse ein. Das Tray öffnet Chat, Agenten
und Rollen auf dieser Instanz. Beim Beenden des Trays läuft der Dienst weiter. Im Gerätemodus teilen
alle Marken die Sperre für ein einziges Symbol. Die Optionen `--start-backend` und `--idle-worker legacy`
sind dabei gesperrt. Starte und beende den Dienst über seinen Installer.

Gib den Code in der verdeckten Eingabe ein. Verwende den tatsächlichen Hauptport
des Hosts auch dann, wenn dieser zusätzlich einen eigenen Control-Port anbietet.
Unter Windows öffnet der normale Start ohne gespeicherten Zugang ein Gerätefenster mit
verdeckter Code-Eingabe. Ein gekoppeltes Tray öffnet dieselbe Ansicht über **Gerätezugang …**.
Mit `--device-window` lässt sie sich bei einem Neustart auch direkt aufrufen. Das Fenster
benötigt Windows-Python mit Tcl/Tk. Die Terminal-Befehle stehen weiterhin zur Verfügung.

Der Tray sendet authentifizierte Anfragen an die gewählte numerische Loopback-Adresse.
Der Gerätezugang liegt in der Windows-Anmeldeinformationsverwaltung, im
macOS-Schlüsselbund oder im Linux Secret Service. Ist der native Tresor nicht
verfügbar, bricht die Kopplung ab.

Mit `ellmos-tray --mile201-origin http://127.0.0.1:8000 --unpair-device` widerrufst
du das Gerät und entfernst den Tresoreintrag. Am Host kannst du Geräte außerdem
mit `mile201 devices list` und `mile201 devices revoke` im selben Workspace verwalten.

Windows-Store & MSIX Preflight-Check:
```bash
ellmos-tray --store-preflight
# oder direkt:
python tools/store_readiness.py --json
```

Diagnose-Smoke-Test für die PromptBoard-Integration:
```bash
ellmos-tray --smoke-promptboard
```

---

## Python-API-Nutzung

```python
from ellmos_tray import TrayApp, TrayBranding, check_device_acceptance

# 1. Vordefiniertes Branding wählen
app = TrayApp(branding=TrayBranding.mile201())

# 2. Geräteabnahme ausführen
report = check_device_acceptance(branding=app.branding)
print(f"Geräteabnahme bestanden: {report.passed}")

# 3. System-Tray starten
app.run()
```

---

## Tests

```bash
pytest
ruff check .
python tools/store_readiness.py
```

---

## Lizenz & Richtlinien

MIT License. Copyright (c) 2026 Lukas Geiger.

- **Drittanbieter-Lizenzen & SBOM:** [THIRD_PARTY_LICENSES.md](THIRD_PARTY_LICENSES.md)
- **Mitwirken:** [CONTRIBUTING.md](CONTRIBUTING.md) · **Verhaltenskodex:** [CODE_OF_CONDUCT.md](CODE_OF_CONDUCT.md)
- **Sicherheit & Datenschutz:** [SECURITY.md](SECURITY.md) · [PRIVACY_POLICY.md](PRIVACY_POLICY.md)
- **Agenten- / LLM-Einstiege:** [SKILL.md](SKILL.md) · [llms.txt](llms.txt)

---

## Sicherheits- & Preflight-Grenzen (`#510` / `#511`)

- **Authentifizierte Control-API-, Header- & Redirect-Grenze (`#510`):** Authentifizierte Aufrufe der Control API senden Bearer-Token strikt nur an `base_url`, weisen `CR`/`LF`/`NUL`-Steuerzeichen in Headern fail-closed ab (`CWE-113`), begrenzen HTTP-Antworten auf `4 MiB` (`CWE-400`), deaktivieren HTTP-Weiterleitungen (`_NoControlRedirect`) und lehnen Ursprungswechsel ab. Browser-Direktzugriffe prüfen vor `webbrowser.open` auf ein explizites `http`-/`https`-Schema (`is_safe_http_url`).
- **Datenschutz-, Store-Preflight- & LGPLv3-Grenze (`#511`):** Standardverbindungen nutzen ausschließlich lokales Loopback (`127.0.0.1`); entfernte Hosts werden nur bei expliziter Angabe von `--host` bzw. `--gui-url` kontaktiert. `tools/store_readiness.py` (`--store-preflight`) meldet `claim_boundary: "source_and_metadata_preflight_only"` und weist externe Freigabeschritte (`msix_package_build`, `authenticode_certificate_signing`, `wack_binary_certification_run`, `partner_center_submission`) transparent aus. Details und angestrebte SLAs (`48h` Bestätigung / `5` Werktage Triage / `30` Kalendertage Behebung) stehen in [SECURITY.md](SECURITY.md) und [THIRD_PARTY_LICENSES.md](THIRD_PARTY_LICENSES.md).
