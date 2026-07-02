"""JSON settings loader with defaults and validation."""

import json
import logging
from pathlib import Path
from typing import Optional

from .schema import AppSettings, DEFAULT_SETTINGS
from ..utils.resources import SETTINGS_FILE

logger = logging.getLogger(__name__)


class SettingsLoader:
    """Loads, validates, and saves application settings from/to JSON."""

    def __init__(self, file_path: Optional[Path] = None):
        self.file_path = file_path or SETTINGS_FILE
        self._settings: AppSettings = DEFAULT_SETTINGS
        self._load()

    def _load(self) -> None:
        """Load settings from JSON file, falling back to defaults."""
        if not self.file_path.exists():
            logger.info("Settings file not found, creating with defaults: %s", self.file_path)
            self._settings = DEFAULT_SETTINGS
            self.save()
            return

        try:
            with open(self.file_path, "r", encoding="utf-8") as f:
                data = json.load(f)
            self._settings = AppSettings.model_validate(data)
            logger.info("Settings loaded successfully from %s", self.file_path)
        except (json.JSONDecodeError, ValueError) as e:
            logger.warning("Failed to load settings (using defaults): %s", e)
            self._settings = DEFAULT_SETTINGS

    def save(self) -> None:
        """Save current settings to JSON file."""
        try:
            self.file_path.parent.mkdir(parents=True, exist_ok=True)
            with open(self.file_path, "w", encoding="utf-8") as f:
                f.write(self._settings.model_dump_json(indent=2))
            logger.info("Settings saved to %s", self.file_path)
        except OSError as e:
            logger.error("Failed to save settings: %s", e)

    @property
    def settings(self) -> AppSettings:
        """Get current validated settings."""
        return self._settings

    def reload(self) -> AppSettings:
        """Reload settings from disk (hot-reload)."""
        self._load()
        return self._settings

    def update(self, **kwargs) -> AppSettings:
        """Update settings with partial dict and save."""
        current = self._settings.model_dump()
        self._deep_update(current, kwargs)
        self._settings = AppSettings.model_validate(current)
        self.save()
        return self._settings

    @staticmethod
    def _deep_update(base: dict, updates: dict) -> None:
        """Recursively update nested dict."""
        for key, value in updates.items():
            if key in base and isinstance(base[key], dict) and isinstance(value, dict):
                SettingsLoader._deep_update(base[key], value)
            else:
                base[key] = value
