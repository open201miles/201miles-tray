"""Pair a local mile201 Tray device and store its token in the OS vault."""
from __future__ import annotations

import hashlib
import json
import re
import sys
import urllib.error
import urllib.request
from typing import Protocol

from ellmos_tray.client import DEVICE_TOKEN, _direct_opener, normalize_device_origin

SERVICE = "201miles-tray-device"
PAIRING_CODE = re.compile(r"m201p_[A-Za-z0-9_-]{43}")


class DeviceSessionError(RuntimeError):
    """The device operation cannot be completed locally."""


class CredentialStore(Protocol):
    def get_password(self, service: str, username: str) -> str | None: ...
    def set_password(self, service: str, username: str, password: str) -> None: ...
    def delete_password(self, service: str, username: str) -> None: ...


class _WindowsDeviceStore:
    def __init__(self, vault: CredentialStore):
        self._vault = vault

    @staticmethod
    def _service_for_origin(service: str, origin: str) -> str:
        # WinVault writes to the service itself before consulting the username.
        origin_digest = hashlib.sha256(origin.encode("ascii")).hexdigest()
        return f"{service}.{origin_digest}"

    def get_password(self, service: str, username: str) -> str | None:
        return self._vault.get_password(self._service_for_origin(service, username), username)

    def set_password(self, service: str, username: str, password: str) -> None:
        self._vault.set_password(self._service_for_origin(service, username), username, password)

    def delete_password(self, service: str, username: str) -> None:
        self._vault.delete_password(self._service_for_origin(service, username), username)


def open_device_store() -> CredentialStore:
    """Use a known native backend directly, without keyring's fallback chain."""
    try:
        if sys.platform == "win32":
            from keyring.backends.Windows import WinVaultKeyring

            vault = WinVaultKeyring()
        elif sys.platform == "darwin":
            from keyring.backends.macOS import Keyring as MacKeyring

            vault = MacKeyring()
        elif sys.platform.startswith("linux"):
            from keyring.backends.SecretService import Keyring as LinuxKeyring

            vault = LinuxKeyring()
        else:
            raise RuntimeError("unsupported platform")
        if vault.priority <= 0:
            raise RuntimeError("unavailable vault")
    except Exception:
        raise DeviceSessionError(
            "Der native Systemtresor ist nicht verfügbar. Installiere ellmos-tray[device] "
            "und entsperre den Systemtresor."
        ) from None
    if sys.platform == "win32":
        return _WindowsDeviceStore(vault)
    return vault


def stored_device_token(origin: str, store: CredentialStore) -> str | None:
    origin = normalize_device_origin(origin)
    try:
        token = store.get_password(SERVICE, origin)
    except Exception:
        raise DeviceSessionError("Der Systemtresor konnte nicht gelesen werden.") from None
    if token is not None and not DEVICE_TOKEN.fullmatch(token):
        raise DeviceSessionError("Der gespeicherte Gerätezugang hat ein ungültiges Format.")
    return token


def _enroll(origin: str, code: str, label: str) -> str:
    request = urllib.request.Request(
        origin + "/api/device-auth/enroll",
        data=json.dumps({"code": code, "label": label}).encode(),
        headers={"Origin": origin, "Content-Type": "application/json"},
        method="POST",
    )
    try:
        with _direct_opener().open(request, timeout=8) as response:
            content = response.read(4097)
            if response.status != 201 or len(content) > 4096:
                raise ValueError("invalid enrollment response")
            result = json.loads(content)
        token = result.get("token") if isinstance(result, dict) else None
        if not isinstance(token, str) or not DEVICE_TOKEN.fullmatch(token):
            raise ValueError("invalid device token")
    except urllib.error.HTTPError as error:
        error.close()
        raise DeviceSessionError("Die lokale Geräteanmeldung wurde nicht bestätigt.") from None
    except (OSError, ValueError):
        raise DeviceSessionError("Die lokale Geräteanmeldung wurde nicht bestätigt.") from None
    return token


def _revoke(origin: str, token: str) -> None:
    request = urllib.request.Request(
        origin + "/api/device-auth/logout", headers={"Authorization": f"Bearer {token}"}, method="POST"
    )
    try:
        with _direct_opener().open(request, timeout=8) as response:
            if response.status == 204:
                return
    except urllib.error.HTTPError as error:
        if error.code == 401 and error.headers.get("X-GUI-Auth-Mode") == "device":
            error.close()
            return
        error.close()
    except OSError:
        pass
    raise DeviceSessionError("Der lokale Host hat den Widerruf nicht bestätigt.")


def pair_device(origin: str, code: str, store: CredentialStore) -> None:
    origin = normalize_device_origin(origin)
    if not PAIRING_CODE.fullmatch(code):
        raise DeviceSessionError("Der Einmalcode hat ein ungültiges Format.")
    if stored_device_token(origin, store) is not None:
        raise DeviceSessionError("Für diese Adresse ist bereits ein Gerät gekoppelt.")
    token = _enroll(origin, code, "mile201 Desktop-Tray")
    try:
        store.set_password(SERVICE, origin, token)
    except Exception:
        try:
            _revoke(origin, token)
        except DeviceSessionError:
            raise DeviceSessionError(
                "Speichern und Widerruf sind fehlgeschlagen. Widerrufe den Tray-Zugang am Host."
            ) from None
        raise DeviceSessionError("Der Systemtresor war nicht beschreibbar. Der neue Zugang ist widerrufen.") from None


def unpair_device(origin: str, store: CredentialStore) -> None:
    origin = normalize_device_origin(origin)
    token = stored_device_token(origin, store)
    if token is None:
        raise DeviceSessionError("Für diese Adresse ist kein Gerät gekoppelt.")
    _revoke(origin, token)
    try:
        store.delete_password(SERVICE, origin)
    except Exception:
        raise DeviceSessionError("Das Gerät ist widerrufen. Der Eintrag im Systemtresor konnte nicht entfernt werden.") from None
