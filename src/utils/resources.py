"""Resource paths and constants."""

from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent
ASSETS_DIR = PROJECT_ROOT / "assets"
ICONS_DIR = ASSETS_DIR / "icons"
SOUNDS_DIR = ASSETS_DIR / "sounds"
CONFIG_DIR = PROJECT_ROOT / "config"
CACHE_DIR = PROJECT_ROOT / ".cache"
CAT_CACHE_DIR = CACHE_DIR / "cats"
SETTINGS_FILE = CONFIG_DIR / "settings.json"

DEFAULT_CAT_PLACEHOLDER = None  # Will be generated via PIL if needed

# Ensure directories exist
for d in [ASSETS_DIR, ICONS_DIR, SOUNDS_DIR, CONFIG_DIR, CACHE_DIR, CAT_CACHE_DIR]:
    d.mkdir(parents=True, exist_ok=True)
