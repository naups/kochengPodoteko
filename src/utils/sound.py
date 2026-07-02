"""Sound notification module for PomoCat."""

import logging
from pathlib import Path
from typing import Optional

logger = logging.getLogger(__name__)


class SoundPlayer:
    """Plays notification sounds for session changes.

    Uses QSoundEffect if available, or falls back to platform beep.
    """

    def __init__(self, sound_file: Optional[str] = None):
        self._sound_file = sound_file
        self._enabled = True

    def play(self) -> None:
        """Play notification sound."""
        if not self._enabled:
            return

        if self._sound_file:
            path = Path(self._sound_file)
            if path.exists():
                try:
                    self._play_file(path)
                    return
                except Exception as e:
                    logger.warning("Failed to play sound file: %s", e)

        # Default: platform beep
        self._play_beep()

    def _play_file(self, path: Path) -> None:
        """Play a WAV file using QSound."""
        try:
            from PyQt6.QtMultimedia import QSound
            QSound.play(str(path))
        except ImportError:
            logger.debug("QSound not available, using beep")
            self._play_beep()

    @staticmethod
    def _play_beep() -> None:
        """Simple platform beep."""
        print("\a", end="", flush=True)

    @property
    def enabled(self) -> bool:
        return self._enabled

    @enabled.setter
    def enabled(self, value: bool) -> None:
        self._enabled = value
