"""Cat image display widget — shows cat with scaling and fade animation."""

import logging
from typing import Optional
from PyQt6.QtCore import Qt, QPropertyAnimation, QPoint, QEasingCurve, pyqtSignal, pyqtProperty, QSize
from PyQt6.QtGui import QPixmap, QPainter, QImage
from PyQt6.QtWidgets import QWidget
from PIL import Image as PILImage

from ..config.schema import CatConfig, DisplayConfig

logger = logging.getLogger(__name__)


class CatDisplay(QWidget):
    """Widget to display a cat image centered, scaled, with optional fade animation."""

    cat_changed = pyqtSignal()

    def __init__(self, cat_cfg: CatConfig, display_cfg: DisplayConfig, parent=None):
        super().__init__(parent)
        self._cat_cfg = cat_cfg
        self._display_cfg = display_cfg
        self._pixmap: Optional[QPixmap] = None
        self._opacity: float = 1.0
        self._fade_animation: Optional[QPropertyAnimation] = None

        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setAttribute(Qt.WidgetAttribute.WA_OpaquePaintEvent, False)

    def set_cat_image(self, pil_image: PILImage.Image) -> None:
        """Set the cat image from a PIL Image. Applies chonky stretch if configured."""
        if pil_image is None:
            return

        if pil_image.mode != "RGBA":
            pil_image = pil_image.convert("RGBA")

        # Apply chonky horizontal stretch when chonky mode is on
        if self._cat_cfg.chonky_mode and self._cat_cfg.chonky_stretch != 1.0:
            orig_w, orig_h = pil_image.size
            new_w = int(orig_w * self._cat_cfg.chonky_stretch)
            pil_image = pil_image.resize((new_w, orig_h), PILImage.LANCZOS)
            logger.debug("Chonky stretched: %dx%d -> %dx%d", orig_w, orig_h, new_w, orig_h)

        data = pil_image.tobytes("raw", "RGBA")
        qimage = QImage(data, pil_image.width, pil_image.height, QImage.Format.Format_RGBA8888)
        self._pixmap = QPixmap.fromImage(qimage)

        if self._display_cfg.cat_animation == "fade" and self._display_cfg.animation_duration_ms > 0:
            self._fade_in()
        else:
            self._opacity = 1.0
            self.update()

        self.cat_changed.emit()

    def _fade_in(self) -> None:
        """Animate fade-in for new cat image."""
        if self._fade_animation:
            self._fade_animation.stop()

        self._opacity = 0.0
        self._fade_animation = QPropertyAnimation(self, b"opacity")
        self._fade_animation.setDuration(self._display_cfg.animation_duration_ms)
        self._fade_animation.setStartValue(0.0)
        self._fade_animation.setEndValue(1.0)
        self._fade_animation.setEasingCurve(QEasingCurve.Type.OutCubic)
        self._fade_animation.start()

    def paintEvent(self, event) -> None:
        """Draw the cat image centered and scaled."""
        if not self._pixmap or not self._display_cfg.show_cat:
            return

        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)

        painter.setOpacity(self._opacity)

        # Scale to fit widget while maintaining aspect ratio
        scaled = self._pixmap.scaled(
            self.size(),
            Qt.AspectRatioMode.KeepAspectRatio,
            Qt.TransformationMode.SmoothTransformation,
        )

        # Center
        x = (self.width() - scaled.width()) // 2
        y = (self.height() - scaled.height()) // 2
        painter.drawPixmap(x, y, scaled)

    def get_opacity(self) -> float:
        return self._opacity

    def set_opacity(self, value: float) -> None:
        self._opacity = max(0.0, min(1.0, value))
        self.update()

    opacity = pyqtProperty(float, get_opacity, set_opacity)

    def update_config(self, cat_cfg: Optional[CatConfig] = None, display_cfg: Optional[DisplayConfig] = None) -> None:
        """Update configuration dynamically."""
        if cat_cfg:
            self._cat_cfg = cat_cfg
        if display_cfg:
            self._display_cfg = display_cfg
        self.update()
