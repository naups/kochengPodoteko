"""System tray icon and menu for PomoCat."""

import logging

from PyQt6.QtCore import Qt, QTimer
from PyQt6.QtGui import QIcon, QAction, QPixmap
from PyQt6.QtWidgets import QSystemTrayIcon, QMenu

from PyQt6.QtWidgets import QApplication
from .timer.engine import PomodoroEngine, SessionType

logger = logging.getLogger(__name__)


def _create_tray_icon() -> QIcon:
    """Create a simple colored square as tray icon (no external file needed)."""
    pixmap = QPixmap(32, 32)
    pixmap.fill(Qt.GlobalColor.transparent)
    from PyQt6.QtGui import QPainter, QColor, QBrush, QPen
    painter = QPainter(pixmap)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    painter.setBrush(QBrush(QColor(220, 120, 80)))
    painter.setPen(QPen(QColor(200, 100, 60), 1))
    painter.drawRoundedRect(2, 2, 28, 28, 6, 6)
    # Simple cat face
    painter.setBrush(QBrush(QColor(255, 255, 255, 200)))
    painter.setPen(Qt.PenStyle.NoPen)
    painter.drawEllipse(8, 9, 6, 6)
    painter.drawEllipse(18, 9, 6, 6)
    painter.setBrush(QBrush(QColor(50, 50, 50)))
    painter.drawEllipse(10, 11, 3, 3)
    painter.drawEllipse(19, 11, 3, 3)
    # Nose
    painter.setBrush(QBrush(QColor(240, 100, 100)))
    painter.drawEllipse(14, 17, 4, 3)
    painter.end()
    return QIcon(pixmap)


class TrayManager:
    """System tray icon with menu for background control."""

    def __init__(self, engine: PomodoroEngine, parent_widget=None):
        self._engine = engine
        self._parent = parent_widget

        self._tray = QSystemTrayIcon(_create_tray_icon(), parent_widget)
        self._tray.setToolTip("PomoCat")

        # Build menu
        self._menu = QMenu()

        self._action_status = self._menu.addAction("⏸ Idle")
        self._action_status.setEnabled(False)
        self._menu.addSeparator()

        self._action_start = self._menu.addAction("▶ Start")
        self._action_start.triggered.connect(self._on_start)

        self._action_pause = self._menu.addAction("⏸ Pause")
        self._action_pause.triggered.connect(self._on_pause)
        self._action_pause.setEnabled(False)

        self._action_skip = self._menu.addAction("⏭ Skip Session")
        self._action_skip.triggered.connect(self._on_skip)

        self._menu.addSeparator()

        self._action_show = self._menu.addAction("🐱 Show Window")
        self._action_show.triggered.connect(self._on_show)

        self._action_hide = self._menu.addAction("🐱 Hide Window")
        self._action_hide.triggered.connect(self._on_hide)

        self._menu.addSeparator()

        self._action_quit = self._menu.addAction("🚪 Quit")
        self._action_quit.triggered.connect(self._on_quit)

        self._tray.setContextMenu(self._menu)

        # Update status periodically
        self._update_timer = QTimer(parent_widget)
        self._update_timer.timeout.connect(self._update_status)
        self._update_timer.start(2000)

        # Connect engine signals
        self._engine.on_session_change = self._on_session_change

    def show(self):
        """Show the tray icon."""
        self._tray.show()
        logger.info("Tray icon shown")

    def hide(self):
        """Hide the tray icon."""
        self._tray.hide()

    def _update_status(self):
        """Update tray tooltip with current timer status."""
        if not self._engine.running:
            self._tray.setToolTip("PomoCat — Idle")
        else:
            minutes = int(self._engine.remaining // 60)
            seconds = int(self._engine.remaining % 60)
            session_name = self._engine.session.name.replace("_", " ").title()
            self._tray.setToolTip(f"PomoCat — {session_name}: {minutes:02d}:{seconds:02d}")

    def _on_session_change(self, session: SessionType):
        """Update menu when session changes."""
        labels = {
            SessionType.IDLE: "⏸ Idle",
            SessionType.WORK: "🎯 Focus",
            SessionType.SHORT_BREAK: "☕ Short Break",
            SessionType.LONG_BREAK: "🌿 Long Break",
        }
        self._action_status.setText(labels.get(session, "Unknown"))

        is_running = self._engine.running or self._engine.paused
        self._action_start.setEnabled(not is_running)
        self._action_pause.setEnabled(is_running)

    def _on_start(self):
        self._engine.start()
        self._action_start.setEnabled(False)
        self._action_pause.setEnabled(True)

    def _on_pause(self):
        if self._engine.paused:
            self._engine.start()
            self._action_pause.setText("⏸ Pause")
        else:
            self._engine.pause()
            self._action_pause.setText("▶ Resume")

    def _on_skip(self):
        self._engine.skip()

    def _on_show(self):
        if self._parent:
            self._parent.show()
            self._parent.raise_()

    def _on_hide(self):
        if self._parent:
            self._parent.hide()

    def _on_quit(self):
        QApplication.quit()

    def show_notification(self, title: str, message: str):
        """Show a tray notification."""
        if self._tray.supportsMessages():
            self._tray.showMessage(title, message, QSystemTrayIcon.MessageIcon.Information, 5000)
