"""Supply expiry and batch/LOT tracking (#79).

A supply can carry an optional expiry date, a batch/LOT, and a warn window.
The pure helpers classify a date into expired / expiring-soon and build the
readable reason the per-patient "supplies expiring" sensor shows. The dose
supply number exposes the expiry fields as attributes (and nothing when the
date is unset, so existing setups are unchanged). These cover both layers
without needing a running Home Assistant.
"""

import importlib.util
from datetime import datetime, timezone
from pathlib import Path
from types import SimpleNamespace

import pytest

from entity_test_support import load_entities

_CONST = (
    Path(__file__).resolve().parent.parent
    / "custom_components"
    / "medication_reminder"
    / "const.py"
)
_spec = importlib.util.spec_from_file_location("med_const", _CONST)
const = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(const)

# A fixed "now" so day arithmetic is deterministic.
NOW = datetime(2026, 6, 1, 12, 0, tzinfo=timezone.utc)


# --- pure helpers (const.py, no HA) -----------------------------------------


def test_expiry_status_empty_when_no_date():
    assert const.expiry_status("", 30, NOW) == {}
    assert const.expiry_status(None, 30, NOW) == {}
    assert const.expiry_status("not-a-date", 30, NOW) == {}


def test_expiry_status_expiring_soon_within_window():
    status = const.expiry_status("2026-06-20", 30, NOW)
    assert status["expiry_date"] == "2026-06-20"
    assert status["days_until_expiry"] == 19
    assert status["expired"] is False
    assert status["expiring_soon"] is True


def test_expiry_status_outside_window_is_not_soon():
    status = const.expiry_status("2026-06-20", 10, NOW)
    assert status["days_until_expiry"] == 19
    assert status["expired"] is False
    assert status["expiring_soon"] is False


def test_expiry_status_past_date_is_expired():
    status = const.expiry_status("2026-05-28", 30, NOW)
    assert status["days_until_expiry"] == -4
    assert status["expired"] is True
    assert status["expiring_soon"] is False


def test_expiry_status_today_is_soon_not_yet_expired():
    status = const.expiry_status("2026-06-01", 30, NOW)
    assert status["days_until_expiry"] == 0
    assert status["expired"] is False
    assert status["expiring_soon"] is True


def test_expiry_status_handles_datetime_string():
    # A DateSelector yields "YYYY-MM-DD", but tolerate a full ISO datetime too.
    status = const.expiry_status("2026-06-20T00:00:00", 30, NOW)
    assert status["expiry_date"] == "2026-06-20"
    assert status["days_until_expiry"] == 19


def test_expiry_status_bad_warn_days_falls_back():
    status = const.expiry_status("2026-06-20", "oops", NOW)
    # Unparseable warn window falls back to the default (30), so still soon.
    assert status["expiring_soon"] is True


def test_days_until_phrase():
    assert const.days_until_phrase(0) == "today"
    assert const.days_until_phrase(-3) == "today"
    assert const.days_until_phrase(1) == "in 1 day"
    assert const.days_until_phrase(5) == "in 5 days"
    assert const.days_until_phrase("x") == ""


def test_classify_expiries_sorts_and_reasons():
    supplies = [
        ("Aspirin", "2026-05-28", 30),  # expired 4 days ago
        ("Metformin", "2026-06-10", 30),  # soon (9 days)
        ("Vitamin D", "2027-01-01", 30),  # far off
        ("Warfarin", "", 30),  # untracked
    ]
    expired, expiring, reason = const.classify_expiries(supplies, NOW)
    assert expired == ["Aspirin"]
    assert expiring == [("Metformin", 9)]
    assert reason == "Expired: Aspirin. Expiring soon: Metformin (in 9 days)."


def test_classify_expiries_all_clear():
    supplies = [("Vitamin D", "2027-01-01", 30), ("Fish oil", "", 30)]
    expired, expiring, reason = const.classify_expiries(supplies, NOW)
    assert expired == []
    assert expiring == []
    assert reason == "No supplies expiring"


# --- entity attribute wiring (number.py via the harness) --------------------


@pytest.fixture
def modules():
    with load_entities("number") as loaded:
        yield loaded


def make_supply(modules, extra):
    supply = {
        "supply_med": "Aspirin",
        "supply_units": 30,
        "supply_per_dose": 1,
        "supply_threshold": 10,
        "supply_refill_to": 30,
        **extra,
    }
    entry = SimpleNamespace(entry_id="e", options={})
    sw = modules.number.MedicationSupplyNumber(entry, "Pat", supply, "08:00")
    # No dose switches to scan; the run-out estimate then stays None and never
    # touches a real state machine.
    sw.hass = SimpleNamespace(states=SimpleNamespace(async_all=lambda domain: []))
    return sw


def test_supply_exposes_expiry_attributes_when_set(modules):
    # The harness clock is 2026-06-01, so 2026-06-20 is 19 days out.
    sw = make_supply(
        modules,
        {
            "supply_expiry": "2026-06-20",
            "supply_lot": "AB123",
            "supply_expiry_warn_days": 30,
        },
    )
    attrs = sw.extra_state_attributes
    assert attrs["expiry_date"] == "2026-06-20"
    assert attrs["days_until_expiry"] == 19
    assert attrs["expired"] is False
    assert attrs["expiring_soon"] is True
    assert attrs["lot"] == "AB123"
    assert attrs["expiry_warn_days"] == 30


def test_supply_has_no_expiry_attributes_when_unset(modules):
    sw = make_supply(modules, {})
    attrs = sw.extra_state_attributes
    for key in (
        "expiry_date",
        "days_until_expiry",
        "expired",
        "expiring_soon",
        "lot",
        "expiry_warn_days",
    ):
        assert key not in attrs


def test_supply_lot_shows_without_expiry(modules):
    sw = make_supply(modules, {"supply_lot": "LOT-9"})
    attrs = sw.extra_state_attributes
    assert attrs["lot"] == "LOT-9"
    assert "expiry_date" not in attrs
