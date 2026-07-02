"""Timer display widget — shows MM:SS overlay in bottom-right corner."""

import logging
from PyQt6.QtCore import Qt, QTimer, pyqtSignal
from PyQt6.QtGui import QFont, QPainter, QColor, QPen, QBrush
from PyQt6.QtWidgets import QWidget, QVBoxLayout, QLabel

from .engine import PomodoroEngine, SessionType
from ..config.schema import DisplayConfig, TimerConfig

logger = logging.getLogger(__name__)

# Color scheme per session type
SESSION_COLORS = {
    SessionType.IDLE: QColor(180, 180, 180, 160),
    SessionType.WORK: QColor(220, 80, 80, 180),
    SessionType.SHORT_BREAK: QColor(80, 200, 120, 180),
    SessionType.LONG_BREAK: QColor(70, 150, 220, 180),
}

SESSION_LABELS = {
    SessionType.IDLE: "⏸ Idle",
    SessionType.WORK: "🎯 Focus",
    SessionType.SHORT_BREAK: "☕ Short Break",
    SessionType.LONG_BREAK: "🌿 Long Break",
}


class TimerDisplay(QWidget):
    """Floating timer display widget showing MM:SS and session info."""

    clicked = pyqtSignal()

    def __init__(self, engine: PomodoroEngine, display_cfg: DisplayConfig, parent=None):
        super().__init__(parent)
        self._engine = engine
        self._cfg = display_cfg
        self._current_color = SESSION_COLORS[SessionType.IDLE]

        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, False)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setFixedSize(220, 90)

        # Timer label (MM:SS)
        self._time_label = QLabel("25:00", self)
        self._time_label.setAlignment(Qt.AlignmentFlag.AlignCenter)

        # Session label (e.g., "🎯 Focus")
        self._session_label = QLabel("⏸ Idle", self)
        self._session_label.setAlignment(Qt.AlignmentFlag.AlignCenter)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(12, 8, 12, 8)
        layout.setSpacing(0)
        layout.addWidget(self._session_label)
        layout.addWidget(self._time_label)
        self.setLayout(layout)

        self._apply_styles()

        # Connect engine signals
        self._engine.on_tick = self._on_tick
        self._engine.on_session_change = self._on_session_change

        # Internal tick timer
        self._tick_timer = QTimer(self)
        self._tick_timer.timeout.connect(self._tick)
        self._tick_timer.start(self._engine.tick_interval_ms)
        self._tick()

    def _apply_styles(self):
        """Apply current font and color settings."""
        time_font = QFont("Segoe UI, Arial, sans-serif", self._cfg.timer_font_size, QFont.Weight.Bold)
        self._time_label.setFont(time_font)
        self._time_label.setStyleSheet("color: white;")

        session_font = QFont("Segoe UI, Arial, sans-serif", 11, QFont.Weight.Medium)
        self._session_label.setFont(session_font)
        self._session_label.setStyleSheet("color: rgba(255, 255, 255, 200);")

        self._session_label.setVisible(self._cfg.show_session_label)

    def _on_tick(self, remaining: float, session: SessionType):
        """Called on each engine tick."""
        minutes = int(remaining // 60)
        seconds = int(remaining % 60)
        self._time_label.setText(f"{minutes:02d}:{seconds:02d}")
        self._current_color = SESSION_COLORS.get(session, SESSION_COLORS[SessionType.IDLE])
        self.update()

    def _on_session_change(self, session: SessionType):
        """Called when session changes."""
        self._session_label.setText(SESSION_LABELS.get(session, "Unknown"))
        self._current_color = SESSION_COLORS.get(session, SESSION_COLORS[SessionType.IDLE])
        self.update()

    def _tick(self):
        """Internal tick — drives the engine."""
        self._engine.tick()

    def paintEvent(self, event):
        """Draw rounded background behind timer."""
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)

        # Semi-transparent rounded rect background
        color = QColor(self._current_color)
        color.setAlpha(self._cfg.timer_opacity)
        painter.setBrush(QBrush(color))
        painter.setPen(QPen(QColor(255, 255, 255, 60), 1))
        painter.drawRoundedRect(self.rect().adjusted(1, 1, -1, -1), 12, 12)

    def mousePressEvent(self, event):
        """Handle click on timer."""
        if event.button() == Qt.MouseButton.LeftButton:
            self.clicked.emit()
        super().mousePressEvent(event)

    def update_config(self, cfg: DisplayConfig):
        """Update display configuration dynamically."""
        self._cfg = cfg
        self._apply_styles()
        self.update()
