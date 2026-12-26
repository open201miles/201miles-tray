"""
Entry point for running ellmos-tray from the command line.
"""
from __future__ import annotations

import argparse
import getpass
import json
import os
import sys
import warnings
from contextlib import contextmanager
from pathlib import Path

from ellmos_tray.app import TrayApp
from ellmos_tray.branding import TrayBranding
from ellmos_tray.client import ControlApiClient, normalize_device_origin
from ellmos_tray.device_session import (
    CredentialStore,
    DeviceSessionError,
    open_device_store,
    pair_device,
    stored_device_token,
    unpair_device,
)
from ellmos_tray.lock import acquire_single_instance_lock, release_single_instance_lock
from ellmos_tray.runner import LegacyBachIdleRunner, PassiveTaskDelegate


@contextmanager
def _device_registration_lock():
    lock_path = TrayBranding.mile201().get_lock_file().with_name("device-pairing.lock")
    handle = acquire_single_instance_lock(lock_path)
    if handle is None:
        raise DeviceSessionError("Die Gerätekopplung ist bereits in Arbeit oder der Lock ist nicht verfügbar.")
    try:
        yield
    finally:
        release_single_instance_lock(handle)


def _update_device_registration(origin: str, store: CredentialStore, *, pair: bool) -> None:
    with _device_registration_lock():
        if pair:
            if not sys.stdin.isatty():
                raise DeviceSessionError("Gib den Einmalcode in einem interaktiven Terminal ein.")
            with warnings.catch_warnings():
                warnings.simplefilter("error", getpass.GetPassWarning)
                code = getpass.getpass("mile201-Einmalcode: ")
            pair_device(origin, code, store)
            print("Das Tray-Gerät ist gekoppelt.")
        else:
            unpair_device(origin, store)
            print("Der Tray-Gerätezugang ist widerrufen.")


def _open_device_window(origin: str, store: CredentialStore, *, offer_tray_start: bool) -> str | None:
    from ellmos_tray.device_window import show_device_window

    def pair(code: str) -> None:
        with _device_registration_lock():
            pair_device(origin, code, store)

    def revoke() -> None:
        with _device_registration_lock():
            unpair_device(origin, store)

    return show_device_window(origin, store, pair, revoke, offer_tray_start=offer_tray_start)


