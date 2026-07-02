"""LRU cache for cat images with disk persistence."""

import hashlib
import json
import logging
import os
import threading
from collections import OrderedDict
from pathlib import Path
from typing import Optional, List
from PIL import Image

from ..utils.resources import CAT_CACHE_DIR

logger = logging.getLogger(__name__)


class CatCache:
    """Thread-safe LRU cache for cat images with disk persistence.

    Maintains up to `max_size` images on disk.
    Evicts least recently used when full.
    """

    def __init__(self, max_size: int = 10, cache_dir: Optional[Path] = None):
        self._max_size = max_size
        self._cache_dir = cache_dir or CAT_CACHE_DIR
        self._cache_dir.mkdir(parents=True, exist_ok=True)
        self._lock = threading.Lock()
        self._index_path = self._cache_dir / "index.json"
        self._index: OrderedDict[str, str] = OrderedDict()  # url_hash -> filename
        self._load_index()

    def _load_index(self) -> None:
        """Load cache index from disk."""
        if self._index_path.exists():
            try:
                with open(self._index_path, "r", encoding="utf-8") as f:
                    data = json.load(f)
                self._index = OrderedDict(data)
                logger.debug("Cache index loaded: %d entries", len(self._index))
            except Exception as e:
                logger.warning("Failed to load cache index: %s", e)
                self._index = OrderedDict()

    def _save_index(self) -> None:
        """Save cache index to disk."""
        try:
            with open(self._index_path, "w", encoding="utf-8") as f:
                json.dump(list(self._index.items()), f)
        except Exception as e:
            logger.warning("Failed to save cache index: %s", e)

    def _hash_url(self, url: str) -> str:
        """Create hash key for URL."""
        return hashlib.md5(url.encode()).hexdigest()

    def get(self, url: str) -> Optional[Image.Image]:
        """Get cached image by URL. Returns None if not cached."""
        key = self._hash_url(url)
        with self._lock:
            if key not in self._index:
                return None

            # Move to end (most recently used)
            filename = self._index.pop(key)
            self._index[key] = filename
            self._save_index()

            filepath = self._cache_dir / filename
            if filepath.exists():
                try:
                    return Image.open(filepath).convert("RGBA")
                except Exception as e:
                    logger.warning("Failed to load cached image: %s", e)
                    return None

            # File missing, remove from index
            del self._index[key]
            self._save_index()
            return None

    def put(self, url: str, image: Image.Image) -> str:
        """Cache an image. Returns the cache key."""
        key = self._hash_url(url)
        filename = f"{key}.png"
        filepath = self._cache_dir / filename

        with self._lock:
            # Evict if needed
            while len(self._index) >= self._max_size:
                old_key, old_filename = self._index.popitem(last=False)
                old_path = self._cache_dir / old_filename
                try:
                    if old_path.exists():
                        old_path.unlink()
                except OSError as e:
                    logger.warning("Failed to remove old cache: %s", e)

            # Save image
            try:
                image.save(filepath, "PNG")
            except Exception as e:
                logger.error("Failed to cache image: %s", e)
                return key

            # Update index
            if key in self._index:
                self._index.move_to_end(key)
            else:
                self._index[key] = filename

            self._save_index()
            logger.debug("Cached: %s -> %s", url, filename)

        return key

    def get_all_cached(self) -> List[Path]:
        """Get list of all cached image file paths."""
        with self._lock:
            return [
                self._cache_dir / fname
                for fname in self._index.values()
                if (self._cache_dir / fname).exists()
            ]

    def clear(self) -> None:
        """Clear all cached images."""
        with self._lock:
            for filename in self._index.values():
                filepath = self._cache_dir / filename
                try:
                    if filepath.exists():
                        filepath.unlink()
                except OSError:
                    pass
            self._index.clear()
            self._save_index()
            logger.info("Cache cleared")

    @property
    def size(self) -> int:
        """Current number of cached images."""
        with self._lock:
            return len(self._index)
