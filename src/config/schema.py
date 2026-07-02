"""Configuration schema using Pydantic for validation."""

from pathlib import Path
from typing import Optional
from pydantic import BaseModel, Field, field_validator


class WindowConfig(BaseModel):
    """Window appearance and behavior settings."""
    width: int = Field(default=400, ge=200, le=2000)
    height: int = Field(default=500, ge=300, le=3000)
    opacity: float = Field(default=0.95, ge=0.1, le=1.0)
    always_on_top: bool = True
    click_through: bool = False
    position: str = Field(default="center", pattern="^(center|top_left|top_right|bottom_left|bottom_right)$")


class TimerConfig(BaseModel):
    """Pomodoro timer duration and behavior settings."""
    work_duration: int = Field(default=25, ge=1, le=180)
    short_break_duration: int = Field(default=5, ge=1, le=60)
    long_break_duration: int = Field(default=15, ge=1, le=120)
    long_break_interval: int = Field(default=4, ge=1, le=20)
    auto_start_breaks: bool = True
    auto_start_work: bool = False
    tick_interval_ms: int = Field(default=1000, ge=100, le=10000)


class CatConfig(BaseModel):
    """Cat image source and processing settings."""
    api_url: str = Field(default="https://api.thecatapi.com/v1/images/search")
    api_key: str = ""
    fetch_on_start: bool = True
    pre_fetch_count: int = Field(default=2, ge=0, le=20)
    cache_size: int = Field(default=10, ge=1, le=100)
    remove_background: bool = True
    fallback_to_local: bool = True
    fit_style: str = Field(default="contain", pattern="^(contain|cover|fill)$")
    chonky_mode: bool = Field(default=True, description="Prefer chunky/fat cats with chonkiness emphasis")
    chonky_stretch: float = Field(default=1.15, ge=1.0, le=1.5, description="Horizontal stretch factor for extra chonk")


class DisplayConfig(BaseModel):
    """Display settings for timer and cat."""
    timer_font_size: int = Field(default=24, ge=12, le=120)
    timer_opacity: int = Field(default=180, ge=0, le=255)
    show_session_label: bool = True
    show_cat: bool = True
    cat_animation: str = Field(default="fade", pattern="^(fade|none)$")
    animation_duration_ms: int = Field(default=500, ge=0, le=5000)


class NotificationConfig(BaseModel):
    """Notification settings."""
    sound_enabled: bool = True
    sound_file: str = ""
    tray_notifications: bool = True


class AppSettings(BaseModel):
    """Root settings model for PomoCat."""
    window: WindowConfig = Field(default_factory=WindowConfig)
    timer: TimerConfig = Field(default_factory=TimerConfig)
    cat: CatConfig = Field(default_factory=CatConfig)
    display: DisplayConfig = Field(default_factory=DisplayConfig)
    notifications: NotificationConfig = Field(default_factory=NotificationConfig)

    @field_validator("window")
    @classmethod
    def validate_position(cls, v: WindowConfig) -> WindowConfig:
        valid_positions = {"center", "top_left", "top_right", "bottom_left", "bottom_right"}
        if v.position not in valid_positions:
            raise ValueError(f"Invalid position: {v.position}. Must be one of {valid_positions}")
        return v


DEFAULT_SETTINGS = AppSettings()
