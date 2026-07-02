"""Cat image fetcher from The Cat API with fallback support.

Supports chonky mode — prefers larger/heavier cat breeds when enabled.
Chonky fetch strategy:
  1. Request cats with breed data (has_breeds=1)
  2. Parse breed weight from metric string (e.g. "3.5 - 7 kg")
  3. Score each result by average weight
  4. Heavier cats are ranked higher when chonky_mode is True
"""

import io
import logging
import random
import re
from pathlib import Path
from typing import Optional, List, Tuple

import requests
from PIL import Image

from ..config.schema import CatConfig
from ..utils.resources import CAT_CACHE_DIR

logger = logging.getLogger(__name__)

# Heuristic: these breed names or keywords suggest larger/heavier cats
_CHONKY_BREEDS = {
    "british", "chartreux", "persian", "ragdoll", "maine coon",
    "norwegian", "siberian", "birman", "exotic", "scottish fold",
    "american bobtail", "selkirk rex", "cymric", "manx",
}


def _parse_weight_metric(weight_str: str) -> float:
    """Parse metric weight range like '3.5 - 7 kg' and return average in kg."""
    if not weight_str:
        return 3.0
    numbers = re.findall(r"[\d.]+", weight_str)
    if len(numbers) >= 2:
        return (float(numbers[0]) + float(numbers[1])) / 2
    if numbers:
        return float(numbers[0])
    return 3.0


