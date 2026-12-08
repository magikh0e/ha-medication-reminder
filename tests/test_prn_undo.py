"""Undo of a logged PRN (as-needed) dose (#72).

The "last taken" sensor owns a small history of recent logs and answers an undo
request by replaying its newest log as the authoritative `dose_unlogged` event.
Every PRN consumer (supply, doses-today, days-this-month, dose guard) reverses
off that event. These drive the handlers directly, like the other entity-harness
tests, and feed the real event payload the owner builds into each consumer.
"""

import asyncio
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace

import pytest

from entity_test_support import Event, load_entities

TZ = timezone.utc
BASE = datetime(2026, 6, 1, 14, 0, tzinfo=TZ)

# The bus event names carry the integration's domain prefix.
EVENT_UNLOGGED = "medication_reminder_dose_unlogged"
EVENT_UNLOG_REQUEST = "medication_reminder_dose_unlog_request"


@pytest.fixture
def modules():
    with load_entities("sensor", "binary_sensor", "number", "button") as loaded:
        loaded.clock.now = lambda: BASE
        yield loaded


def capturing_hass(modules):
    fired = []
    hass = SimpleNamespace(
        state=modules.core_state.running,
        states=SimpleNamespace(async_all=lambda _d: []),
        bus=SimpleNamespace(
            async_fire=lambda t, d: fired.append((t, d)),
            async_listen=lambda *_a: (lambda: None),
        ),
    )
    return hass, fired


# --- the history owner ------------------------------------------------------


def make_last_taken(modules):
    entry = SimpleNamespace(entry_id="e")
    s = modules.sensor.MedicationLastTakenSensor(entry, "Alice", "08:00", "Aspirin")
    s.hass, fired = capturing_hass(modules)
    return s, fired


def log_taken(sensor, when, units=1):
    sensor._on_dose_logged(
        Event(
            "dose_logged",
            {
                "patient": "Alice",
                "medications": "Aspirin",
                "dose_units": units,
                "logged_at": when.isoformat(),
            },
        )
    )


def request_undo(sensor, patient="Alice", meds="Aspirin"):
    sensor._on_unlog_request(
        Event("dose_unlog_request", {"patient": patient, "medications": meds})
    )


def test_undo_request_pops_and_fires_authoritative_event(modules):
    s, fired = make_last_taken(modules)
    log_taken(s, BASE - timedelta(hours=5), units=2)
    log_taken(s, BASE - timedelta(hours=1), units=2)
    assert s.native_value == BASE - timedelta(hours=1)

    request_undo(s)
    assert len(fired) == 1
    kind, data = fired[0]
    assert kind == EVENT_UNLOGGED
    assert data["logged_at"] == (BASE - timedelta(hours=1)).isoformat()
    assert data["previous_logged_at"] == (BASE - timedelta(hours=5)).isoformat()
    assert data["dose_units"] == 2
    # state rolled back to the prior dose
    assert s.native_value == BASE - timedelta(hours=5)

    request_undo(s)
    assert len(fired) == 2
    assert fired[1][1]["logged_at"] == (BASE - timedelta(hours=5)).isoformat()
    assert fired[1][1]["previous_logged_at"] is None
    assert s.native_value is None


def test_undo_with_empty_history_does_nothing(modules):
    s, fired = make_last_taken(modules)
    request_undo(s)
    assert fired == []
    assert s.native_value is None


def test_owner_ignores_other_medication(modules):
    s, fired = make_last_taken(modules)
    log_taken(s, BASE)
    request_undo(s, meds="Ibuprofen")
    assert fired == []
    assert s.native_value == BASE  # untouched


def test_history_is_bounded(modules):
    s, _ = make_last_taken(modules)
    for i in range(60):
        log_taken(s, BASE - timedelta(minutes=i))
    assert len(s._history) == 50


# --- supply -----------------------------------------------------------------


def make_supply(modules, units=10, per_dose=1):
    entry = SimpleNamespace(entry_id="e")
    supply = modules.number.MedicationSupplyNumber(
        entry,
        "Alice",
        {"supply_med": "Aspirin", "supply_units": units, "supply_per_dose": per_dose},
        "00:01:00",
    )
    supply.hass = SimpleNamespace(
        state=modules.core_state.running,
        states=SimpleNamespace(async_all=lambda _d: []),
        bus=SimpleNamespace(async_listen=lambda *_a: (lambda: None)),
    )
    supply.entity_id = "number.alice_aspirin_supply"
    return supply


def unlogged_event(units=1, logged_at=None, previous=None):
    return Event(
        "dose_unlogged",
        {
            "patient": "Alice",
            "medications": "Aspirin",
            "dose_units": units,
            "logged_at": (logged_at or BASE).isoformat(),
            "previous_logged_at": previous.isoformat() if previous else None,
        },
    )


def test_supply_is_restored_on_undo(modules):
    supply = make_supply(modules, units=10)
    supply._on_dose_logged(
        Event(
            "dose_logged",
            {"patient": "Alice", "medications": "Aspirin", "dose_units": 2},
        )
    )
    assert supply.native_value == 8
    supply._on_dose_unlogged(unlogged_event(units=2))
    assert supply.native_value == 10


def test_supply_add_back_is_capped_at_max(modules):
    supply = make_supply(modules, units=10)
    supply._value = supply._attr_native_max_value  # already at the ceiling
    supply._on_dose_unlogged(unlogged_event(units=5))
    assert supply.native_value == supply._attr_native_max_value


