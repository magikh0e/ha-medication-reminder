"""DoseGuardBinarySensor in rolling-window mode (#70).

Drives the sensor directly (no restore, like the other entity-harness tests):
log events in, read is_on / attributes out. Covers the window tripping at the
cap and clearing as doses age out, the minimum interval still working in rolling
mode, and the daily-reset mode staying exactly as it was.
"""

from datetime import datetime, timedelta, timezone
from types import SimpleNamespace

import pytest

from entity_test_support import Event, load_entities

TZ = timezone.utc
BASE = datetime(2026, 6, 1, 12, 0, tzinfo=TZ)


@pytest.fixture
def modules():
    with load_entities("binary_sensor") as loaded:
        loaded.clock.now = lambda: BASE
        yield loaded


def make_guard(modules, *, min_interval=0, max_per_day=2, cap_window=24):
    entry = SimpleNamespace(entry_id="e")
    return modules.binary_sensor.DoseGuardBinarySensor(
        entry,
        "Alice",
        "08:00",
        "Aspirin",
        min_interval,
        max_per_day,
        "00:01",
        cap_window,
    )


def log(guard, when):
    guard._on_dose_logged(
        Event(
            "dose_logged",
            {
                "patient": "Alice",
                "medications": "Aspirin",
                "logged_at": when.isoformat(),
            },
        )
    )


def test_rolling_cap_trips_within_window(modules):
    guard = make_guard(modules, max_per_day=2, cap_window=24)
    log(guard, BASE - timedelta(hours=20))
    log(guard, BASE - timedelta(hours=2))
    assert guard.is_on is True
    a = guard.extra_state_attributes
    assert a["doses_today"] == 2  # window count reuses the same attribute name
    assert a["remaining_today"] == 0
    assert a["over_cap"] is True
    assert a["cap_window_hours"] == 24
    # a slot frees 24h after the oldest in-window dose
    assert (
        a["next_reset"]
        == (BASE - timedelta(hours=20) + timedelta(hours=24)).isoformat()
    )
    assert a["period"] is None


def test_rolling_window_clears_as_doses_age_out(modules):
    guard = make_guard(modules, max_per_day=2, cap_window=24)
    log(guard, BASE - timedelta(hours=20))
    log(guard, BASE - timedelta(hours=2))
    assert guard.is_on is True
    # Jump past when the 20h-ago dose ages out (BASE + 4h): only one remains.
    modules.clock.now = lambda: BASE + timedelta(hours=5)
    assert guard.is_on is False
    a = guard.extra_state_attributes
    assert a["doses_today"] == 1
    assert a["remaining_today"] == 1
    # the surviving dose (2h before BASE) still ages out one window later
    assert (
        a["next_reset"] == (BASE - timedelta(hours=2) + timedelta(hours=24)).isoformat()
    )


def test_minimum_interval_still_applies_in_rolling_mode(modules):
    guard = make_guard(modules, min_interval=4, max_per_day=0, cap_window=24)
    log(guard, BASE - timedelta(hours=1))
    assert guard.is_on is True  # 1h < 4h interval
    a = guard.extra_state_attributes
    assert a["too_soon"] is True
    assert (
        a["next_allowed"]
        == (BASE - timedelta(hours=1) + timedelta(hours=4)).isoformat()
    )
    modules.clock.now = lambda: BASE + timedelta(hours=4)
    assert guard.is_on is False


def test_window_log_records_in_window_timestamps(modules):
    guard = make_guard(modules, max_per_day=5, cap_window=24)
    log(guard, BASE - timedelta(hours=25))  # already outside the window
    log(guard, BASE - timedelta(hours=3))
    a = guard.extra_state_attributes
    # pruned on log: the 25h-ago dose is not retained
    assert a["window_log"] == [(BASE - timedelta(hours=3)).isoformat()]
    assert a["doses_today"] == 1


def test_daily_mode_is_unchanged(modules):
    guard = make_guard(modules, max_per_day=2, cap_window=0)
    log(guard, BASE - timedelta(hours=10))
    log(guard, BASE - timedelta(hours=1))
    assert guard.is_on is True
    a = guard.extra_state_attributes
    assert a["doses_today"] == 2
    assert a["over_cap"] is True
    assert a["period"] is not None
    # no rolling-only attributes leak into daily mode
    assert "cap_window_hours" not in a
    assert "next_reset" not in a
    assert "window_log" not in a
