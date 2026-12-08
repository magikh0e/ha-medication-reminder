"""The Supplies low sensor's `reason` attribute: one readable line naming what
needs attention, so a dashboard markdown card or an external display can show the
cause without templating the list attributes. The existing `low` / `refills_out`
list attributes must keep their format for anyone already templating on them.
"""

from types import SimpleNamespace

import pytest

from entity_test_support import State, load_entities


@pytest.fixture
def binary_sensor():
    with load_entities("binary_sensor") as loaded:
        yield loaded.binary_sensor


def supply(medication, state, threshold, patient="Test patient", **extra):
    return State(
        f"number.{medication.lower().replace(' ', '_')}_supply",
        str(state),
        {
            "patient": patient,
            "medication": medication,
            "threshold": threshold,
            **extra,
        },
    )


def make_sensor(binary_sensor, numbers):
    entry = SimpleNamespace(entry_id="test_entry")
    sensor = binary_sensor.SuppliesLowBinarySensor(entry, "Test patient", "")
    sensor.hass = SimpleNamespace(
        states=SimpleNamespace(async_all=lambda domain: numbers)
    )
    return sensor


def test_reason_reads_ok_when_nothing_needs_attention(binary_sensor):
    s = make_sensor(binary_sensor, [supply("Aspirin", 50, 10)])
    assert s.is_on is False
    assert s.extra_state_attributes["reason"] == "All supplies OK"


def test_reason_names_the_low_medications(binary_sensor):
    s = make_sensor(
        binary_sensor,
        [
            supply("Aspirin", 3, 10),
            supply("Metformin", 1, 5),
            supply("Vitamin D", 40, 10),  # well stocked, excluded
        ],
    )
    assert s.is_on is True
    assert (
        s.extra_state_attributes["reason"]
        == "Low: Aspirin (3 left), Metformin (1 left)."
    )


def test_reason_appends_refills_out(binary_sensor):
    s = make_sensor(
        binary_sensor,
        [
            supply("Aspirin", 3, 10),
            supply("Warfarin", 20, 5, refills_out=True),  # stocked but no refills
        ],
    )
    assert (
        s.extra_state_attributes["reason"]
        == "Low: Aspirin (3 left). Out of refills: Warfarin."
    )


def test_reason_refills_out_only(binary_sensor):
    s = make_sensor(binary_sensor, [supply("Warfarin", 20, 5, refills_out=True)])
    assert s.is_on is True
    assert s.extra_state_attributes["reason"] == "Out of refills: Warfarin."


def test_existing_list_attributes_keep_their_format(binary_sensor):
    s = make_sensor(binary_sensor, [supply("Aspirin", 3, 10)])
    attrs = s.extra_state_attributes
    assert attrs["low"] == ["Aspirin: 3 left"]
    assert attrs["low_count"] == 1
    assert attrs["refills_out"] == []
    assert attrs["refills_out_count"] == 0
