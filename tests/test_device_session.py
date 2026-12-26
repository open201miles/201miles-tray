import json
import socket
import sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from threading import Thread
from types import ModuleType, SimpleNamespace

import pytest

from ellmos_tray import __main__ as cli
from ellmos_tray import device_session
from ellmos_tray.client import ControlApiClient, normalize_device_origin
from ellmos_tray.device_session import (
    SERVICE,
    DeviceSessionError,
    pair_device,
    stored_device_token,
    unpair_device,
)

CODE = "m201p_" + "a" * 43
TOKEN = "m201d_" + "b" * 43


class FixtureStore:
    def __init__(self):
        self.entries = {}

    def get_password(self, service, origin):
        return self.entries.get((service, origin))

    def set_password(self, service, origin, password):
        self.entries[service, origin] = password

    def delete_password(self, service, origin):
        del self.entries[service, origin]


@pytest.fixture
def local_hosts():
    events = []
    servers = []
    threads = []
    redirect = {}

    class Host(BaseHTTPRequestHandler):
        def log_message(self, *_):
            pass

        def send_json(self, status, body):
            self.send_response(status)
            self.send_header("Content-Type", "application/json")
            self.send_header("X-GUI-Auth-Mode", "device")
            self.end_headers()
            self.wfile.write(json.dumps(body).encode())

        def do_GET(self):
            auth = self.headers.get("Authorization")
            events.append((self.server.server_port, self.path, auth, self.headers.get("Origin")))
            if self.path in redirect:
                self.send_response(302)
                self.send_header("Location", redirect[self.path])
                self.end_headers()
            elif getattr(self.server, "active", False) and auth == f"Bearer {TOKEN}":
                self.send_json(200, {"ok": True})
            else:
                self.send_json(401, {})

        def do_POST(self):
            auth = self.headers.get("Authorization")
            events.append((self.server.server_port, self.path, auth, self.headers.get("Origin")))
            if self.path in redirect:
                self.send_response(307)
                self.send_header("Location", redirect[self.path])
                self.end_headers()
            elif self.path == "/api/device-auth/enroll":
                body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
                if auth is None and body == {"code": CODE, "label": "mile201 Desktop-Tray"}:
                    self.server.active = True
                    self.send_json(201, {"token": TOKEN})
                else:
                    self.send_json(403, {})
            elif auth == f"Bearer {TOKEN}" and self.path == "/api/device-auth/logout":
                self.server.active = False
                self.send_response(204)
                self.end_headers()
            else:
                self.send_json(401, {})

    try:
        for _ in range(2):
            server = ThreadingHTTPServer(("127.0.0.1", 0), Host)
            servers.append(server)
            thread = Thread(target=server.serve_forever, daemon=True)
            threads.append(thread)
            thread.start()
        yield servers[0].server_port, servers[1].server_port, events, redirect
    finally:
        for server, thread in zip(servers, threads, strict=True):
            server.shutdown()
            server.server_close()
            thread.join(timeout=3)


@pytest.mark.parametrize("value", [
    "http://localhost:8000", "http://127.0.0.1", "http://127.0.0.1:8000/api",
    "http://127.0.0.1:8000?query", "http://127.0.0.1:8000@elsewhere", "http://127.0.0.1:0",
    "http://127.0.0.1:65536", "https://127.0.0.1:8000", "http://192.0.2.1:8000", "",
])
def test_device_requests_require_an_explicit_numeric_loopback_origin(value):
    with pytest.raises(ValueError, match="Loopback"):
        normalize_device_origin(value)


def test_enroll_and_revoke_are_bound_to_the_explicit_origin(local_hosts, monkeypatch):
    port, other_port, events, _ = local_hosts
    origin = f"http://127.0.0.1:{port}"
    other = f"http://127.0.0.1:{other_port}"
    store = FixtureStore()
    monkeypatch.setenv("BACH_CONTROL_API_TOKEN", "legacy-fixture")
    assert ControlApiClient(device_origin=origin).get_status() is None
    assert events[-1][2] is None

    pair_device(origin, CODE, store)
    assert events[-1] == (port, "/api/device-auth/enroll", None, origin)
    assert store.entries == {(SERVICE, origin): TOKEN}
    client = ControlApiClient(device_origin=origin, auth_header=f"Bearer {stored_device_token(origin, store)}")
    assert client.get_status() == {"ok": True}
    assert client.api_request("GET", "/api/status", base=other) is None
    assert events[-1] == (other_port, "/api/status", None, None)

    unpair_device(origin, store)
    assert store.entries == {}
    assert client.get_status() is None


