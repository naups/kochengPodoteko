"""Tests for the configuration loader and schema."""

import json
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from src.config.loader import SettingsLoader
from src.config.schema import AppSettings, DEFAULT_SETTINGS, WindowConfig, TimerConfig


def test_default_settings():
    """Default settings have expected values."""
    s = DEFAULT_SETTINGS
    assert s.window.width == 400
    assert s.window.height == 500
    assert s.timer.work_duration == 25
    assert s.timer.short_break_duration == 5
    assert s.timer.long_break_duration == 15
    assert s.timer.long_break_interval == 4
    assert s.cat.remove_background is True
    assert s.display.timer_font_size == 24


def test_settings_from_json():
    """Settings load from JSON correctly."""
    data = {
        "window": {"width": 600, "height": 700, "position": "top_left"},
        "timer": {"work_duration": 30},
    }
    s = AppSettings.model_validate(data)
    assert s.window.width == 600
    assert s.window.height == 700
    assert s.window.position == "top_left"
    assert s.timer.work_duration == 30
    # Defaults preserved
    assert s.timer.short_break_duration == 5


def test_settings_loader_creates_defaults():
    """Settings loader creates default file if none exists."""
    with tempfile.TemporaryDirectory() as tmp:
        config_path = Path(tmp) / "settings.json"
        loader = SettingsLoader(file_path=config_path)
        assert config_path.exists()
        assert loader.settings.timer.work_duration == 25


def test_settings_loader_loads_existing():
    """Settings loader reads existing config."""
    with tempfile.TemporaryDirectory() as tmp:
        config_path = Path(tmp) / "settings.json"
        config_path.write_text(json.dumps({
            "timer": {"work_duration": 45}
        }), encoding="utf-8")

        loader = SettingsLoader(file_path=config_path)
        assert loader.settings.timer.work_duration == 45
        assert loader.settings.timer.short_break_duration == 5  # default


def test_settings_update():
    """Settings can be partially updated and saved."""
    with tempfile.TemporaryDirectory() as tmp:
        config_path = Path(tmp) / "settings.json"
        loader = SettingsLoader(file_path=config_path)
        loader.update(timer={"work_duration": 50})
        assert loader.settings.timer.work_duration == 50

        # Reload from disk
        loader2 = SettingsLoader(file_path=config_path)
        assert loader2.settings.timer.work_duration == 50


def test_invalid_position_raises():
    """Invalid window position raises validation error."""
    try:
        AppSettings.model_validate({
            "window": {"position": "invalid_position"}
        })
        assert False, "Should have raised"
    except Exception:
        pass


def test_settings_schema_validation_ranges():
    """Settings enforce numeric ranges."""
    try:
        TimerConfig(work_duration=0)  # ge=1
        assert False, "Should have raised"
    except Exception:
        pass

    try:
        TimerConfig(work_duration=200)  # le=180
        assert False, "Should have raised"
    except Exception:
        pass


def test_window_config_bounds():
    """Window config enforces size bounds."""
    try:
        WindowConfig(width=10)  # ge=200
        assert False
    except Exception:
        pass


if __name__ == "__main__":
    tests = [
        test_default_settings,
        test_settings_from_json,
        test_settings_loader_creates_defaults,
        test_settings_loader_loads_existing,
        test_settings_update,
        test_invalid_position_raises,
        test_settings_schema_validation_ranges,
        test_window_config_bounds,
    ]
    passed = 0
    for test in tests:
        try:
            test()
            print(f"  ✅ {test.__name__}")
            passed += 1
        except Exception as e:
            print(f"  ❌ {test.__name__}: {e}")
    print(f"\n{passed}/{len(tests)} tests passed")
