"""
Unit tests for TrayApp lifecycle, notifications, and CLI entry point.
"""
import json
import sys
import threading
from types import ModuleType
from unittest.mock import MagicMock

import pytest

from ellmos_tray import __main__ as main_mod
from ellmos_tray.app import TrayApp
from ellmos_tray.branding import TrayBranding


@pytest.mark.parametrize("legacy", [True, False])
def test_app_refresh_updates_state(mock_pystray, legacy):
    app = TrayApp(branding=TrayBranding.bach() if legacy else TrayBranding.mile201())
    app.client.get_status = MagicMock(return_value={"backend": "ollama", "mode": "safe"})
    app.client.get_backends = MagicMock(return_value={"ollama": {}, "claude": {}})
    app.client.get_models = MagicMock(return_value={"ok": True, "models": ["qwen", "llama"]})
    app.client.get_slots = MagicMock(return_value={"ok": True, "slots": {"buddha_chat": {}}})
    app.client.check_url = MagicMock(return_value=True)

    app.refresh()

    assert app.state["connected"] is True
    assert app.state["backend"] == "ollama"
    assert "ollama" in app.backends
    if not legacy:
        app.client.get_models.assert_not_called()
        app.request_host_models()
    app.client.get_models.assert_called_once_with()
    assert app.models == ["qwen", "llama"]
    assert "buddha_chat" in app.slots
    assert app.services["gui"] is True


def test_app_notification(mock_pystray):
    app = TrayApp(branding=TrayBranding.bach())
    app.icon = mock_pystray.Icon("test")

    app.notify("Test notification message")
    assert len(app.icon.notifications) == 1
    msg, title = app.icon.notifications[0]
    assert msg == "Test notification message"
    assert title == "mile200"


def test_macos_poll_ui_updates_are_coalesced_on_main_thread(monkeypatch):
    scheduled = []
    pyobjc_tools = ModuleType("PyObjCTools")
    pyobjc_tools.__path__ = []
    app_helper = ModuleType("PyObjCTools.AppHelper")
    app_helper.callAfter = lambda callback: scheduled.append(callback)
    monkeypatch.setitem(sys.modules, "PyObjCTools", pyobjc_tools)
    monkeypatch.setitem(sys.modules, "PyObjCTools.AppHelper", app_helper)
    monkeypatch.setattr("ellmos_tray.app.sys.platform", "darwin")

    app = TrayApp()
    state = {"image": "first-image", "menu": "first-menu"}
    mutations = []

    class ThreadCheckingIcon:
        @property
        def icon(self):
            return None

        @icon.setter
        def icon(self, value):
            mutations.append(("icon", value, threading.current_thread()))

        @property
        def menu(self):
            return None

        @menu.setter
        def menu(self, value):
            mutations.append(("menu", value, threading.current_thread()))

    app.icon = ThreadCheckingIcon()
    monkeypatch.setattr(type(app), "icon_image", property(lambda _self: state["image"]))
    monkeypatch.setattr(app.menu_builder, "build_menu", lambda: state["menu"])

    def request_update():
        app.update_ui()

    first = threading.Thread(target=request_update)
    first.start()
    first.join(timeout=2)
    assert not first.is_alive()

    state.update(image="latest-image", menu="latest-menu")
    second = threading.Thread(target=request_update)
    second.start()
    second.join(timeout=2)
    assert not second.is_alive()

    assert mutations == []
    assert len(scheduled) == 1
    scheduled.pop()()
    assert [(kind, value) for kind, value, _thread in mutations] == [
        ("icon", "latest-image"),
        ("menu", "latest-menu"),
    ]
    assert all(thread is threading.main_thread() for _kind, _value, thread in mutations)


@pytest.mark.parametrize("platform", ["win32", "linux"])
def test_non_macos_poll_ui_updates_keep_direct_behavior(monkeypatch, platform):
    monkeypatch.setattr("ellmos_tray.app.sys.platform", platform)
    app = TrayApp()
    mutation_threads = []

    class ThreadRecordingIcon:
        @property
        def icon(self):
            return None

        @icon.setter
        def icon(self, _value):
            mutation_threads.append(threading.current_thread())

        @property
        def menu(self):
            return None

        @menu.setter
        def menu(self, _value):
            mutation_threads.append(threading.current_thread())

    app.icon = ThreadRecordingIcon()
    monkeypatch.setattr(type(app), "icon_image", property(lambda _self: "image"))
    monkeypatch.setattr(app.menu_builder, "build_menu", lambda: "menu")

    worker = threading.Thread(target=app.update_ui)
    worker.start()
    worker.join(timeout=2)

    assert not worker.is_alive()
    assert mutation_threads == [worker, worker]


def test_main_cli_smoke_promptboard(capsys, monkeypatch):
    monkeypatch.setattr(sys, "argv", ["ellmos-tray", "--smoke-promptboard"])
    main_mod.main()

    out = capsys.readouterr().out
    data = json.loads(out)
    assert "library_candidates" in data
    assert "prompt_count" in data


def test_main_refuses_duplicate_instance(capsys, monkeypatch):
    monkeypatch.setattr(sys, "argv", ["ellmos-tray", "--brand", "bach"])
    monkeypatch.setattr(main_mod, "acquire_single_instance_lock", lambda *_: None)

    with pytest.raises(SystemExit) as exc:
        main_mod.main()

    assert exc.value.code == 3
    err = capsys.readouterr().err
    assert "läuft bereits" in err


def test_gui_destinations_exclude_removed_activity_route():
    from ellmos_tray.navigation import GUI_DESTINATIONS, gui_destinations, normalize_gui_url

    paths = [path for _, path in GUI_DESTINATIONS]
    assert "/activity" not in paths
    assert "/agenten/running" in paths
    assert "/agenten/blueprints" in paths
    assert "/routinen" in paths
    assert "/agenten/sessions" in paths

    resolved = dict(gui_destinations("http://127.0.0.1:8000/"))
    assert resolved["📋 Aufgaben"] == "http://127.0.0.1:8000/tasks"
    assert normalize_gui_url("http://127.0.0.1:8000/") == "http://127.0.0.1:8000"


def test_main_auto_idle_worker_uses_passive_delegate_even_for_bach(monkeypatch):
    from ellmos_tray.runner import PassiveTaskDelegate

    captured = {}

    class DummyApp:
        def __init__(self, **kwargs):
            captured.update(kwargs)

        def run(self):
            pass

        def stop(self):
            pass

    monkeypatch.setattr(sys, "argv", ["ellmos-tray", "--brand", "bach", "--idle-worker", "auto"])
    monkeypatch.setattr(main_mod, "acquire_single_instance_lock", lambda *_: MagicMock())
    monkeypatch.setattr(main_mod, "TrayApp", DummyApp)

    main_mod.main()
    assert isinstance(captured["runner"], PassiveTaskDelegate)
