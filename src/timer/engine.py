"""Pomodoro Timer Engine — state machine for work/break cycles."""

import time
import logging
from enum import Enum, auto
from typing import Callable, Optional

logger = logging.getLogger(__name__)


class SessionType(Enum):
    """Pomodoro session types."""
    IDLE = auto()
    WORK = auto()
    SHORT_BREAK = auto()
    LONG_BREAK = auto()


class PomodoroEngine:
    """State machine managing Pomodoro timer cycles.

    State flow:
        IDLE → WORK → SHORT_BREAK → WORK → ... → LONG_BREAK → WORK → ...
    """

    def __init__(
        self,
        work_duration: int = 25,
        short_break_duration: int = 5,
        long_break_duration: int = 15,
        long_break_interval: int = 4,
        auto_start_breaks: bool = True,
        auto_start_work: bool = False,
        tick_interval_ms: int = 1000,
    ):
        self.work_duration = work_duration
        self.short_break_duration = short_break_duration
        self.long_break_duration = long_break_duration
        self.long_break_interval = long_break_interval
        self.auto_start_breaks = auto_start_breaks
        self.auto_start_work = auto_start_work
        self.tick_interval_ms = tick_interval_ms

        self._session: SessionType = SessionType.IDLE
        self._remaining: float = 0.0
        self._total: float = 0.0
        self._running: bool = False
        self._paused: bool = False
        self._work_count: int = 0
        self._start_time: float = 0.0
        self._paused_remaining: float = 0.0

        # Callbacks
        self.on_tick: Optional[Callable[[float, SessionType], None]] = None
        self.on_session_change: Optional[Callable[[SessionType], None]] = None
        self.on_complete: Optional[Callable[[SessionType], None]] = None

    @property
    def session(self) -> SessionType:
        return self._session

    @property
    def remaining(self) -> float:
        return self._remaining

    @property
    def total(self) -> float:
        return self._total

    @property
    def running(self) -> bool:
        return self._running

    @property
    def paused(self) -> bool:
        return self._paused

    @property
    def progress(self) -> float:
        """Return progress as float 0.0–1.0."""
        if self._total == 0:
            return 0.0
        return 1.0 - (self._remaining / self._total)

    @property
    def work_count(self) -> int:
        return self._work_count

    def _get_session_duration(self, session: SessionType) -> float:
        """Get duration in seconds for a session type."""
        minutes = {
            SessionType.WORK: self.work_duration,
            SessionType.SHORT_BREAK: self.short_break_duration,
            SessionType.LONG_BREAK: self.long_break_duration,
        }.get(session, 0)
        return float(minutes * 60)

    def _next_session(self) -> SessionType:
        """Determine the next session after work completes."""
        self._work_count += 1
        if self._work_count % self.long_break_interval == 0:
            return SessionType.LONG_BREAK
        return SessionType.SHORT_BREAK

    def start(self) -> None:
        """Start or resume the timer."""
        if self._running:
            return

        if self._session == SessionType.IDLE:
            self._session = SessionType.WORK
            self._total = self._get_session_duration(SessionType.WORK)
            self._remaining = self._total
            self._work_count = 0
            logger.info("Starting Pomodoro: %s (%.0f min)", self._session.name, self._total / 60)

        elif self._paused:
            self._remaining = self._paused_remaining
            self._paused = False
            logger.info("Resuming %s (%ds remaining)", self._session.name, int(self._remaining))

        self._running = True
        self._start_time = time.monotonic()
        self._emit_session_change()

    def pause(self) -> None:
        """Pause the timer."""
        if not self._running or self._paused:
            return
        self._paused = True
        self._paused_remaining = self._remaining
        self._running = False
        logger.info("Paused %s (%ds remaining)", self._session.name, int(self._remaining))

    def stop(self) -> None:
        """Stop the timer and reset to IDLE."""
        was_running = self._running
        self._running = False
        self._paused = False
        self._session = SessionType.IDLE
        self._remaining = 0.0
        self._total = 0.0
        self._work_count = 0
        logger.info("Timer stopped")
        if was_running:
            self._emit_session_change()

    def skip(self) -> None:
        """Skip current session and move to next."""
        if self._session == SessionType.IDLE:
            return
        self._running = False
        self._paused = False
        self._advance_session()

    def _advance_session(self) -> None:
        """Advance to the next session in the cycle."""
        if self._session == SessionType.WORK:
            next_session = self._next_session()
        else:
            # After a break, go back to work
            next_session = SessionType.WORK

        self._session = next_session
        self._total = self._get_session_duration(next_session)
        self._remaining = self._total
        logger.info("Session change → %s (%.0f min)", next_session.name, self._total / 60)
        self._emit_session_change()

        # Auto-start logic
        if next_session == SessionType.WORK:
            if self.auto_start_work:
                self.start()
            return

        if self.auto_start_breaks:
            self.start()

    def _emit_session_change(self) -> None:
        """Notify listeners of session change."""
        if self.on_session_change:
            self.on_session_change(self._session)

    def tick(self) -> None:
        """Called each tick interval. Updates remaining time."""
        if not self._running or self._paused:
            return

        elapsed = time.monotonic() - self._start_time
        self._remaining = max(0.0, self._total - elapsed)

        if self.on_tick:
            self.on_tick(self._remaining, self._session)

        # Check completion
        if self._remaining <= 0:
            self._running = False
            completed_session = self._session
            logger.info("%s completed!", completed_session.name)

            if self.on_complete:
                self.on_complete(completed_session)

            self._advance_session()

    def reset_with_config(
        self,
        work_duration: Optional[int] = None,
        short_break_duration: Optional[int] = None,
        long_break_duration: Optional[int] = None,
        long_break_interval: Optional[int] = None,
        auto_start_breaks: Optional[bool] = None,
        auto_start_work: Optional[bool] = None,
    ) -> None:
        """Update config values and reset timer."""
        was_running = self._running
        self.stop()

        if work_duration is not None:
            self.work_duration = work_duration
        if short_break_duration is not None:
            self.short_break_duration = short_break_duration
        if long_break_duration is not None:
            self.long_break_duration = long_break_duration
        if long_break_interval is not None:
            self.long_break_interval = long_break_interval
        if auto_start_breaks is not None:
            self.auto_start_breaks = auto_start_breaks
        if auto_start_work is not None:
            self.auto_start_work = auto_start_work

        logger.info("Timer config updated")
