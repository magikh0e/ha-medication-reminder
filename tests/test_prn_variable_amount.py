"""Variable-amount (ask_units) PRN logging via the Log dose button (#72 / #71).

The Log dose button and the `log_dose` service must carry the amount actually
taken on the `dose_logged` event: an explicit service value first, then the
dose's live amount-input number for an adjustable-quantity dose, then the
configured per-dose amount. Before the fix the button emitted a frozen default
(0.0 for an ask_units dose), so supply decremented by the static default, the
last-taken history stored the wrong amount, and an undo put the wrong quantity
back. These drive the real handlers and feed the owner's real event into the
supply and last-taken consumers, like the other entity-harness tests.
"""

import asyncio
import sys
from types import SimpleNamespace

import pytest

from entity_test_support import Event, State, load_entities

DOMAIN = "medication_reminder"
EVENT_LOGGED = "medication_reminder_dose_logged"
EVENT_UNLOG_REQUEST = "medication_reminder_dose_unlog_request"


@pytest.fixture
def modules():
    with load_entities("button", "number", "sensor") as loaded:
        yield loaded


def set_registry(mapping):
    """Point the stubbed entity registry at a {(domain, platform, uid): eid} map."""
    reg = sys.modules["homeassistant.helpers.entity_registry"]
    registry = SimpleNamespace(
        async_get_entity_id=lambda domain, platform, uid: mapping.get(
            (domain, platform, uid)
        )
    )
    reg.async_get = lambda _hass: registry


def button_hass(amount_state=None):
    fired = []
    states = {}
    if amount_state is not None:
        states[amount_state.entity_id] = amount_state
    hass = SimpleNamespace(
        bus=SimpleNamespace(async_fire=lambda t, d: fired.append((t, d))),
        states=SimpleNamespace(get=states.get),
    )
    return hass, fired


def make_button(modules, *, ask_units, dose_units=1):
    entry = SimpleNamespace(entry_id="e")
    return modules.button.MedicationLogDoseButton(
        entry, "Alice", "14:30", "Aspirin", dose_units, ask_units=ask_units
    )


def logged_units(fired):
    assert fired, "expected a dose_logged event"
    kind, data = fired[-1]
    assert kind == EVENT_LOGGED
    return data["dose_units"]


# --- the amount carried on the event ---------------------------------------


def test_ask_units_logs_the_live_amount_number(modules):
    btn = make_button(modules, ask_units=True, dose_units=1)
    amount_eid = "number.alice_aspirin_amount_as_needed"
    set_registry({("number", DOMAIN, btn._amount_unique_id): amount_eid})
    btn.hass, fired = button_hass(State(amount_eid, "3", {}))
    asyncio.run(btn.async_log_dose())
    assert logged_units(fired) == 3.0


def test_explicit_units_beats_the_live_number(modules):
    btn = make_button(modules, ask_units=True, dose_units=1)
    amount_eid = "number.alice_aspirin_amount_as_needed"
    set_registry({("number", DOMAIN, btn._amount_unique_id): amount_eid})
    btn.hass, fired = button_hass(State(amount_eid, "3", {}))
    asyncio.run(btn.async_log_dose(units=2))
    assert logged_units(fired) == 2.0


def test_non_ask_units_uses_the_configured_amount(modules):
    btn = make_button(modules, ask_units=False, dose_units=1)
    btn.hass, fired = button_hass()  # no amount number, registry not consulted
    asyncio.run(btn.async_log_dose())
    assert logged_units(fired) == 1.0


def test_ask_units_falls_back_when_number_missing(modules):
    btn = make_button(modules, ask_units=True, dose_units=1)
    set_registry({})  # the amount number resolves to nothing
    btn.hass, fired = button_hass()
    asyncio.run(btn.async_log_dose())
    assert logged_units(fired) == 1.0


# --- the amount survives the whole log -> undo round trip -------------------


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


def make_last_taken(modules):
    entry = SimpleNamespace(entry_id="e")
    s = modules.sensor.MedicationLastTakenSensor(entry, "Alice", "14:30", "Aspirin")
    fired = []
    s.hass = SimpleNamespace(
        bus=SimpleNamespace(async_fire=lambda t, d: fired.append((t, d)))
    )
    return s, fired


def test_logged_amount_is_restored_exactly_on_undo(modules):
    """masasin's report: log 3, undo, 3 must come back (not the per_dose default).

    The static per-dose default is 1, so the pre-fix path (dose_units 0 -> fall
    back to 1) would have decremented and restored 1, not 3.
    """
    btn = make_button(modules, ask_units=True, dose_units=1)
    amount_eid = "number.alice_aspirin_amount_as_needed"
    set_registry({("number", DOMAIN, btn._amount_unique_id): amount_eid})
    btn.hass, fired = button_hass(State(amount_eid, "3", {}))

    supply = make_supply(modules, units=10, per_dose=1)
    owner, owner_fired = make_last_taken(modules)

    # Log one dose of 3 via the button, then fan the real event out to the
    # supply and the history owner, as the bus would.
    asyncio.run(btn.async_log_dose())
    logged = Event(EVENT_LOGGED, fired[-1][1])
    supply._on_dose_logged(logged)
    owner._on_dose_logged(logged)
    assert supply.native_value == 7  # 10 - 3, not 10 - 1

    # Undo: the owner replays its newest log as the authoritative undo.
    owner._on_unlog_request(
        Event(EVENT_UNLOG_REQUEST, {"patient": "Alice", "medications": "Aspirin"})
    )
    kind, undo = owner_fired[-1]
    assert undo["dose_units"] == 3.0
    supply._on_dose_unlogged(Event("dose_unlogged", undo))
    assert supply.native_value == 10  # fully restored, not stuck at 8
