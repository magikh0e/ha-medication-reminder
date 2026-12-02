"""Rolling-window arithmetic for the as-needed dose guard (#70).

const.py has no Home Assistant imports, so (like test_refills.py) we load it in
isolation and test the pure window helpers without needing HA: how many doses
count inside a trailing window, pruning the aged-out ones, and when the window
next rolls forward.
"""

import importlib.util
from datetime import datetime, timedelta, timezone
from pathlib import Path

_CONST = (
    Path(__file__).resolve().parent.parent
    / "custom_components"
    / "medication_reminder"
    / "const.py"
)
_spec = importlib.util.spec_from_file_location("med_const", _CONST)
const = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(const)

NOW = datetime(2026, 6, 1, 12, 0, tzinfo=timezone.utc)


def ago(hours):
    return NOW - timedelta(hours=hours)


# --- doses_in_window -------------------------------------------------------


def test_window_counts_only_recent_doses():
    ts = [ago(1), ago(5), ago(23), ago(25)]  # 25h ago has aged out of a 24h window
    assert const.doses_in_window(ts, 24, NOW) == 3


def test_window_boundary_is_half_open():
    # A dose exactly window-hours old has just aged out (strictly older than the
    # cutoff drops; exactly at the cutoff is not counted).
    assert const.doses_in_window([ago(24)], 24, NOW) == 0
    assert const.doses_in_window([ago(23.999)], 24, NOW) == 1


def test_window_of_zero_counts_nothing():
    assert const.doses_in_window([ago(1), ago(2)], 0, NOW) == 0


def test_window_ignores_none_entries():
    assert const.doses_in_window([ago(1), None, ago(2)], 24, NOW) == 2


# --- prune_window ----------------------------------------------------------


def test_prune_drops_aged_out_and_sorts():
    ts = [ago(1), ago(25), ago(10)]
    assert const.prune_window(ts, 24, NOW) == [ago(10), ago(1)]


def test_prune_window_of_zero_is_empty():
    assert const.prune_window([ago(1)], 0, NOW) == []


# --- next_window_reset -----------------------------------------------------


def test_reset_is_oldest_in_window_plus_window():
    # The oldest in-window dose (10h ago) ages out 24h after it was taken, and
    # the count drops a notch then.
    ts = [ago(1), ago(5), ago(10)]
    assert const.next_window_reset(ts, 24, NOW) == ago(10) + timedelta(hours=24)


def test_reset_is_shown_even_under_cap():
    # masasin's case: one dose in the window, nowhere near any cap, still reports
    # when that dose ages out. The cap is not this helper's concern.
    assert const.next_window_reset([ago(5)], 24, NOW) == ago(5) + timedelta(hours=24)


def test_reset_ignores_aged_out_doses():
    # The 25h-ago dose is already gone; the oldest that still counts is 10h ago.
    ts = [ago(1), ago(25), ago(10)]
    assert const.next_window_reset(ts, 24, NOW) == ago(10) + timedelta(hours=24)


def test_reset_is_none_when_window_empty_or_unset():
    assert const.next_window_reset([], 24, NOW) is None
    assert const.next_window_reset([ago(25)], 24, NOW) is None  # all aged out
    assert const.next_window_reset([ago(1)], 0, NOW) is None  # no window


def test_cap_window_hours_accessor_is_safe():
    assert const.dose_cap_window_hours({"cap_window_hours": 24}) == 24
    assert const.dose_cap_window_hours({"cap_window_hours": 0}) == 0
    assert const.dose_cap_window_hours({}) == 0
    assert const.dose_cap_window_hours({"cap_window_hours": "x"}) == 0
    assert const.dose_cap_window_hours({"cap_window_hours": -5}) == 0
