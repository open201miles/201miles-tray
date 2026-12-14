"""
Dynamic icon generation for ellmos-tray.
Generates multi-platform RGBA icons indicating connectivity, execution mode, and activity.
"""
from __future__ import annotations

import sys
from collections.abc import Callable
from pathlib import Path
from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    from PIL import Image

    from ellmos_tray.branding import TrayBranding


MILE201_LOGO_PATH = Path(__file__).resolve().parent / "mile201_logo.png"
MILE201_LOGO_APP_IDS = frozenset({"mile201-tray", "ocean-tray", "ellmos-tray"})


def get_status_color(
    branding: TrayBranding,
    connected: bool,
    mode: str = "safe",
    is_processing: bool = False,
) -> tuple[int, int, int, int]:
    """Resolves the appropriate status color based on connectivity and state."""
    if is_processing:
        return branding.color_processing
    if connected:
        if mode == "full":
            return branding.color_full_mode
        return branding.color_connected
    return branding.color_disconnected


def _uses_mile201_logo(branding: TrayBranding) -> bool:
    """Return True only for explicit mile201-family presets using the '201' badge."""
    normalized_app_id = (branding.app_id or "").strip().lower()
    return normalized_app_id in MILE201_LOGO_APP_IDS and branding.icon_char == "201"


def generate_tray_icon_uncached(
    branding: TrayBranding,
    connected: bool,
    mode: str = "safe",
    is_processing: bool = False,
    override_char: str | None = None,
    font_provider: Callable[[str | None, int], Any] | None = None,
) -> Image.Image:
    """Renders a fresh 64x64 RGBA icon displaying the branding character on a status-colored background."""
    from PIL import Image, ImageDraw, ImageFont

    from ellmos_tray.cache import ThumbnailCache

    if branding.icon_path and branding.icon_path.exists():
        thumb = ThumbnailCache.get_instance().get_thumbnail(branding.icon_path, size=(64, 64))
        if thumb is not None:
            return thumb
        try:
            custom_img = Image.open(branding.icon_path).convert("RGBA")
            return custom_img.resize((64, 64))
        except Exception:
            pass

    color = get_status_color(
        branding,
        connected=connected,
        mode=mode,
        is_processing=is_processing,
    )
    if override_char is None and _uses_mile201_logo(branding) and MILE201_LOGO_PATH.is_file():
        try:
            resampling = getattr(getattr(Image, "Resampling", Image), "LANCZOS", 1)
            base_img = Image.open(MILE201_LOGO_PATH).convert("RGBA").resize((64, 64), resampling)
            draw = ImageDraw.Draw(base_img)
            draw.ellipse([40, 40, 61, 61], fill=color, outline=(12, 18, 28, 255), width=2)
            return base_img
        except Exception:
            pass

    img = Image.new("RGBA", (64, 64), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)
    draw.rounded_rectangle([4, 4, 60, 60], radius=12, fill=color)

    char = override_char if override_char is not None else branding.icon_char
    font_size = 22 if len(char) > 1 else 32
    font: Any = None
    if font_provider:
        font = font_provider(None, font_size)
    else:
        try:
            if sys.platform == "darwin":
                font = ImageFont.truetype("/System/Library/Fonts/Helvetica.ttc", font_size)
            elif sys.platform == "win32":
                font = ImageFont.truetype("arial", font_size)
            else:
                font = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", font_size)
        except OSError:
            try:
                font = ImageFont.load_default()
            except Exception:
                font = None

    if font:
        try:
            bbox = font.getbbox(char)
            text_w = bbox[2] - bbox[0]
            text_h = bbox[3] - bbox[1]
            draw.text(((64 - text_w) / 2, (60 - text_h) / 2), char, fill="white", font=font)
        except Exception:
            draw.text((16, 12), char, fill="white", font=font)
    else:
        draw.text((16, 14), char, fill="white")

    return img


def generate_tray_icon(
    branding: TrayBranding,
    connected: bool,
    mode: str = "safe",
    is_processing: bool = False,
    override_char: str | None = None,
    use_cache: bool = True,
) -> Image.Image:
    """Renders or retrieves from cache a 64x64 RGBA icon."""
    if not use_cache:
        return generate_tray_icon_uncached(
            branding=branding,
            connected=connected,
            mode=mode,
            is_processing=is_processing,
            override_char=override_char,
        )

    from ellmos_tray.cache import IconCache

    return IconCache.get_instance().get_or_render_icon(
        branding=branding,
        connected=connected,
        mode=mode,
        is_processing=is_processing,
        override_char=override_char,
    )