def test_windows_vault_uses_a_separate_bare_service_target_per_origin(local_hosts, monkeypatch):
    class WinVault:
        priority = 5

        def __init__(self):
            self.entries = {}

        def get_password(self, service, origin):
            assert service != SERVICE
            entry = self.entries.get(service)
            return entry[1] if entry and entry[0] == origin else None

        def set_password(self, service, origin, password):
            assert service != SERVICE
            self.entries[service] = (origin, password)

        def delete_password(self, service, origin):
            assert service != SERVICE
            assert self.entries[service][0] == origin
            del self.entries[service]

    vault = WinVault()
    windows = ModuleType("keyring.backends.Windows")
    windows.WinVaultKeyring = lambda: vault
    monkeypatch.setitem(sys.modules, windows.__name__, windows)
    monkeypatch.setattr(device_session, "sys", SimpleNamespace(platform="win32"))
    store = device_session.open_device_store()
    first_port, second_port, _, _ = local_hosts
    first = f"http://127.0.0.1:{first_port}"
    second = f"http://127.0.0.1:{second_port}"

    pair_device(first + "/", CODE, store)
    pair_device(second, CODE, store)

    assert set(vault.entries.values()) == {(first, TOKEN), (second, TOKEN)}
    assert all(target.startswith(SERVICE + ".") for target in vault.entries)
    assert stored_device_token(first, store) == stored_device_token(second + "/", store) == TOKEN

    unpair_device(first, store)
    assert stored_device_token(first, store) is None
    assert stored_device_token(second, store) == TOKEN

    unpair_device(second, store)
    assert vault.entries == {}


def test_pairing_code_and_bearer_are_not_redirected(local_hosts):
    port, other_port, events, redirects = local_hosts
    origin = f"http://127.0.0.1:{port}"
    other = f"http://127.0.0.1:{other_port}"
    redirects["/api/device-auth/enroll"] = other + "/api/device-auth/enroll"
    with pytest.raises(DeviceSessionError, match="nicht bestätigt"):
        pair_device(origin, CODE, FixtureStore())
    assert all(event[0] == port for event in events)

    redirects["/api/status"] = other + "/api/status"
    client = ControlApiClient(device_origin=origin, auth_header=f"Bearer {TOKEN}")
    assert client.get_status() is None
    assert all(event[0] == port for event in events)


@pytest.mark.parametrize("extra", [["--start-backend", "unused"], ["--idle-worker", "legacy"]])
def test_device_mode_never_launches_another_backend_or_local_worker(monkeypatch, extra):
    monkeypatch.setattr(sys, "argv", ["tray", "--mile201-origin", "http://127.0.0.1:49112", *extra])
    monkeypatch.setattr(cli, "open_device_store", lambda: pytest.fail("unexpected device access"))
    with pytest.raises(SystemExit) as error:
        cli.main()
    assert error.value.code == 2


@pytest.mark.parametrize("brand", ["mile201", "mile200", "ocean", "bach", "ellmos"])
def test_compatibility_brand_does_not_create_a_second_device_tray(monkeypatch, brand):
    origin = "http://127.0.0.1:49112"
    store = FixtureStore()
    store.set_password(SERVICE, origin, TOKEN)
    monkeypatch.setattr(cli, "open_device_store", lambda: store)
    monkeypatch.setattr(sys, "argv", ["tray", "--mile201-origin", origin, "--brand", brand])
    paths = []
    monkeypatch.setattr(cli, "acquire_single_instance_lock", paths.append)
    monkeypatch.setattr(cli.TrayApp, "run", lambda _: pytest.fail("unexpected second icon"))
    with pytest.raises(SystemExit) as error:
        cli.main()
    assert error.value.code == 3
    assert paths == [cli.TrayBranding.mile201().get_lock_file()]


def test_native_mode_refuses_legacy_header():
    with pytest.raises(ValueError, match="Geräteformat"):
        ControlApiClient(device_origin="http://127.0.0.1:8000", auth_header="Bearer legacy-fixture")


def test_native_mode_keeps_the_ipv6_loopback_origin_well_formed():
    client = ControlApiClient(device_origin="http://[::1]:8000/")
    assert (client.host, client.port) == ("::1", 8000)
    assert client.base_url == client.gui_url == "http://[::1]:8000"
    assert client.ollama_url == "http://[::1]:11434"


def test_vault_write_failure_revokes_the_new_credential(local_hosts):
    class UnwritableVault(FixtureStore):
        def set_password(self, *_):
            raise OSError("the fixture store is not writable")

    port, _, events, _ = local_hosts
    store = UnwritableVault()
    with pytest.raises(DeviceSessionError, match="Zugang ist widerrufen"):
        pair_device(f"http://127.0.0.1:{port}", CODE, store)
    assert events[-1] == (port, "/api/device-auth/logout", f"Bearer {TOKEN}", None)
    assert store.entries == {}


