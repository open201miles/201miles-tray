"""
Branding and appearance configuration for ellmos-tray.
Allows seamless switching between mile201 and mile200 (legacy BACH) brandings.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any


@dataclass
class TrayBranding:
    """Configuration class defining the branding, names, icons and labels of the tray."""

    app_id: str = "mile201-tray"
    app_title: str = "mile201 System Tray"
    icon_char: str = "201"
    icon_path: Path | None = None
    notification_title: str = "mile201"
    lock_file: Path | None = None

    # Colors (RGBA)
    color_connected: tuple[int, int, int, int] = (0, 200, 100, 255)       # Green
    color_full_mode: tuple[int, int, int, int] = (255, 165, 0, 255)       # Orange
    color_processing: tuple[int, int, int, int] = (90, 120, 220, 255)     # Blue
    color_disconnected: tuple[int, int, int, int] = (180, 40, 40, 255)    # Red

    # Slot display names
    slot_labels: dict[str, str] = field(default_factory=lambda: {
        "buddha_chat": "💬 Chat",
        "buddha_always_on": "⚡ Always-On Worker",
        "buddha_connector": "📱 Connector",
    })

    # Service display names
    service_labels: dict[str, str] = field(default_factory=lambda: {
        "gui": "Oberfläche",
        "control": "Schnittstelle",
        "ollama": "Ollama",
    })

    # Navigation link labels
    gui_label: str = "mile201 öffnen"
    chat_label: str = "mile201 Chat"
    activity_label: str = "Aktivitätsanzeige"
    messenger_label: str = "Telegram"

    def get_lock_file(self, *, device: bool = False) -> Path:
        """Returns the canonical single-instance lock file path for this branding."""
        if device:
            # All device brands share a single tray process and lock.
            return TrayBranding.mile201().get_lock_file()
        if self.lock_file:
            return self.lock_file
        if self.app_id.startswith(("bach", "mile200")):
            return Path.home() / ".bach" / "chat_tray.lock"
        if self.app_id.startswith("ocean"):
            return Path.home() / ".ocean" / "tray.lock"
        if self.app_id.startswith("ellmos"):
            return Path.home() / ".ellmos" / "tray.lock"
        return Path.home() / ".mile201" / "tray.lock"

    @classmethod
    def mile201(cls) -> TrayBranding:
        """Factory for the default mile201 branding."""
        return cls(
            app_id="mile201-tray",
            app_title="mile201 System Tray",
            icon_char="201",
            notification_title="mile201",
            lock_file=Path.home() / ".mile201" / "tray.lock",
            slot_labels={
                "buddha_chat": "💬 mile201 Chat",
                "buddha_always_on": "⚡ Always-On Worker",
                "buddha_connector": "📱 Connector",
            },
            gui_label="mile201 öffnen",
            chat_label="mile201 Chat",
            activity_label="Aktivitätsanzeige",
            messenger_label="Telegram",
        )

    @classmethod
    def mile200(cls) -> TrayBranding:
        """Factory for the legacy BACH (mile200) branding."""
        return cls(
            app_id="mile200-system",
            app_title="mile200 (Legacy)",
            icon_char="200",
            notification_title="mile200",
            lock_file=Path.home() / ".bach" / "chat_tray.lock",
            slot_labels={
                "buddha_chat": "💬 mile200 Chat",
                "buddha_always_on": "⚡ mile200 Always-On",
                "buddha_connector": "📱 mile200 Connector",
            },
            gui_label="mile200 öffnen",
            chat_label="mile200 Chat",
            activity_label="Aktivitätsanzeige",
            messenger_label="Telegram",
        )

    @classmethod
    def ellmos(cls) -> TrayBranding:
        """Compatibility alias preset with mile201 visible branding."""
        return cls(
            app_id="ellmos-tray",
            app_title="mile201 System Tray",
            icon_char="201",
            notification_title="mile201",
            lock_file=Path.home() / ".ellmos" / "tray.lock",
            slot_labels={
                "buddha_chat": "💬 Chat",
                "buddha_always_on": "⚡ Always-On Worker",
                "buddha_connector": "📱 Connector",
            },
            gui_label="mile201 öffnen",
            chat_label="mile201 Chat",
            activity_label="Aktivitätsanzeige",
            messenger_label="Telegram",
        )

    @classmethod
    def bach(cls) -> TrayBranding:
        """Legacy BACH OS preset rebranded visibly to mile200."""
        return cls(
            app_id="bach-system",
            app_title="mile200 (Legacy)",
            icon_char="200",
            notification_title="mile200",
            lock_file=Path.home() / ".bach" / "chat_tray.lock",
            slot_labels={
                "buddha_chat": "💬 mile200 Chat",
                "buddha_always_on": "⚡ mile200 Always-On",
                "buddha_connector": "📱 mile200 Connector",
            },
            gui_label="mile200 öffnen",
            chat_label="mile200 Chat",
            activity_label="Aktivitätsanzeige",
            messenger_label="Telegram",
        )

    @classmethod
    def ocean(cls) -> TrayBranding:
        """Legacy Ocean preset rebranded visibly to mile201."""
        return cls(
            app_id="ocean-tray",
            app_title="mile201 System Tray",
            icon_char="201",
            notification_title="mile201",
            lock_file=Path.home() / ".ocean" / "tray.lock",
            slot_labels={
                "buddha_chat": "💬 mile201 Chat",
                "buddha_always_on": "⚡ mile201 Worker",
                "buddha_connector": "📱 mile201 Connector",
            },
            gui_label="mile201 öffnen",
            chat_label="mile201 Chat",
            activity_label="Aktivitätsanzeige",
            messenger_label="Telegram",
        )

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> TrayBranding:
        """Builds branding from a configuration dictionary."""
        clean = dict(data)
        if clean.get("lock_file"):
            clean["lock_file"] = Path(clean["lock_file"])
        if clean.get("icon_path"):
            clean["icon_path"] = Path(clean["icon_path"])
        return cls(**clean)
