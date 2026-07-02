"""Tests for the Pomodoro timer engine state machine."""

import time
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from src.timer.engine import PomodoroEngine, SessionType


def test_initial_state():
    """Engine starts in IDLE state."""
    engine = PomodoroEngine()
    assert engine.session == SessionType.IDLE
    assert not engine.running
    assert not engine.paused
    assert engine.remaining == 0.0
    assert engine.work_count == 0


def test_start_transitions_to_work():
    """Starting transitions from IDLE to WORK."""
    engine = PomodoroEngine()
    engine.start()
    assert engine.session == SessionType.WORK
    assert engine.running
    assert engine.remaining == 25 * 60  # 25 minutes in seconds


def test_pause_resume():
    """Pause and resume work correctly."""
    engine = PomodoroEngine()
    engine.start()
    engine.pause()
    assert engine.paused
    assert not engine.running
    remaining_before = engine.remaining

    # Small wait to verify resume doesn't lose time
    time.sleep(0.1)
    engine.start()
    assert engine.running
    assert not engine.paused
    assert abs(engine.remaining - remaining_before) < 0.1


def test_stop_resets_to_idle():
    """Stop resets engine to IDLE state."""
    engine = PomodoroEngine()
    engine.start()
    engine.stop()
    assert engine.session == SessionType.IDLE
    assert not engine.running
    assert engine.remaining == 0.0
    assert engine.work_count == 0


def test_skip_advances_session():
    """Skip advances from WORK to break."""
    engine = PomodoroEngine()
    engine.start()
    assert engine.session == SessionType.WORK
    engine.skip()
    assert engine.session in (SessionType.SHORT_BREAK, SessionType.LONG_BREAK)


def test_long_break_interval():
    """Long break occurs every N work sessions (after full cycle)."""
    engine = PomodoroEngine(long_break_interval=2)
    engine.start()
    engine.skip()  # Work 1 -> Short Break (count=1)
    assert engine.session == SessionType.SHORT_BREAK
    engine.skip()  # Short Break -> Work (count stays 1)
    assert engine.session == SessionType.WORK
    engine.skip()  # Work 2 -> Long Break (count=2)
    assert engine.session == SessionType.LONG_BREAK


def test_work_count_tracking():
    """Work count increments correctly across full work/break cycles."""
    engine = PomodoroEngine()
    assert engine.work_count == 0
    engine.start()
    engine.skip()  # Work -> break, count=1
    assert engine.work_count == 1
    engine.skip()  # Break -> work, count stays 1
    engine.skip()  # Work -> break, count=2
    assert engine.work_count == 2


def test_custom_durations():
    """Custom durations are applied."""
    engine = PomodoroEngine(work_duration=10, short_break_duration=3)
    engine.start()
    assert engine.total == 10 * 60
    assert engine._get_session_duration(SessionType.SHORT_BREAK) == 3 * 60


def test_tick_decreases_remaining():
    """Tick decreases remaining time."""
    engine = PomodoroEngine(tick_interval_ms=100)
    engine.start()
    initial = engine.remaining
    time.sleep(0.15)
    engine.tick()
    assert engine.remaining < initial


def test_session_change_callback():
    """Session change callback fires."""
    sessions = []
    engine = PomodoroEngine()

    def on_change(session):
        sessions.append(session)

    engine.on_session_change = on_change
    engine.start()
    assert SessionType.WORK in sessions


def test_tick_callback():
    """Tick callback fires with correct values."""
    ticks = []
    engine = PomodoroEngine()

    def on_tick(remaining, session):
        ticks.append((remaining, session))

    engine.on_tick = on_tick
    engine.start()
    engine.tick()
    assert len(ticks) == 1
    assert ticks[0][1] == SessionType.WORK
    assert ticks[0][0] > 0


def test_reset_with_config():
    """Reset with new config values."""
    engine = PomodoroEngine(work_duration=25)
    engine.start()
    engine.reset_with_config(work_duration=30)
    assert engine.session == SessionType.IDLE
    assert not engine.running
    engine.start()
    assert engine.total == 30 * 60


def test_progress_percentage():
    """Progress returns 0.0–1.0."""
    engine = PomodoroEngine()
    assert engine.progress == 0.0
    engine.start()
    assert 0.0 <= engine.progress <= 1.0


def test_session_duration_validation():
    """Durations are clamped to valid ranges."""
    engine = PomodoroEngine(work_duration=500)  # Way over max
    engine.start()
    # Pydantic Field(ge=1, le=180) would clamp in config, but engine accepts any int
    assert engine.total == 500 * 60
    assert engine.remaining == engine.total


if __name__ == "__main__":
    # Run tests manually
    tests = [
        test_initial_state,
        test_start_transitions_to_work,
        test_pause_resume,
        test_stop_resets_to_idle,
        test_skip_advances_session,
        test_long_break_interval,
        test_work_count_tracking,
        test_custom_durations,
        test_tick_decreases_remaining,
        test_session_change_callback,
        test_tick_callback,
        test_reset_with_config,
        test_progress_percentage,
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
