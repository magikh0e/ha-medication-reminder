"""Rolling-window arithmetic for the as-needed dose guard (#70).

const.py has no Home Assistant imports, so (like test_refills.py) we load it in
isolation and test the pure window helpers without needing HA: how many doses
count inside a trailing window, pruning the aged-out ones, and when the window
next drops below the cap.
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


# --- next_window_slot ------------------------------------------------------


def test_no_slot_time_when_under_cap():
    assert const.next_window_slot([ago(1), ago(2)], 24, 3, NOW) is None


def test_slot_frees_when_oldest_in_window_ages_out():
    # At cap (3 of 3) with the oldest 10h ago: a slot opens 24h after that dose.
    ts = [ago(1), ago(5), ago(10)]
    assert const.next_window_slot(ts, 24, 3, NOW) == ago(10) + timedelta(hours=24)


def test_over_cap_uses_the_right_dose_to_expire():
    # 4 in-window, cap 3: the window drops to 2 (below cap) only after the 2nd
    # oldest expires, so the slot time keys off inwin[len-cap] = inwin[1].
    ts = [ago(2), ago(6), ago(9), ago(12)]  # sorted: 12,9,6,2 ago
    # len 4, cap 3 -> index 1 of sorted ascending = ago(9)
    assert const.next_window_slot(ts, 24, 3, NOW) == ago(9) + timedelta(hours=24)


def test_no_slot_without_window_or_cap():
    ts = [ago(1), ago(2), ago(3)]
    assert const.next_window_slot(ts, 0, 3, NOW) is None
    assert const.next_window_slot(ts, 24, 0, NOW) is None


def test_cap_window_hours_accessor_is_safe():
    assert const.dose_cap_window_hours({"cap_window_hours": 24}) == 24
    assert const.dose_cap_window_hours({"cap_window_hours": 0}) == 0
    assert const.dose_cap_window_hours({}) == 0
    assert const.dose_cap_window_hours({"cap_window_hours": "x"}) == 0
    assert const.dose_cap_window_hours({"cap_window_hours": -5}) == 0
