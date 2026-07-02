"""Background removal for cat images using rembg with PIL fallback.

rembg is optional. On Python 3.14+, Numba incompatibility causes a noisy
error — the PIL fallback handles this gracefully.
"""

import contextlib
import logging
import os
from typing import Optional

from PIL import Image, ImageFilter

logger = logging.getLogger(__name__)


class BackgroundRemover:
    """Remove background from cat images.

    Primary: rembg (AI-based, uses u2net model)
    Fallback: PIL-based edge detection + threshold
    """

    def __init__(self, enabled: bool = True):
        self._enabled = enabled
        self._rembg_available = self._check_rembg()

    @staticmethod
    def _check_rembg() -> bool:
        """Check if rembg is importable without triggering noisy errors."""
        try:
            with open(os.devnull, "w") as devnull:
                with contextlib.redirect_stderr(devnull):
                    import rembg  # noqa
            return True
        except Exception:
            return False

    def process(self, image: Image.Image) -> Image.Image:
        """Remove background from image. Returns RGBA image."""
        if not self._enabled:
            if image.mode != "RGBA":
                image = image.convert("RGBA")
            return image

        img = image.convert("RGBA")

        # Try rembg first (silent check)
        if self._rembg_available:
            try:
                return self._rembg_remove(img)
            except Exception as e:
                logger.debug("rembg failed, using PIL fallback: %s", e)
        else:
            logger.debug("rembg not available, using PIL fallback")

        # PIL fallback
        try:
            return self._pil_fallback(img)
        except Exception as e:
            logger.error("PIL background removal also failed: %s", e)
            return img

    def _rembg_remove(self, image: Image.Image) -> Image.Image:
        """Remove background with rembg. Caller must check _rembg_available."""
        import rembg
        result = rembg.remove(image)
        if result.mode != "RGBA":
            result = result.convert("RGBA")
        return result

    def _pil_fallback(self, image: Image.Image) -> Image.Image:
        """Basic background removal using PIL edge detection.

        Uses a simple heuristic: assumes the background is the most
        common color along the image edges, then creates an alpha mask.
        """
        img = image.convert("RGBA")
        pixels = img.load()
        width, height = img.size

        # Sample edge pixels to determine background color
        edge_colors = []
        sample_step = max(1, min(width, height) // 50)

        for x in range(0, width, sample_step):
            for y in [0, height - 1]:
                if x < width and y < height:
                    edge_colors.append(pixels[x, y][:3])

        for y in range(0, height, sample_step):
            for x in [0, width - 1]:
                if x < width and y < height:
                    edge_colors.append(pixels[x, y][:3])

        if not edge_colors:
            return img

        # Average edge color
        avg_color = tuple(
            sum(c[i] for c in edge_colors) // len(edge_colors)
            for i in range(3)
        )

        # Create mask: pixels close to edge color become transparent
        threshold = 60
        mask = Image.new("L", (width, height), 255)
        mask_pixels = mask.load()

        for y in range(height):
            for x in range(width):
                r, g, b, a = pixels[x, y]
                # Distance to average edge color
                dist = (
                    (r - avg_color[0]) ** 2
                    + (g - avg_color[1]) ** 2
                    + (b - avg_color[2]) ** 2
                ) ** 0.5

                if dist < threshold:
                    # Make transparent based on distance
                    alpha = max(0, int((dist / threshold) * 255))
                    mask_pixels[x, y] = alpha

        # Smooth mask
        mask = mask.filter(ImageFilter.GaussianBlur(radius=3))

        result = Image.new("RGBA", (width, height), (0, 0, 0, 0))
        result.paste(img, mask=mask)
        return result