def test_pairing_cli_reads_code_interactively_and_never_prints_it(monkeypatch, capsys):
    origin = "http://127.0.0.1:8000"
    store = FixtureStore()
    monkeypatch.setattr(sys, "argv", ["ellmos-tray", "--mile201-origin", origin, "--pair-device"])
    monkeypatch.setattr(sys.stdin, "isatty", lambda: True)
    monkeypatch.setattr(cli, "open_device_store", lambda: store)
    monkeypatch.setattr(cli.getpass, "getpass", lambda _: CODE)
    observed = []
    lock = object()
    released = []
    monkeypatch.setattr(cli, "acquire_single_instance_lock", lambda _: lock)
    monkeypatch.setattr(cli, "release_single_instance_lock", released.append)
    monkeypatch.setattr(cli, "pair_device", lambda *args: observed.append(args))
    cli.main()
    assert observed == [(origin, CODE, store)]
    assert released == [lock]
    result = capsys.readouterr()
    assert CODE not in result.out + result.err
    assert "gekoppelt" in result.out


def test_parallel_pairing_cli_refuses_before_prompt(monkeypatch, capsys):
    monkeypatch.setattr(sys, "argv", ["ellmos-tray", "--mile201-origin", "http://127.0.0.1:8000", "--pair-device"])
    monkeypatch.setattr(cli, "open_device_store", FixtureStore)
    monkeypatch.setattr(cli, "acquire_single_instance_lock", lambda _: None)
    monkeypatch.setattr(cli.getpass, "getpass", lambda _: pytest.fail("the prompt must stay closed"))
    with pytest.raises(SystemExit) as result:
        cli.main()
    assert result.value.code == 1
    assert "Gerätekopplung ist bereits in Arbeit" in capsys.readouterr().err


def test_regular_windows_start_offers_the_device_window_before_a_tray_can_open(monkeypatch):
    origin = "http://127.0.0.1:8000"
    store = FixtureStore()
    monkeypatch.setattr(cli.sys, "platform", "win32")
    monkeypatch.setattr(sys, "argv", ["ellmos-tray", "--mile201-origin", origin])
    monkeypatch.setattr(cli, "open_device_store", lambda: store)
    observed = []

    def window(value, vault, *, offer_tray_start):
        observed.append((value, vault, offer_tray_start))
        return None

    monkeypatch.setattr(cli, "_open_device_window", window)
    monkeypatch.setattr(cli, "TrayApp", lambda **_: pytest.fail("closing the window must not open the tray"))
    cli.main()
    assert observed == [(origin, store, True)]


def test_windows_tray_management_removes_in_memory_authorization_after_revocation(monkeypatch):
    origin = "http://127.0.0.1:8000"
    store = FixtureStore()
    store.set_password(SERVICE, origin, TOKEN)
    monkeypatch.setattr(cli.sys, "platform", "win32")
    monkeypatch.setattr(sys, "argv", ["ellmos-tray", "--mile201-origin", origin])
    monkeypatch.setattr(cli, "open_device_store", lambda: store)
    monkeypatch.setattr(cli, "acquire_single_instance_lock", lambda _: object())
    stopped = []

    class Tray:
        def __init__(self, client, **_):
            self.client = client

        def run(self):
            assert self.client.auth_header == f"Bearer {TOKEN}"
            self.device_window()
            assert self.client.auth_header is None

        def stop(self):
            stopped.append(True)

    def window(address, vault, *, offer_tray_start):
        assert address == origin and vault is store and not offer_tray_start
        store.delete_password(SERVICE, origin)

    monkeypatch.setattr(cli, "TrayApp", Tray)
    monkeypatch.setattr(cli, "_open_device_window", window)
    cli.main()
    assert stopped


def test_paired_poll_uses_only_the_enrolled_service(local_hosts, monkeypatch):
    from ellmos_tray.app import TrayApp

    port, _, events, _ = local_hosts
    origin = f"http://127.0.0.1:{port}"
    store = FixtureStore()
    pair_device(origin, CODE, store)
    client = ControlApiClient(device_origin=origin, auth_header=f"Bearer {stored_device_token(origin, store)}")
    events.clear()
    connect = socket.create_connection
    attempts = []

    def fixture_only(address, *args, **kwargs):
        attempts.append(address)
        assert address == ("127.0.0.1", port)
        return connect(address, *args, **kwargs)

    monkeypatch.setattr(socket, "create_connection", fixture_only)
    TrayApp(client=client).refresh()
    assert attempts and all(address == ("127.0.0.1", port) for address in attempts)
    assert events and all(event[0] == port and event[2] == f"Bearer {TOKEN}" for event in events)
    paths = {event[1] for event in events}
    assert "/api/status" in paths
    assert paths.isdisjoint({"/api/models", "/api/chat-provider", "/api/tags", "/api/ps"})
