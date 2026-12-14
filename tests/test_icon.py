"""
Unit tests for dynamic tray icon rendering and color calculations.
"""
from unittest.mock import patch

from PIL import Image

from ellmos_tray.branding import TrayBranding
from ellmos_tray.icon import MILE201_LOGO_PATH, generate_tray_icon, get_status_color


def test_status_color_resolution():
    branding = TrayBranding()

    # Processing takes precedence
    assert get_status_color(branding, connected=True, mode="safe", is_processing=True) == branding.color_processing
    assert get_status_color(branding, connected=False, mode="safe", is_processing=True) == branding.color_processing

    # Full mode when connected
    assert get_status_color(branding, connected=True, mode="full", is_processing=False) == branding.color_full_mode

    # Safe mode when connected
    assert get_status_color(branding, connected=True, mode="safe", is_processing=False) == branding.color_connected

    # Disconnected
    assert get_status_color(branding, connected=False, mode="safe", is_processing=False) == branding.color_disconnected


def test_generate_tray_icon_rendering():
    branding = TrayBranding.mile201()
    icon_img = generate_tray_icon(branding, connected=True, mode="safe", use_cache=False)

    assert isinstance(icon_img, Image.Image)
    assert icon_img.size == (64, 64)
    assert icon_img.mode == "RGBA"
    # Verify bottom-right status badge reflects connected green color
    assert icon_img.getpixel((50, 50))[:3] == branding.color_connected[:3]


def test_generate_tray_icon_bach():
    branding = TrayBranding.bach()
    icon_img = generate_tray_icon(branding, connected=True, mode="full", use_cache=False)

    assert isinstance(icon_img, Image.Image)
    assert icon_img.size == (64, 64)
    assert icon_img.getpixel((50, 50))[:3] == branding.color_full_mode[:3]


def test_generate_tray_icon_override_char_fallback():
    branding = TrayBranding.mile201()
    icon_img = generate_tray_icon(
        branding, connected=True, mode="safe", override_char="201", use_cache=False
    )

    assert isinstance(icon_img, Image.Image)
    assert icon_img.size == (64, 64)
    assert icon_img.mode == "RGBA"


def test_generate_tray_icon_legacy_presets_skip_mile201_logo():
    assert MILE201_LOGO_PATH.is_file()
    for preset in (TrayBranding.mile200(), TrayBranding.bach()):
        with patch("PIL.Image.open") as mock_open:
            img = generate_tray_icon(preset, connected=True, mode="safe", use_cache=False)
            mock_open.assert_not_called()
            assert img.size == (64, 64)
            # Rounded legacy rectangle background uses the status color directly
            assert img.getpixel((10, 10))[:3] == preset.color_connected[:3]


def test_generate_tray_icon_mile201_family_presets_use_logo():
    assert MILE201_LOGO_PATH.is_file()
    for preset in (TrayBranding(), TrayBranding.mile201(), TrayBranding.ocean(), TrayBranding.ellmos()):
        img = generate_tray_icon(preset, connected=True, mode="safe", use_cache=False)
        assert img.size == (64, 64)
        assert img.mode == "RGBA"
        assert img.getpixel((50, 50))[:3] == preset.color_connected[:3]


def test_generate_tray_icon_custom_presets_skip_mile201_logo():
    assert MILE201_LOGO_PATH.is_file()
    custom_presets = (
        TrayBranding(app_id="custom-tray", icon_char="C"),
        TrayBranding.from_dict({"app_id": "custom-tray", "icon_char": "C"}),
        TrayBranding(app_id="custom-tray", icon_char="201"),
        TrayBranding(icon_char="X"),
    )
    for preset in custom_presets:
        with patch("PIL.Image.open") as mock_open:
            img = generate_tray_icon(preset, connected=True, mode="safe", use_cache=False)
            mock_open.assert_not_called()
            assert img.size == (64, 64)
            assert img.getpixel((10, 10))[:3] == preset.color_connected[:3]
