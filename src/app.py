"""Main application — wires together config, window, tray, and engine."""

import logging
import sys
from pathlib import Path

from PyQt6.QtWidgets import QApplication

from .config.loader import SettingsLoader
from .config.schema import AppSettings
from .window import PomoCatWindow
from .tray import TrayManager
from .timer.engine import SessionType

logger = logging.getLogger(__name__)


class PomoCatApp:
    """Application orchestrator — manages lifecycle of all components."""

    def __init__(self, config_path: Path = None):
        self._config_loader = SettingsLoader(file_path=config_path)
        self._settings: AppSettings = self._config_loader.settings

        # Create QApplication
        self._qt_app = QApplication(sys.argv)
        self._qt_app.setApplicationName("PomoCat")
        self._qt_app.setOrganizationName("PomoCat")
        self._qt_app.setQuitOnLastWindowClosed(False)

        # Create window
        self._window = PomoCatWindow(self._settings)

        # Get engine from widget
        self._engine = self._window.main_widget.engine

        # Create tray
        self._tray = TrayManager(self._engine, self._window)
        self._tray.show()

        # Connect engine completion signal
        self._engine.on_complete = self._on_session_complete

        logger.info("PomoCat application initialized")

    @property
    def window(self) -> PomoCatWindow:
        return self._window

    @property
    def tray(self) -> TrayManager:
        return self._tray

    @property
    def settings(self) -> AppSettings:
        return self._config_loader.settings

    def _on_session_complete(self, session: SessionType):
        """Handle session completion events."""
        labels = {
            SessionType.WORK: "🎯 Focus session complete! Time for a break.",
            SessionType.SHORT_BREAK: "☕ Break over. Ready to focus?",
            SessionType.LONG_BREAK: "🌿 Long break done. Time to work!",
        }
        message = labels.get(session, "Session complete!")
        self._tray.show_notification("PomoCat", message)
        logger.info("Session complete: %s", session.name)

    def run(self):
        """Start the application."""
        self._window.show()
        logger.info("PomoCat started")
        return self._qt_app.exec()

    def reload_settings(self):
        """Hot-reload settings from disk."""
        self._settings = self._config_loader.reload()
        self._window.update_settings(self._settings)
        logger.info("Settings reloaded")

    def quit(self):
        """Graceful shutdown."""
        self._tray.hide()
        self._window.close()
        self._config_loader.save()
        logger.info("PomoCat shutting down")
