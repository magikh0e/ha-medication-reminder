"""Small shared helpers used across more than one entity platform.

Kept out of const.py so const.py stays importable without Home Assistant (its
pure helpers are unit-tested in isolation). Anything here may touch `hass`.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from homeassistant.helpers import entity_registry as er

from .const import DOMAIN

if TYPE_CHECKING:
    from homeassistant.core import HomeAssistant


def read_amount_number(hass: HomeAssistant, amount_unique_id: str) -> float | None:
    """The current value of a dose's amount-input number, by its unique id.

    Returns None when the number does not exist or is unavailable, so a caller
    can fall back to the configured amount. Shared by the dose switch's
    mark-time read and the Log dose button's log-time read so the two cannot
    drift apart.
    """
    registry = er.async_get(hass)
    amount_eid = registry.async_get_entity_id("number", DOMAIN, amount_unique_id)
    if not amount_eid:
        return None
    state = hass.states.get(amount_eid)
    if state is None:
        return None
    try:
        return max(0.0, float(state.state))
    except (TypeError, ValueError):
        return None
