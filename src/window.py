"""Transparent frameless overlay window."""

import logging

from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import QWidget, QApplication

from .overlay.widget import PomoCatWidget
from .config.schema import AppSettings

logger = logging.getLogger(__name__)


class PomoCatWindow(QWidget):
    """Frameless, translucent, always-on-top overlay window."""

    def __init__(self, settings: AppSettings):
        super().__init__()
        self._settings = settings
        self._main_widget: PomoCatWidget = None

        # Window flags for overlay behavior
        self.setWindowFlags(
            Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.WindowStaysOnTopHint
            | Qt.WindowType.Tool
        )
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating)

        # Apply settings
        self.setFixedSize(settings.window.width, settings.window.height)
        self.setWindowOpacity(settings.window.opacity)

        # Main widget (child, not central)
        self._main_widget = PomoCatWidget(settings, self)
        self._main_widget.setGeometry(0, 0, settings.window.width, settings.window.height)

        # Position on screen
        self._apply_position(settings.window.position)

        logger.info(
            "Window created: %dx%d, opacity=%.2f, pos=%s",
            settings.window.width, settings.window.height,
            settings.window.opacity, settings.window.position,
        )

    @property
    def main_widget(self) -> "PomoCatWidget":
        """Get the main overlay widget."""
        return self._main_widget

    def _apply_position(self, position: str):
        """Position window on screen based on config."""
        screen = QApplication.primaryScreen()
        if screen is None:
            return
        screen_rect = screen.availableGeometry()
        x, y = 0, 0

        if position == "center":
            x = (screen_rect.width() - self.width()) // 2
            y = (screen_rect.height() - self.height()) // 2
        elif position == "top_left":
            x, y = 20, 20
        elif position == "top_right":
            x = screen_rect.width() - self.width() - 20
            y = 20
        elif position == "bottom_left":
            x = 20
            y = screen_rect.height() - self.height() - 40
        elif position == "bottom_right":
            x = screen_rect.width() - self.width() - 20
            y = screen_rect.height() - self.height() - 40

        self.move(int(x), int(y))

    def update_settings(self, settings: AppSettings):
        """Update window with new settings."""
        self._settings = settings
        self.setFixedSize(settings.window.width, settings.window.height)
        self.setWindowOpacity(settings.window.opacity)
        if self._main_widget:
            self._main_widget.setGeometry(0, 0, settings.window.width, settings.window.height)
            self._main_widget.update_settings(settings)
        self._apply_position(settings.window.position)

    def closeEvent(self, event):
        """Handle close event."""
        event.accept()
