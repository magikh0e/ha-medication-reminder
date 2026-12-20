"""The as-needed (PRN) dose switch is deprecated and disabled by default (#80).

A PRN dose's switch never tracked anything (supply, last-taken, over-dose guard,
undo, and adherence are all driven elsewhere), so it is disabled by default to
stop new PRN doses creating it; a future major release removes it. Scheduled and
relative doses keep their switch enabled, since the switch is their mark-given
control.
"""

from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest

from entity_test_support import load_entities


@pytest.fixture
def modules():
    with load_entities("switch") as loaded:
        yield loaded


def make_switch(modules, schedule_type=None):
    record = {"time": "08:00", "meds": "Test med"}
    if schedule_type is not None:
        record["schedule_type"] = schedule_type
    entry = SimpleNamespace(entry_id="e", options={"doses": [record]})
    return modules.switch.MedicationDoseSwitch(
        entry, "Test patient", "person", "", 30, 15, "24h", record, {}, AsyncMock()
    )


def test_prn_switch_is_disabled_by_default(modules):
    dose = make_switch(modules, schedule_type="prn")
    assert dose._attr_entity_registry_enabled_default is False


def test_scheduled_switch_stays_enabled(modules):
    dose = make_switch(modules)  # no schedule_type: a plain fixed-time daily dose
    assert getattr(dose, "_attr_entity_registry_enabled_default", True) is True


def test_relative_switch_stays_enabled(modules):
    dose = make_switch(modules, schedule_type="relative")
    assert getattr(dose, "_attr_entity_registry_enabled_default", True) is True
