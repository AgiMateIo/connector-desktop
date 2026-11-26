"""UI module for AgiMate Connector Desktop."""

from .tray import TrayManager, NotificationType
from .settings import SettingsWindow

__all__ = ["TrayManager", "NotificationType", "SettingsWindow"]