def main() -> None:
    parser = argparse.ArgumentParser(description="mile201 Unified System Tray")
    parser.add_argument("--host", default="127.0.0.1", help="Control API Host (default: 127.0.0.1)")
    parser.add_argument("--port", type=int, default=8081, help="Control API Port (default: 8081)")
    parser.add_argument(
        "--mile201-origin", help="Explizite Loopback-Adresse des mile201-Hauptports für Geräteanmeldung",
    )
    pairing = parser.add_mutually_exclusive_group()
    pairing.add_argument("--pair-device", action="store_true", help="Tray per Einmalcode koppeln und beenden")
    pairing.add_argument("--unpair-device", action="store_true", help="Tray-Gerätezugang widerrufen und beenden")
    pairing.add_argument("--device-window", action="store_true", help="Windows-Gerätefenster vor dem Tray-Start öffnen")
    parser.add_argument(
        "--gui-url", default=None,
        help="Separate GUI-Basisadresse einschließlich eines optionalen Basispfads",
    )
    parser.add_argument(
        "--brand",
        choices=["mile201", "mile200", "ellmos", "bach", "ocean"],
        default="mile201",
        help="Branding preset to use (default: mile201)",
    )
    parser.add_argument(
        "--smoke-promptboard",
        action="store_true",
        help="Print PromptBoard tray detection smoke data and exit",
    )
    parser.add_argument(
        "--check-device",
        action="store_true",
        help="Run device acceptance check, print JSON report and exit",
    )
    parser.add_argument(
        "--store-preflight",
        action="store_true",
        help="Run Windows Store readiness preflight check, print report and exit",
    )
    parser.add_argument(
        "--start-backend",
        type=str,
        default=None,
        help="Command or script to spawn backend if not already listening",
    )
    parser.add_argument(
        "--idle-worker",
        choices=["auto", "on", "off", "legacy"],
        default="auto",
        help="Backend observer mode; only 'legacy' starts a local idle executor (default: auto)",
    )
    parser.add_argument(
        "--repo-dir",
        type=Path,
        default=None,
        help="Repository root for legacy worker auto-commits",
    )

    args = parser.parse_args()

    if (args.pair_device or args.unpair_device) and args.mile201_origin is None:
        parser.error("--pair-device und --unpair-device benötigen --mile201-origin")
    if args.device_window and (
        sys.platform != "win32" or args.mile201_origin is None or
        args.check_device or args.smoke_promptboard or args.store_preflight
    ):
        parser.error("--device-window benötigt einen regulären Windows-Start mit --mile201-origin")
    if args.mile201_origin is not None and args.gui_url is not None:
        parser.error("--mile201-origin legt auch die GUI-Adresse fest")
    if args.mile201_origin is not None and (args.start_backend is not None or args.idle_worker == "legacy"):
        parser.error("--mile201-origin verbindet nur mit einem vorhandenen Dienst. Backend und lokale Worker bleiben aus.")

    # Preflight tool check if requested
    if args.store_preflight:
        from tools.store_readiness import run_store_readiness_check
        repo_root = Path(__file__).resolve().parent.parent.parent
        success, report = run_store_readiness_check(repo_root)
        print(json.dumps(report, ensure_ascii=False, indent=2))
        sys.exit(0 if success else 1)

    # Resolve branding
    if args.brand == "mile200":
        branding = TrayBranding.mile200()
    elif args.brand == "bach":
        branding = TrayBranding.bach()
    elif args.brand == "ocean":
        branding = TrayBranding.ocean()
    elif args.brand == "ellmos":
        branding = TrayBranding.ellmos()
    else:
        branding = TrayBranding.mile201()

    # Determine runner
    if args.idle_worker == "legacy":
        runner = LegacyBachIdleRunner(repo_dir=args.repo_dir)
    elif args.idle_worker == "off":
        runner = PassiveTaskDelegate(enabled=False)
    else:
        runner = PassiveTaskDelegate(enabled=True)

    gui_url = args.gui_url
    if not gui_url and args.brand in ("ocean", "mile201"):
        gui_url = os.environ.get("OCEAN_GUI_URL") or os.environ.get("MILE201_GUI_URL")
    interactive_device = False
    if args.mile201_origin is not None:
        try:
            origin = normalize_device_origin(args.mile201_origin)
            store = open_device_store()
            if args.pair_device or args.unpair_device:
                _update_device_registration(origin, store, pair=args.pair_device)
                return
            token = stored_device_token(origin, store)
            interactive_device = sys.platform == "win32" and not (args.check_device or args.smoke_promptboard)
            if interactive_device and (token is None or args.device_window):
                token = _open_device_window(origin, store, offer_tray_start=True)
                if token is None:
                    return
            if token is None:
                raise DeviceSessionError("Kopple das Tray zunächst mit --pair-device.")
            client = ControlApiClient(device_origin=origin, auth_header=f"Bearer {token}")
        except (EOFError, KeyboardInterrupt, getpass.GetPassWarning):
            parser.exit(1, "Die verdeckte Code-Eingabe wurde abgebrochen.\n")
        except (DeviceSessionError, ValueError) as error:
            parser.exit(1, f"{error}\n")
    else:
        client = ControlApiClient(host=args.host, port=args.port, gui_url=gui_url)
    tray = TrayApp(branding=branding, client=client, host=client.host, port=client.port, runner=runner)
    if interactive_device:
        def manage_device() -> None:
            try:
                _open_device_window(origin, store, offer_tray_start=False)
                current = stored_device_token(origin, store)
            except DeviceSessionError as error:
                tray.notify(str(error), branding.notification_title)
                return
            if current is None:
                client.auth_header = None
                tray.stop()
            else:
                client.auth_header = f"Bearer {current}"

        tray.device_window = manage_device

    if args.smoke_promptboard:
        print(json.dumps(tray.prompt_manager.smoke_snapshot(), ensure_ascii=False, indent=2))
        return

    if args.check_device:
        report = tray.run_device_acceptance_check()
        print(json.dumps(report, ensure_ascii=False, indent=2))
        sys.exit(0 if report.get("passed") else 1)

    # Spawn backend if requested and not running
    if args.start_backend:
        tray.backend_manager.spawn_backend(args.start_backend)

    # A compatibility brand must not open another icon for the same device client.
    lock_file = (TrayBranding.mile201() if args.mile201_origin is not None else branding).get_lock_file()
    lock = acquire_single_instance_lock(lock_file)
    if lock is None:
        print(
            f"{branding.app_title} läuft bereits (Single-Instance-Lock: {lock_file}).",
            file=sys.stderr,
        )
        sys.exit(3)

    tray._instance_lock = lock
    try:
        tray.run()
    finally:
        tray.stop()


if __name__ == "__main__":
    main()