def test_supply_ignores_unlog_for_other_med(modules):
    supply = make_supply(modules, units=10)
    ev = unlogged_event(units=2)
    ev.data["medications"] = "Ibuprofen"
    supply._on_dose_unlogged(ev)
    assert supply.native_value == 10


# --- doses today ------------------------------------------------------------


def make_doses_today(modules, reset_time="00:01"):
    entry = SimpleNamespace(entry_id="e")
    s = modules.sensor.MedicationDosesTodaySensor(
        entry, "Alice", "08:00", "Aspirin", reset_time
    )
    s._period = s._period_key()
    return s


def test_doses_today_undo_steps_down_and_floors(modules):
    s = make_doses_today(modules)
    s._on_dose_logged(
        Event("dose_logged", {"patient": "Alice", "medications": "Aspirin"})
    )
    s._on_dose_logged(
        Event("dose_logged", {"patient": "Alice", "medications": "Aspirin"})
    )
    assert s.native_value == 2
    s._on_dose_unlogged(unlogged_event(logged_at=BASE))
    assert s.native_value == 1
    s._on_dose_unlogged(unlogged_event(logged_at=BASE))
    assert s.native_value == 0
    s._on_dose_unlogged(unlogged_event(logged_at=BASE))  # nothing left to undo
    assert s.native_value == 0


def test_doses_today_leaves_a_prior_day_undo_alone(modules):
    s = make_doses_today(modules)
    s._on_dose_logged(
        Event("dose_logged", {"patient": "Alice", "medications": "Aspirin"})
    )
    assert s.native_value == 1
    # undo of a dose logged two days ago must not touch today's count
    s._on_dose_unlogged(unlogged_event(logged_at=BASE - timedelta(days=2)))
    assert s.native_value == 1


# --- days this month (per-day counter) --------------------------------------


def make_days_month(modules):
    entry = SimpleNamespace(entry_id="e")
    return modules.sensor.MedicationDaysThisMonthSensor(
        entry, "Alice", "08:00", "Aspirin"
    )


def log_day(sensor, when):
    sensor._on_dose_logged(
        Event(
            "dose_logged",
            {
                "patient": "Alice",
                "medications": "Aspirin",
                "logged_at": when.isoformat(),
            },
        )
    )


def test_days_month_keeps_day_until_last_log_undone(modules):
    s = make_days_month(modules)
    log_day(s, BASE)
    log_day(s, BASE)  # two doses on the same day
    assert s.native_value == 1
    s._on_dose_unlogged(unlogged_event(logged_at=BASE))
    assert s.native_value == 1  # still logged that day once
    s._on_dose_unlogged(unlogged_event(logged_at=BASE))
    assert s.native_value == 0  # last log undone, day drops
    assert s.extra_state_attributes["dates"] == []


def test_days_month_undo_targets_the_right_day(modules):
    s = make_days_month(modules)
    log_day(s, BASE)
    log_day(s, BASE - timedelta(days=1))
    assert s.native_value == 2
    s._on_dose_unlogged(unlogged_event(logged_at=BASE))
    assert s.extra_state_attributes["dates"] == [
        (BASE - timedelta(days=1)).date().isoformat()
    ]


# --- dose guard -------------------------------------------------------------


def make_guard(modules, *, min_interval=0, max_per_day=2, cap_window=0):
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


def guard_log(guard, when):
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


def test_guard_rolling_undo_drops_the_timestamp(modules):
    guard = make_guard(modules, max_per_day=2, cap_window=24)
    guard_log(guard, BASE - timedelta(hours=2))
    guard_log(guard, BASE - timedelta(hours=1))
    assert guard.is_on is True  # over cap
    guard._on_dose_unlogged(unlogged_event(logged_at=BASE - timedelta(hours=1)))
    assert guard.is_on is False
    a = guard.extra_state_attributes
    assert a["doses_today"] == 1
    assert a["last_taken"] == (BASE - timedelta(hours=2)).isoformat()


def test_guard_daily_undo_restores_previous_last_taken(modules):
    guard = make_guard(modules, min_interval=4, max_per_day=2, cap_window=0)
    guard_log(guard, BASE - timedelta(hours=5))
    guard_log(guard, BASE - timedelta(hours=1))
    assert guard.is_on is True  # 1h since last < 4h interval, and at cap
    guard._on_dose_unlogged(
        unlogged_event(
            logged_at=BASE - timedelta(hours=1), previous=BASE - timedelta(hours=5)
        )
    )
    a = guard.extra_state_attributes
    assert a["doses_today"] == 1
    assert a["last_taken"] == (BASE - timedelta(hours=5)).isoformat()
    assert guard.is_on is False  # previous dose was 5h ago, interval satisfied


# --- the undo button --------------------------------------------------------


def test_undo_button_fires_a_request(modules):
    entry = SimpleNamespace(entry_id="e")
    btn = modules.button.MedicationUnlogDoseButton(entry, "Alice", "08:00", "Aspirin")
    hass, fired = capturing_hass(modules)
    btn.hass = hass
    asyncio.run(btn.async_unlog_dose())
    assert fired == [
        (EVENT_UNLOG_REQUEST, {"patient": "Alice", "medications": "Aspirin"})
    ]
