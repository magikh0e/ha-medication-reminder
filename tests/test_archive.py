"""Archiving a medication dose (#59).

Archive is a soft-delete: a dose keeps its config but is taken out of the active
set, so it creates no entities and is left out of every active computation (due /
next dose, the pill-box plan, and the current-medications summary). const.py has
no Home Assistant imports, so (like test_refills.py) we load it in isolation and
test the pure `active_doses` filter and that feeding active doses into the plan
and current-medications builders drops an archived dose.
"""

import importlib.util
from datetime import date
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


def _dose(time, meds, **extra):
    d = {"time": time, "meds": meds, "schedule_type": "weekdays", "days": const.WEEKDAYS}
    d.update(extra)
    return d


# --- active_doses ----------------------------------------------------------


def test_active_doses_excludes_archived():
    doses = [
        _dose("08:00", "Aspirin"),
        _dose("20:00", "Warfarin", archived=True),
        _dose("12:00", "Vitamin D"),
    ]
    active = const.active_doses(doses)
    assert [d["meds"] for d in active] == ["Aspirin", "Vitamin D"]


def test_active_doses_keeps_unflagged_and_falsy():
    # No key, or a falsy flag, both count as active.
    doses = [_dose("08:00", "A"), _dose("09:00", "B", archived=False)]
    assert len(const.active_doses(doses)) == 2


def test_active_doses_handles_empty_and_none():
    assert const.active_doses([]) == []
    assert const.active_doses(None) == []


def test_active_doses_does_not_mutate_input():
    doses = [_dose("08:00", "A"), _dose("09:00", "B", archived=True)]
    const.active_doses(doses)
    assert len(doses) == 2  # original list untouched


# --- archived doses drop out of the active computations --------------------


def test_archived_dose_excluded_from_current_medications():
    doses = [
        _dose("08:00", "Aspirin"),
        _dose("20:00", "Warfarin", archived=True),
    ]
    meds = const.current_medications(const.active_doses(doses), [])
    names = [m["name"] for m in meds]
    assert "Aspirin" in names
    assert "Warfarin" not in names


def test_archived_dose_excluded_from_day_plan():
    doses = [
        _dose("08:00", "Aspirin"),
        _dose("08:00", "Warfarin", archived=True),
    ]
    plan = const.build_day_plan(
        const.active_doses(doses), [], [], date(2026, 6, 1)
    )
    meds = [row["med"] for row in plan["rows"]]
    assert meds == ["Aspirin"]


def test_archived_prn_dose_not_due_path_is_moot():
    # A PRN dose is never "due" regardless; archiving a scheduled dose is what
    # removes it from is_due consumers, via active_doses filtering upstream.
    scheduled = _dose("08:00", "Aspirin", archived=True)
    # is_due itself does not read the archived flag; the filtering happens before
    # is_due is ever called, so an archived scheduled dose simply is not passed in.
    assert const.active_doses([scheduled]) == []