class CatFetcher:
    """Fetches cat images from internet APIs with fallback strategy.

    Fetch chain:
        1. The Cat API (api.thecatapi.com)
        2. PlaceKitten (placekitten.com) — fallback
        3. Local generated placeholder — last resort
    """

    def __init__(self, config: CatConfig):
        self._config = config
        self._session = requests.Session()
        self._session.headers.update({
            "User-Agent": "PomoCat/1.0",
        })
        if config.api_key:
            self._session.headers.update({"x-api-key": config.api_key})

    def fetch(self, count: int = 1) -> List[Image.Image]:
        """Fetch cat images. Returns list of PIL Image objects."""
        images = []
        errors = []

        # Strategy 1: The Cat API
        try:
            images = self._fetch_from_api(count)
            if images:
                logger.info("Fetched %d cat(s) from API", len(images))
                return images
        except Exception as e:
            errors.append(f"API: {e}")
            logger.warning("Cat API fetch failed: %s", e)

        # Strategy 2: PlaceKitten fallback
        try:
            images = self._fetch_from_placekitten(count)
            if images:
                logger.info("Fetched %d cat(s) from PlaceKitten fallback", len(images))
                return images
        except Exception as e:
            errors.append(f"PlaceKitten: {e}")
            logger.warning("PlaceKitten fallback failed: %s", e)

        # Strategy 3: Generate placeholder
        logger.warning("All cat sources failed, generating placeholder: %s", "; ".join(errors))
        return [self._generate_placeholder() for _ in range(count)]

    def _fetch_from_api(self, count: int) -> List[Image.Image]:
        """Fetch from The Cat API with optional chonky breed preference."""
        if not self._config.api_url:
            return []

        limit = min(count * 5, 20)  # Fetch extra for chonky ranking

        params = {"limit": limit, "size": "full"}
        if self._config.chonky_mode:
            params["has_breeds"] = "1"  # Get breed data for weight filtering

        resp = self._session.get(
            self._config.api_url,
            params=params,
            timeout=10,
        )
        resp.raise_for_status()
        data = resp.json()

        if isinstance(data, dict):
            data = [data]

        if not isinstance(data, list) or not data:
            logger.warning("No cat data found in API response")
            return []

        if self._config.chonky_mode:
            # Score cats by chonkiness and take top N
            scored: List[Tuple[float, dict]] = []
            for item in data:
                if not item.get("url"):
                    continue
                score = self._score_chonkiness(item)
                scored.append((score, item))

            scored.sort(key=lambda x: x[0], reverse=True)
            logger.info("Chonky mode: scored %d cats, top score: %.1f", len(scored), scored[0][0] if scored else 0)
            urls = [item["url"] for _, item in scored[:count]]
        else:
            urls = [item.get("url") for item in data if item.get("url")]

        if not urls:
            logger.warning("No cat URLs found in API response")
            return []

        return self._download_images(urls[:count])

    def _score_chonkiness(self, item: dict) -> float:
        """Score a cat image by chonkiness (higher = more chonky)."""
        score = 3.0  # Baseline

        breeds = item.get("breeds", [])
        if breeds:
            breed = breeds[0] if isinstance(breeds, list) else breeds
            if isinstance(breed, dict):
                # Weight score (metric: avg kg)
                weight = breed.get("weight", {})
                if isinstance(weight, dict):
                    avg_kg = _parse_weight_metric(weight.get("metric", ""))
                    score += avg_kg * 1.5  # Heavier = more chonky

                # Breed name boost
                name = (breed.get("name", "") or "").lower()
                for keyword in _CHONKY_BREEDS:
                    if keyword in name:
                        score += 5.0
                        break

                # Description hints
                desc = (breed.get("description", "") or "").lower()
                for word in ["large", "heavy", "muscular", "substantial", "big"]:
                    if word in desc:
                        score += 2.0
                        break

        # Image aspect ratio: wider = more chonky potential
        width = item.get("width", 400)
        height = item.get("height", 500)
        if height > 0:
            aspect_ratio = width / height
            if aspect_ratio > 1.0:
                score += aspect_ratio * 2.0

        return score

    def _fetch_from_placekitten(self, count: int) -> List[Image.Image]:
        """Fetch from PlaceKitten fallback."""
        urls = []
        for _ in range(count):
            w = random.randint(300, 500)
            h = random.randint(400, 600)
            urls.append(f"https://placekitten.com/{w}/{h}")
        return self._download_images(urls)

    def _download_images(self, urls: List[str]) -> List[Image.Image]:
        """Download images from URLs."""
        images = []
        for url in urls:
            try:
                resp = self._session.get(url, timeout=15)
                resp.raise_for_status()
                img = Image.open(io.BytesIO(resp.content)).convert("RGBA")
                images.append(img)
            except Exception as e:
                logger.warning("Failed to download %s: %s", url, e)
        return images

    def _generate_placeholder(self) -> Image.Image:
        """Generate a cute cat placeholder image. Extra chonky if enabled."""
        base_w, base_h = 400, 500
        stretch = self._config.chonky_stretch if self._config.chonky_mode else 1.0
        w = int(base_w * stretch)
        size = (w, base_h)
        img = Image.new("RGBA", size, (255, 255, 255, 0))

        from PIL import ImageDraw
        draw = ImageDraw.Draw(img)

        sx = stretch  # horizontal scale factor
        cx = w // 2   # center x
        body_top, body_bot = 160, 480
        head_top, head_bot = 40, 260
        head_cx, head_cy = cx, (head_top + head_bot) // 2

        # Colors
        fur = (215, 175, 135, 255)
        fur_dark = (190, 150, 110, 255)
        fur_light = (235, 200, 165, 255)
        ear_inner = (250, 190, 170, 220)
        eye_color = (60, 60, 60, 255)
        eye_shine = (255, 255, 255, 220)
        nose_color = (245, 130, 130, 255)
        mouth_color = (170, 90, 90, 200)
        whisker = (160, 120, 90, 160)
        blush = (250, 180, 170, 120)

        # Body (sitting pose)
        body_w = 220 * sx
        draw.ellipse([
            cx - body_w // 2, body_top,
            cx + body_w // 2, body_bot
        ], fill=fur)

        # Front paws (two small ovals at bottom)
        paw_w, paw_h = 35 * sx, 28
        draw.ellipse([cx - 55 * sx, body_bot - 18, cx - 20 * sx, body_bot + 5], fill=fur_light)
        draw.ellipse([cx + 20 * sx, body_bot - 18, cx + 55 * sx, body_bot + 5], fill=fur_light)

        # Head — big round face
        head_w = 180 * sx
        head_h = 190
        draw.ellipse([
            cx - head_w // 2, head_top,
            cx + head_w // 2, head_bot
        ], fill=fur)

        # Chonky cheek fluff (extra circles on sides)
        if self._config.chonky_mode:
            for side in [-1, 1]:
                draw.ellipse([
                    cx + side * int(70 * sx) - 30, head_cy - 15,
                    cx + side * int(70 * sx) + 30, head_cy + 45
                ], fill=fur_light)

        # Ears
        for side in [-1, 1]:
            ex = cx + side * int(65 * sx)
            draw.polygon([
                (ex - 30, head_top + 15),
                (ex + side * 35 * sx, head_top - 20),
                (ex + 30, head_top + 15),
            ], fill=fur)
            draw.polygon([
                (ex - 20, head_top + 20),
                (ex + side * 25 * sx, head_top - 8),
                (ex + 20, head_top + 20),
            ], fill=ear_inner)

        # Eyes — big round anime-style
        eye_y = head_cy - 15
        eye_spacing = 55 * sx
        eye_r = 22 * sx
        for side in [-1, 1]:
            ex = cx + side * eye_spacing
            # White
            draw.ellipse([ex - eye_r, eye_y - eye_r, ex + eye_r, eye_y + eye_r], fill=(255, 255, 255, 255))
            # Iris
            draw.ellipse([ex - eye_r * 0.7, eye_y - eye_r * 0.6, ex + eye_r * 0.7, eye_y + eye_r * 0.8], fill=eye_color)
            # Pupil
            draw.ellipse([ex - eye_r * 0.35, eye_y - eye_r * 0.4, ex + eye_r * 0.35, eye_y + eye_r * 0.5], fill=(20, 20, 20, 255))
            # Eye shine (two highlights)
            draw.ellipse([ex - eye_r * 0.4, eye_y - eye_r * 0.5, ex - eye_r * 0.05, eye_y - eye_r * 0.1], fill=eye_shine)
            draw.ellipse([ex + eye_r * 0.15, eye_y - eye_r * 0.3, ex + eye_r * 0.45, eye_y - eye_r * 0.0], fill=(255, 255, 255, 150))

        # Nose (little pink heart-ish triangle)
        nose_w, nose_h = 12 * sx, 10
        draw.ellipse([
            cx - nose_w, head_cy + 12,
            cx + nose_w, head_cy + 12 + nose_h
        ], fill=nose_color)

        # Mouth (W shape)
        mx = cx
        my = head_cy + 25
        draw.line([(mx - 8 * sx, my), (mx - 3 * sx, my + 8), (mx, my + 4),
                   (mx + 3 * sx, my + 8), (mx + 8 * sx, my)], fill=mouth_color, width=2)

        # Blush circles
        for side in [-1, 1]:
            draw.ellipse([
                cx + side * int(60 * sx) - 18, head_cy + 8,
                cx + side * int(60 * sx) + 18, head_cy + 38
            ], fill=blush)

        # Whiskers
        for side in [-1, 1]:
            for dy in [-12, 0, 12]:
                y = head_cy + 28 + dy
                draw.line([
                    (cx + side * int(45 * sx), y),
                    (cx + side * int(115 * sx), y - 8)
                ], fill=whisker, width=2)

        return img

    def fetch_single(self) -> Optional[Image.Image]:
        """Fetch a single cat image."""
        images = self.fetch(1)
        return images[0] if images else None
