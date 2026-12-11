"""Native Windows controls for the existing mile201 device session."""

from __future__ import annotations

from collections.abc import Callable

from ellmos_tray.client import ControlApiClient
from ellmos_tray.device_session import CredentialStore, DeviceSessionError, stored_device_token


def show_device_window(
    origin: str,
    store: CredentialStore,
    pair: Callable[[str], None],
    revoke: Callable[[], None],
    *,
    offer_tray_start: bool,
) -> str | None:
    try:
        import tkinter as tk
        from tkinter import ttk
    except ImportError:
        raise DeviceSessionError(
            "Das Gerätefenster benötigt Windows-Python mit Tcl/Tk. Koppeln im Terminal: --pair-device."
        ) from None
    try:
        window = tk.Tk()
    except tk.TclError:
        raise DeviceSessionError("Das Fenster benötigt einen interaktiven Windows-Desktop.") from None
    window.title("mile201-Gerätezugang")
    panel = ttk.Frame(window, padding=16)
    panel.pack(fill="both", expand=True)
    ttk.Label(panel, text=origin).pack(anchor="w")
    ttk.Label(panel, text="Einmalcode vom lokalen mile201-Host").pack(anchor="w", pady=(12, 4))
    entry = ttk.Entry(panel, width=52, show="•")
    entry.pack(fill="x")
    status = tk.StringVar()
    ttk.Label(panel, textvariable=status, wraplength=410).pack(anchor="w", pady=(8, 12))
    actions = ttk.Frame(panel)
    actions.pack(fill="x")
    token: str | None = None
    accepted: str | None = None
    verified = False

    def refresh() -> None:
        nonlocal token, verified
        verified = False
        token = None
        try:
            token = stored_device_token(origin, store)
            if token:
                client = ControlApiClient(device_origin=origin, auth_header=f"Bearer {token}")
                identity = client.api_request("GET", "/api/device-auth/me", timeout=3)
                verified = bool(identity and identity.get("id"))
                status.set("Gekoppelt. Geschützter Gerätestatus bestätigt." if verified else
                           "Der gespeicherte Gerätezugang konnte nicht bestätigt werden.")
            else:
                status.set("Dieses Tray ist noch nicht gekoppelt.")
        except DeviceSessionError as error:
            status.set(str(error))
        entry.configure(state="disabled" if token else "normal")
        pair_button.configure(state="disabled" if token else "normal")
        revoke_button.configure(state="normal" if token else "disabled")
        start_button.configure(state="normal" if verified else "disabled")

    def connect() -> None:
        code = entry.get().strip()
        entry.delete(0, "end")
        try:
            pair(code)
        except DeviceSessionError as error:
            status.set(str(error))
            entry.focus_set()
            return
        refresh()
        if offer_tray_start and verified:
            start_button.focus_set()

    def disconnect() -> None:
        try:
            revoke()
        except DeviceSessionError as error:
            refresh()
            status.set(str(error))
            return
        refresh()
        status.set("Gerätezugang am Host widerrufen.")
        entry.focus_set()

    def start_tray() -> None:
        nonlocal accepted
        if verified:
            accepted = token
            window.destroy()

    pair_button = ttk.Button(actions, text="Koppeln", command=connect)
    pair_button.pack(side="left", padx=(0, 5))
    ttk.Button(actions, text="Status prüfen", command=refresh).pack(side="left", padx=(0, 5))
    revoke_button = ttk.Button(actions, text="Zugang widerrufen", command=disconnect)
    revoke_button.pack(side="left")
    close = ttk.Frame(panel)
    close.pack(fill="x", pady=(10, 0))
    ttk.Button(close, text="Schließen", command=window.destroy).pack(side="right")
    start_button = ttk.Button(close, text="Tray starten", command=start_tray)
    if offer_tray_start:
        start_button.pack(side="right", padx=(0, 5))
    entry.bind("<Return>", lambda _: connect())
    window.bind("<Escape>", lambda _: window.destroy())
    refresh()
    (start_button if offer_tray_start and verified else entry if not token else revoke_button).focus_set()
    window.mainloop()
    return accepted
