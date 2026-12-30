"""PySide6 graphical interface package for PROJECT ULTRON."""

from interface.ai_core import AICoreWidget
from interface.main_window import UltronMainWindow
from interface.status_panel import StatusPanelWidget
from interface.system_logs import SystemLogsWidget
from interface.terminal import CommandTerminalWidget

__all__ = [
    "AICoreWidget",
    "CommandTerminalWidget",
    "StatusPanelWidget",
    "SystemLogsWidget",
    "UltronMainWindow",
]
