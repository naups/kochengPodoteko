"""Main overlay compositing widget — combines cat + timer + controls.

Drawing order (z-index from back to front):
  1. PaintEvent: dark semi-transparent background
  2. PaintEvent: cat image (centered, scaled)
  3. Child widgets: timer display (bottom-right)
  4. Child widgets: control buttons (bottom-center, shown on timer click)
"""

import logging
from typing import Optional

from PyQt6.QtCore import Qt, QTimer, QRectF, QSize
from PyQt6.QtGui import QPixmap, QPainter, QColor, QBrush, QPen, QImage
from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QPushButton,
)
from PIL import Image as PILImage

from ..timer.engine import PomodoroEngine, SessionType
from ..timer.display import TimerDisplay
from ..cats.fetcher import CatFetcher
from ..cats.remover import BackgroundRemover
from ..cats.cache import CatCache
from ..config.schema import AppSettings, CatConfig, DisplayConfig

logger = logging.getLogger(__name__)


class PomoCatWidget(QWidget):
    """Main widget compositing cat display, timer overlay, and control buttons."""

    def __init__(self, settings: AppSettings, parent: QWidget = None):
        super().__init__(parent)
        self._settings = settings
        self._drag_pos = None
        self._cat_pixmap: Optional[QPixmap] = None
        self._cat_opacity: float = 1.0

        # Initialize modules
        self._engine = PomodoroEngine(
            work_duration=settings.timer.work_duration,
            short_break_duration=settings.timer.short_break_duration,
            long_break_duration=settings.timer.long_break_duration,
            long_break_interval=settings.timer.long_break_interval,
            auto_start_breaks=settings.timer.auto_start_breaks,
            auto_start_work=settings.timer.auto_start_work,
        )

        self._fetcher = CatFetcher(settings.cat)
        self._remover = BackgroundRemover(settings.cat.remove_background)
        self._cache = CatCache(max_size=settings.cat.cache_size)

        self._setup_ui()

        # Pre-fetch cats
        if settings.cat.fetch_on_start:
            QTimer.singleShot(500, self._initial_cat_fetch)

    def _setup_ui(self):
        """Build the UI layout."""
        self.setWindowTitle("PomoCat")
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setAttribute(Qt.WidgetAttribute.WA_OpaquePaintEvent, False)

        # Timer display (overlay bottom-right) — child widget, paints on top
        self._timer_display = TimerDisplay(self._engine, self._settings.display, self)
        self._timer_display.clicked.connect(self._on_timer_clicked)

        # Control buttons — child widget, paints on top
        self._controls_widget = QWidget(self)
        self._controls_widget.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self._controls_widget.setVisible(False)

        self._btn_start = QPushButton("▶ Start")
        self._btn_pause = QPushButton("⏸ Pause")
        self._btn_skip = QPushButton("⏭ Skip")
        self._btn_next_cat = QPushButton("🐱 Next")

        control_style = """
            QPushButton {
                background: rgba(30, 30, 40, 180);
                color: white;
                border: 1px solid rgba(255,255,255,80);
                border-radius: 8px;
                padding: 6px 14px;
                font-size: 12px;
                font-weight: bold;
            }
            QPushButton:hover {
                background: rgba(60, 60, 80, 200);
                border-color: rgba(255,255,255,150);
            }
        """
        for btn in [self._btn_start, self._btn_pause, self._btn_skip, self._btn_next_cat]:
            btn.setStyleSheet(control_style)
            btn.setCursor(Qt.CursorShape.PointingHandCursor)

        self._btn_start.clicked.connect(self._on_start)
        self._btn_pause.clicked.connect(self._on_pause)
        self._btn_skip.clicked.connect(self._on_skip)
        self._btn_next_cat.clicked.connect(self._fetch_next_cat)

        controls_layout = QHBoxLayout()
        controls_layout.setSpacing(6)
        controls_layout.addWidget(self._btn_start)
        controls_layout.addWidget(self._btn_pause)
        controls_layout.addWidget(self._btn_skip)
        controls_layout.addWidget(self._btn_next_cat)
        controls_layout.addStretch()
        self._controls_widget.setLayout(controls_layout)

        # Main layout — only controls are in the layout; timer/cat are manual
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addStretch()
        layout.addWidget(self._controls_widget, alignment=Qt.AlignmentFlag.AlignBottom)
        self.setLayout(layout)

    def resizeEvent(self, event):
        """Position child widgets on resize."""
        super().resizeEvent(event)
        tw, th = 220, 90
        self._timer_display.setGeometry(
            self.width() - tw - 12,
            self.height() - th - 12,
            tw,
            th,
        )
        cw, ch = 460, 40
        self._controls_widget.setGeometry(
            (self.width() - cw) // 2,
            self.height() - ch - 110,
            cw,
            ch,
        )

    def paintEvent(self, event):
        """Draw background → cat image — child widgets (timer, controls) paint on top."""
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)

        # 1. Semi-transparent dark rounded background
        painter.setBrush(QBrush(QColor(12, 12, 22, 200)))
        painter.setPen(QPen(QColor(255, 255, 255, 25), 1))
        painter.drawRoundedRect(self.rect().adjusted(1, 1, -1, -1), 16, 16)

        # 2. Cat image (behind timer/controls)
        if self._cat_pixmap and self._settings.display.show_cat:
            painter.setOpacity(self._cat_opacity)
            scaled = self._cat_pixmap.scaled(
                QSize(self.width(), self.height()),
                Qt.AspectRatioMode.KeepAspectRatio,
                Qt.TransformationMode.SmoothTransformation,
            )
            x = (self.width() - scaled.width()) // 2
            y = (self.height() - scaled.height()) // 2
            painter.drawPixmap(x, y, scaled)

    # --- Cat image management ---

    def _initial_cat_fetch(self):
        """Fetch the first cat image on startup."""
        self._fetch_next_cat()

    def _fetch_next_cat(self):
        """Fetch, process and display a new cat image."""
        try:
            images = self._fetcher.fetch(1)
            if images:
                cat_img = images[0]
                cat_img = self._remover.process(cat_img)
                self._set_cat_pixmap(cat_img)
                logger.info("New cat displayed")
        except Exception as e:
            logger.error("Failed to fetch cat: %s", e)

    def _set_cat_pixmap(self, pil_image: PILImage.Image) -> None:
        """Convert PIL Image to QPixmap and store it. Triggers repaint."""
        if pil_image is None:
            return
        if pil_image.mode != "RGBA":
            pil_image = pil_image.convert("RGBA")

        # Chonky stretch
        cfg = self._settings.cat
        if cfg.chonky_mode and cfg.chonky_stretch != 1.0:
            ow, oh = pil_image.size
            nw = int(ow * cfg.chonky_stretch)
            pil_image = pil_image.resize((nw, oh), PILImage.LANCZOS)

        data = pil_image.tobytes("raw", "RGBA")
        qimage = QImage(data, pil_image.width, pil_image.height, QImage.Format.Format_RGBA8888)
        self._cat_pixmap = QPixmap.fromImage(qimage)
        self.update()

    # --- Timer controls ---

    def _on_start(self):
        if self._engine.running:
            return
        self._engine.start()
        self._btn_start.setText("⏸ Pause")
        self._btn_start.setEnabled(False)
        self._btn_pause.setEnabled(True)

    def _on_pause(self):
        if self._engine.paused:
            self._engine.start()
            self._btn_pause.setText("⏸ Pause")
        else:
            self._engine.pause()
            self._btn_pause.setText("▶ Resume")

    def _on_skip(self):
        self._engine.skip()

    def _on_timer_clicked(self):
        """Toggle control buttons visibility on timer click."""
        self._controls_widget.setVisible(not self._controls_widget.isVisible())

    # --- Window dragging (only on background, not on child widgets) ---

    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            child = self.childAt(event.position().toPoint())
            if child in (self._timer_display, self._controls_widget):
                return
            self._drag_pos = event.globalPosition().toPoint()
            event.accept()

    def mouseMoveEvent(self, event):
        if event.buttons() == Qt.MouseButton.LeftButton and self._drag_pos:
            delta = event.globalPosition().toPoint() - self._drag_pos
            self.window().move(self.window().pos() + delta)
            self._drag_pos = event.globalPosition().toPoint()
            event.accept()

    def mouseReleaseEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            self._drag_pos = None
            event.accept()

    # --- Properties & settings ---

    @property
    def engine(self) -> PomodoroEngine:
        return self._engine

    @property
    def timer_display(self) -> TimerDisplay:
        return self._timer_display

    def update_settings(self, settings: AppSettings):
        """Apply new settings at runtime."""
        self._settings = settings
        self._engine.reset_with_config(
            work_duration=settings.timer.work_duration,
            short_break_duration=settings.timer.short_break_duration,
            long_break_duration=settings.timer.long_break_duration,
            long_break_interval=settings.timer.long_break_interval,
            auto_start_breaks=settings.timer.auto_start_breaks,
            auto_start_work=settings.timer.auto_start_work,
        )
        self._timer_display.update_config(settings.display)
        self.update()
