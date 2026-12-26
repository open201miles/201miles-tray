"""Device-mode service polling must stay on the selected mile201 origin."""

import socket
from unittest.mock import Mock, patch

import pytest

from ellmos_tray.app import TrayApp
from ellmos_tray.branding import TrayBranding
from ellmos_tray.client import ControlApiClient


@pytest.mark.parametrize("branding", [TrayBranding.mile201, TrayBranding.bach])
def test_device_uses_host_backend_even_with_another_brand(mock_pystray, tmp_path, branding):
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
