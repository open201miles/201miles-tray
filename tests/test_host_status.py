"""Device-mode service polling must stay on the selected mile201 origin."""

import socket
from pathlib import Path
from unittest.mock import Mock, patch

import pytest

from ellmos_tray.app import TrayApp
from ellmos_tray.branding import TrayBranding
from ellmos_tray.client import ControlApiClient


@pytest.mark.parametrize("branding", [TrayBranding.mile201, TrayBranding.bach])
def test_device_uses_host_backend_even_with_another_brand(mock_pystray, tmp_path, branding, monkeypatch):
    monkeypatch.setattr(Path, "home", lambda: tmp_path)
    origin = "http://127.0.0.1:49125"
    client = ControlApiClient(device_origin=origin, auth_header="Bearer m201d_" + "a" * 43)
    app = TrayApp(client=client, branding=branding())
    app.branding.lock_file = tmp_path / "tray.lock"
    replies = {
        "/api/models": {"ok": True, "models": ["demo", "next"]},
        "/api/status": {"ok": True, "backend": "lmstudio", "model": "demo", "gui": {"available": True}},
        "/api/backends": {"ok": True, "active": "ollama", "backends": {"ollama": {"available": False}}},
    }

    paths = []

    def request(method, path, *args, **kwargs):
        paths.append(path)
        assert method == "GET"
        assert kwargs.get("base", origin) == origin
        return replies.get(path)

    with patch.object(client, "api_request", side_effect=request), patch.object(client, "check_url") as direct:
        app.refresh()
        direct.assert_not_called()
        assert app.backends == {"ollama": {"available": False}}
        assert app.services["gui"]
        assert "/api/models" not in paths and "/api/chat-provider" not in paths
        fetch = next(m for m in app.menu_builder.build_menu().items
                     if getattr(m, "text", "") == "Modellliste beim Host abrufen")
        fetch.action()
        assert app.models == ["demo", "next"]
        app.refresh()
        assert paths.count("/api/models") == 1
        assert app.models == ["demo", "next"]
        replies["/api/status"]["model"] = "new-selection"
        app.refresh()
        assert app.models == []
        replies["/api/status"]["model"] = "demo"
        app.refresh()
        services = next(m.action for m in app.menu_builder.build_menu().items if getattr(m, "text", "") == "Services")
        labels = " ".join(m.text for m in services.items)
        assert "lmstudio" in labels and "demo" in labels
        assert "11434" not in labels and "Ollama" not in labels
        fackel = next(m.action for m in app.menu_builder.build_menu().items
                      if "RAM-Distributor" in getattr(m, "text", ""))
        assert any("RAM-Belegung: vom Host nicht gemeldet" in getattr(m, "text", "") for m in fackel.items)
        assert not any("Unload" in getattr(m, "text", "") and m.visible for m in fackel.items)
        assert not client.get_ram_claiming_status()
        assert not client.release_model_for_compute("demo")["ollama_unloaded"]
        replies.clear()
        app.refresh()
        services = next(m.action for m in app.menu_builder.build_menu().items if getattr(m, "text", "") == "Services")
        assert all("lmstudio" not in m.text and "demo" not in m.text for m in services.items)
        assert not app.services["gui"]

    with patch.object(socket, "create_connection") as connect:
        report = app.run_device_acceptance_check()
    assert connect.called
    assert {call.args[0] for call in connect.call_args_list} == {("127.0.0.1", 49125)}
    assert "ollama" not in report["checks"]["services"]["endpoints"]


def test_unpaired_default_does_not_probe_ollama():
    app = TrayApp()
    app.client.api_request = Mock(return_value=None)
    app.client.check_url = Mock(return_value=False)
    app.refresh()
    assert all("11434" not in c.args[0] for c in app.client.check_url.call_args_list)


def test_legacy_bach_probes_its_configured_ollama_only(tmp_path):
    client = ControlApiClient(ollama_url="http://127.0.0.1:49217")
    app = TrayApp(client=client, branding=TrayBranding.bach())
    app.branding.lock_file = tmp_path / "tray.lock"
    client.api_request = Mock(return_value=None)
    client.check_url = Mock(return_value=True)
    app.refresh()
    client.check_url.assert_any_call("http://127.0.0.1:49217/api/tags")
    client.api_request.assert_any_call("GET", "/api/ps", base=client.ollama_url, timeout=3)
    with patch.object(socket, "create_connection") as connect:
        report = app.run_device_acceptance_check()
    assert report["checks"]["services"]["endpoints"]["ollama"]["port"] == 49217
    assert all(c.args[0][1] != 11434 for c in connect.call_args_list)


BRANDS = (TrayBranding.bach, TrayBranding.ellmos, TrayBranding.mile200, TrayBranding.mile201, TrayBranding.ocean)
STALE = {"ok": True, "slots": {}, "dynamic_workers": [{"id": "stale", "name": "Legacy", "status": "idle"}]}


def paired(brand):
    client = ControlApiClient(device_origin="http://127.0.0.1:49125")
    replies = {"/api/status": {"ok": True, "backend": "test", "model": "chat-only"}}
    client.api_request = Mock(side_effect=lambda method, path, *args, **kwargs: replies.get(path))
    app = TrayApp(client=client, branding=brand())
    app.backend_manager.detect_or_attach = Mock()
    return app, replies


