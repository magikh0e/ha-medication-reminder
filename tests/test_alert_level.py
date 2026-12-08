"""Per-patient reminder urgency (#78).

The integration stores `alert_level` in the config entry's options (a reminder
setting, like notify/nag/time_format) and the dose switch exposes it as an
`alert_level` attribute. The reminder blueprint reads that attribute to set the
notification's push urgency. These check the attribute flows through, and
defaults to "default" when the option is absent (existing setups unchanged).
"""

from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest

from entity_test_support import load_entities


@pytest.fixture
def modules():
    with load_entities("switch") as loaded:
        yield loaded


def make_dose(modules, options_extra):
    record = {
        "time": "08:00",
        "meds": "Aspirin",
        "days": list(modules.switch.DEFAULT_DAYS),
    }
    entry = SimpleNamespace(entry_id="e", options={"doses": [record], **options_extra})
    return modules.switch.MedicationDoseSwitch(
        entry, "Pat", "person", "", 45, 15, "12h", record, {}, AsyncMock()
    )


def test_alert_level_flows_to_the_attribute(modules):
    for level in ("default", "time_sensitive", "critical"):
        sw = make_dose(modules, {"alert_level": level})
        assert sw.extra_state_attributes["alert_level"] == level


def test_alert_level_defaults_when_option_absent(modules):
    # An entry saved before this feature has no alert_level: must read "default"
    # so the reminder stays a plain notification (no behaviour change).
    sw = make_dose(modules, {})
    assert sw.extra_state_attributes["alert_level"] == "default"
