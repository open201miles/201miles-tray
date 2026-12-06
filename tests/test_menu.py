"""
Unit tests for MenuBuilder, menu signature generation, and browser URL scheme guard.
"""
from unittest.mock import patch

from ellmos_tray.app import TrayApp
from ellmos_tray.branding import TrayBranding
from ellmos_tray.menu import MenuBuilder


def test_build_menu_disconnected(mock_pystray):
    app = TrayApp(branding=TrayBranding.ellmos())
    app.state["connected"] = False

    builder = MenuBuilder(app)
    menu = builder.build_menu()

    item_texts = [item.text for item in menu.items if hasattr(item, "text")]
    assert any("Nicht verbunden" in t for t in item_texts)
    assert any("Services" in t for t in item_texts)
    assert any("Beenden" in t for t in item_texts)


def test_build_menu_connected(mock_pystray):
    app = TrayApp(branding=TrayBranding.bach())
    app.state["connected"] = True
    app.state["mode"] = "full"
    app.state["think"] = True
    app.models = ["qwen3.8:27b-mlx", "llama3.3:70b"]
    app.slots = {
        "buddha_chat": {"model": "qwen3.8:27b-mlx", "backend": "ollama", "mode": "safe"},
    }
    app.dynamic_workers = [
        {"id": "w1", "name": "Reviewer", "status": "idle", "model": "qwen3.8:27b-mlx"},
    ]

    builder = MenuBuilder(app)
    menu = builder.build_menu()

    item_texts = [item.text for item in menu.items if hasattr(item, "text")]
    assert any("Modus: FULL | Denken: AN" in t for t in item_texts)
    assert any("Deine Agenten (Modell-Bindung & Claim)" in t for t in item_texts)
    assert any("mile200 Chat" in t for t in item_texts)
    assert any("Hintergrundagenten" in t for t in item_texts)
    assert any("RAM-Distributor (Fackelpriorität:" in t for t in item_texts)
    assert any("mile200 öffnen" in t for t in item_texts)
    assert any("Direktzugriff (Seiten & Kanäle)" in t for t in item_texts)
    assert not any("/activity" in t or "Aktivitätsanzeige" in t for t in item_texts)

    talk_menu = next(item.action for item in menu.items if hasattr(item, "text") and "Talk [" in item.text and hasattr(item.action, "items"))
    talk_mode_menu = next(item.action for item in talk_menu.items if hasattr(item, "text") and "Betriebsart:" in item.text)
    talk_mode_texts = [item.text for item in talk_mode_menu.items if hasattr(item, "text")]
    assert any("Hey Buddha" in t for t in talk_mode_texts)
    assert not any("Hey mile201" in t for t in talk_mode_texts)


def test_menu_signature_reacts_to_changes(mock_pystray):
    app = TrayApp(branding=TrayBranding.ellmos())
    sig1 = app.menu_signature()

    app.state["connected"] = True
    sig2 = app.menu_signature()
    assert sig1 != sig2

    app.state["mode"] = "full"
    sig3 = app.menu_signature()
    assert sig2 != sig3

    # Identical state produces identical signature
    assert app.menu_signature() == sig3


def test_permissions_sub_flyout_and_talk_link(mock_pystray):
    app = TrayApp(branding=TrayBranding.bach())
    builder = MenuBuilder(app)
    menu = builder.build_menu()
    item_texts = [item.text for item in menu.items if hasattr(item, "text")]
    assert any("Berechtigungen (Permissions)" in t for t in item_texts)
    quick_menu = next(item.action for item in menu.items if hasattr(item, "text") and "Direktzugriff" in item.text)
    quick_texts = [item.text for item in quick_menu.items if hasattr(item, "text")]
    assert any("mile201 Talk" in t for t in quick_texts)
    assert any("Agenten · Running und Verlauf" in t for t in quick_texts)
    sig_before = app.menu_signature()
    app.permissions["camera"] = True
    assert app.menu_signature() != sig_before


def test_open_browser_url_blocks_non_http_schemes():
    with patch("webbrowser.open", return_value=True) as mock_open:
        assert MenuBuilder._open_browser_url("file:///C:/Windows/System32/calc.exe") is False
        assert MenuBuilder._open_browser_url("javascript:alert(1)") is False
        assert MenuBuilder._open_browser_url("\\\\evil.example\\share\\payload.exe") is False
        mock_open.assert_not_called()

        assert MenuBuilder._open_browser_url("https://t.me/bach_assistant_bot") is True
        mock_open.assert_called_once_with("https://t.me/bach_assistant_bot")