@pytest.mark.parametrize(("family", "host"), [(socket.AF_INET, "127.0.0.1"), (socket.AF_INET6, "::1")])
def test_device_acceptance_uses_selected_loopback(family, host, tmp_path, monkeypatch):
    monkeypatch.setattr(Path, "home", lambda: tmp_path)
    with socket.socket(family, socket.SOCK_STREAM) as listener:
        listener.bind((host, 0))
        listener.listen(4)
        port = listener.getsockname()[1]
        literal = "[::1]" if family == socket.AF_INET6 else host
        client = ControlApiClient(device_origin=f"http://{literal}:{port}")
        report = TrayApp(client=client).run_device_acceptance_check()
    services = report["checks"]["services"]["endpoints"]
    assert set(services) == {"control_api", "gui"}
    assert all(v == {"host": host, "port": port, "reachable": True} for v in services.values())
    assert report["passed"] and report["checks"]["loopback"]["host"] == host


@pytest.mark.parametrize("brand", BRANDS)
def test_paired_storage_probes_the_actual_instance_directory(brand, tmp_path, monkeypatch):
    monkeypatch.setattr(Path, "home", lambda: tmp_path)
    directory = tmp_path / ".mile201"
    directory.write_bytes(b"untouched")
    app, _ = paired(brand)
    with patch.object(socket, "create_connection"):
        report = app.run_device_acceptance_check()
        assert not report["passed"] and report["checks"]["storage"]["status"] == "FAIL"
        assert directory.read_bytes() == b"untouched"
        directory.unlink()
        ok = app.run_device_acceptance_check()
    assert ok["passed"] and ok["checks"]["storage"]["lock_dir"] == str(directory)
    assert list(tmp_path.iterdir()) == [directory] and not list(directory.iterdir())


@pytest.mark.parametrize("brand", BRANDS)
@pytest.mark.parametrize("response", [None, {"ok": False}, STALE])
def test_paired_workers_stay_off_even_with_failed_or_stale_slots(brand, response, mock_pystray):
    app, replies = paired(brand)
    app.dynamic_workers = STALE["dynamic_workers"].copy()
    replies["/api/slots"] = response
    app.refresh()
    items = app.menu_builder.build_menu().items
    labels = [getattr(item, "text", "") for item in items]
    assert not any("Hintergrundagenten" in text for text in labels)
    assert not app.workers_supported and not app.dynamic_workers
    manage = next(item for item in items if "Agenten verwalten" in getattr(item, "text", ""))
    with patch.object(app.menu_builder, "_open_browser_url") as visit:
        manage.action()
    visit.assert_called_once_with(app.client.device_origin + "/agenten/running")


@pytest.mark.parametrize("brand", BRANDS)
def test_paired_worker_callbacks_and_direct_calls_do_not_post(brand, mock_pystray):
    app, _ = paired(brand)
    builder = app.menu_builder
    app.state["connected"] = True
    app.workers_supported = True
    app.dynamic_workers = STALE["dynamic_workers"].copy()
    callbacks = (builder._run_worker_action("stale"), builder._toggle_worker_action("stale", "idle"),
                 builder._delete_worker_action("stale"))
    with patch.object(app, "notify") as notify:
        for action in callbacks:
            action()
        app.client.run_worker("stale")
        app.client.toggle_worker("stale", "paused")
        app.client.delete_worker("stale")
    app.client.api_request.assert_not_called()
    notify.assert_not_called()
    assert not any("Hintergrundagenten" in getattr(item, "text", "") for item in builder.build_menu().items)


@pytest.mark.parametrize("brand", BRANDS)
def test_paired_talk_models_follow_current_config_without_chat_fallback(brand, mock_pystray):
    app, replies = paired(brand)
    config = {"persona": "assistant", "operating_mode": "ptt", "summon_policy": "knock",
              "primary_model": "", "fast_relay_model": ""}
    replies["/api/talk/config"] = {"ok": True, "config": config}
    app.refresh()
    assert app.talk_config["primary_model"] == app.talk_config["fast_relay_model"] == ""
    for fresh in ({"ok": True, "config": config}, {"ok": True, "config": {}}, None, {"ok": False}):
        replies["/api/talk/config"] = {"ok": True, "config": {
            **config, "primary_model": "voice-only", "fast_relay_model": "relay-only"}}
        app.refresh()
        old = app.menu_signature()
        assert any("voice-only" in getattr(i, "text", "") for i in app.menu_builder.build_menu().items)
        replies["/api/talk/config"] = fresh
        app.refresh()
        assert app.menu_signature() != old
        assert app.talk_config["primary_model"] == app.talk_config["fast_relay_model"] == ""
        talk = next(i for i in app.menu_builder.build_menu().items if "Talk [" in getattr(i, "text", ""))
        assert talk.text.endswith("kein Modell angegeben")


def test_legacy_workers_and_talk_defaults_remain_available(mock_pystray):
    client = ControlApiClient()
    client.api_request = Mock(side_effect=lambda method, path, *args, **kwargs:
                              {"/api/status": {"ok": True, "backend": "test"}, "/api/slots": STALE}.get(path))
    client.check_url = Mock(return_value=False)
    app = TrayApp(client=client, branding=TrayBranding.bach())
    app.backend_manager.detect_or_attach = Mock()
    app.refresh()
    labels = [getattr(i, "text", "") for i in app.menu_builder.build_menu().items]
    assert any("Hintergrundagenten (1)" in label for label in labels)
    assert any("Talk [" in label and "qwen3.8:27b-mlx" in label for label in labels)
    builder = app.menu_builder
    builder._run_worker_action("stale")()
    builder._toggle_worker_action("stale", "idle")()
    builder._delete_worker_action("stale")()
    assert [call.args[1] for call in client.api_request.call_args_list if call.args[0] == "POST"] == [
        "/api/workers/run", "/api/workers/toggle", "/api/workers/delete"]
