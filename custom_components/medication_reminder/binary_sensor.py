"""Binary sensors for the Medication Reminder integration.

- <patient> all doses given : on when every dose scheduled today is given.
- <patient> needs attention  : problem sensor, on (red) when a dose is overdue.

Both consider only doses scheduled for the current medication day (any schedule
type). That day rolls over at the patient's daily reset time, not midnight, so a
dose left un-given late at night keeps counting until the reset time passes.
"""

from __future__ import annotations

from datetime import date, datetime, timedelta
from typing import Any

import homeassistant.util.dt as dt_util
from homeassistant.components.binary_sensor import (
    BinarySensorDeviceClass,
    BinarySensorEntity,
)
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import Event, HomeAssistant, callback
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.event import (
    async_track_time_change,
    async_track_time_interval,
)
from homeassistant.helpers.restore_state import RestoreEntity
from homeassistant.util import slugify

from .const import (
    CONF_DOSES,
    active_doses,
    CONF_MEDS,
    CONF_NOTIFY,
    CONF_PATIENT,
    CONF_PATIENT_TYPE,
    CONF_RESET_TIME,
    CONF_SCHEDULE_TYPE,
    CONF_SUPPLIES,
    CONF_SUPPLY_EXPIRY,
    CONF_TIME,
    DEFAULT_PATIENT_TYPE,
    DEFAULT_RESET_TIME,
    DEFAULT_SUPPLY_EXPIRY_WARN_DAYS,
    DOMAIN,
    EVENT_DOSE_LOGGED,
    EVENT_DOSE_UNLOGGED,
    PATIENT_ICONS,
    SCHEDULE_PRN,
    classify_expiries,
    days_until_phrase,
    dose_cap_window_hours,
    dose_handled,
    dose_max_per_day,
    dose_min_interval_hours,
    dose_over_cap,
    dose_too_soon,
    doses_in_window,
    is_due,
    med_day,
    next_dose_allowed,
    next_window_reset,
    prune_window,
    reset_hms,
)

# Re-check the overdue status this often, so it trips on time alone.
_CHECK_INTERVAL = timedelta(seconds=60)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Create the per-patient status sensors."""
    patient = entry.data[CONF_PATIENT]
    patient_type = entry.options.get(CONF_PATIENT_TYPE, DEFAULT_PATIENT_TYPE)
    # The status sensors roll their "day" over at the daily reset time, not
    # midnight, so a late dose keeps nagging until reset.
    reset_time = entry.options.get(CONF_RESET_TIME, DEFAULT_RESET_TIME)
    entities = [
        AllDosesGivenBinarySensor(entry, patient, patient_type, reset_time),
        NeedsAttentionBinarySensor(entry, patient, reset_time),
    ]
    # Only expose the supply-low sensor when supplies are configured.
    supplies = entry.options.get(CONF_SUPPLIES) or []
    if supplies:
        notify_target = entry.options.get(CONF_NOTIFY, "")
        entities.append(SuppliesLowBinarySensor(entry, patient, notify_target))
        # The expiring sensor only appears once at least one supply tracks an
        # expiry date, so supply setups that do not use it get no idle sensor.
        # Editing a supply to add an expiry reloads the entry, which creates it.
        if any(s.get(CONF_SUPPLY_EXPIRY) for s in supplies):
            entities.append(SuppliesExpiringBinarySensor(entry, patient, notify_target))
    # Over-dose guard: one per as-needed (PRN) dose that sets a minimum interval
    # between doses or a daily cap.
    for dose in active_doses(entry.options.get(CONF_DOSES, [])):
        if (dose.get(CONF_SCHEDULE_TYPE) or "") != SCHEDULE_PRN:
            continue
        min_interval = dose_min_interval_hours(dose)
        max_per_day = dose_max_per_day(dose)
        if not (min_interval or max_per_day):
            continue
        entities.append(
            DoseGuardBinarySensor(
                entry,
                patient,
                str(dose[CONF_TIME])[:5],
                str(dose[CONF_MEDS]),
                min_interval,
                max_per_day,
                reset_time,
                dose_cap_window_hours(dose),
            )
        )
    async_add_entities(entities)


class _DoseLookupMixin:
    """Shared helpers to find a patient's dose switches and track changes."""

    _patient: str
    _reset_time: str
    hass: HomeAssistant

    def _doses(self) -> list:
        """This patient's dose switches (matched by attributes)."""
        return [
            s
            for s in self.hass.states.async_all("switch")
            if s.attributes.get("medications") is not None
            and s.attributes.get("patient") == self._patient
        ]

    def _med_day(self) -> date:
        """The current medication day, bounded by the daily reset time rather
        than midnight. Before today's reset boundary we are still on the
        previous day, so a late dose stays "today's"."""
        return med_day(dt_util.now(), self._reset_time)

    def _todays_doses(self) -> list:
        """This patient's doses scheduled for the current medication day.

        A paused (suspended) dose is left out: it is on hold, so it is neither
        pending, overdue, nor counted toward "all doses given"."""
        day = self._med_day()
        return [
            s
            for s in self._doses()
            if is_due(s.attributes, day) and not s.attributes.get("paused")
        ]

    @callback
    def _track_dose_changes(self) -> None:
        """Re-evaluate when one of this patient's dose switches changes."""

        @callback
        def _on_state_changed(event: Event) -> None:
            if not event.data.get("entity_id", "").startswith("switch."):
                return
            new = event.data.get("new_state")
            if new is None or (
                new.attributes.get("patient") == self._patient
                and new.attributes.get("medications") is not None
            ):
                self.async_write_ha_state()

        self.async_on_remove(
            self.hass.bus.async_listen("state_changed", _on_state_changed)
        )


class AllDosesGivenBinarySensor(_DoseLookupMixin, BinarySensorEntity):
    """On when every dose scheduled today for this patient is marked given."""

    _attr_should_poll = False
    _attr_has_entity_name = True

    def __init__(
        self,
        entry: ConfigEntry,
        patient: str,
        patient_type: str,
        reset_time: str,
    ) -> None:
        self._patient = patient
        self._patient_type = patient_type
        self._reset_time = reset_time
        self._attr_name = "All doses given"
        self._attr_unique_id = f"{entry.entry_id}_all_doses_given"
        self._attr_icon = PATIENT_ICONS.get(patient_type, "mdi:check-all")
        self._attr_device_info = {
            "identifiers": {(DOMAIN, entry.entry_id)},
            "name": patient,
            "manufacturer": "Medication Reminder",
        }

    @property
    def is_on(self) -> bool | None:
        doses = self._todays_doses()
        if not doses:
            return None
        # A skipped dose counts as handled for the day, like a given one.
        return all(
            dose_handled(s.state, s.attributes.get("skipped_today")) for s in doses
        )

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        doses = self._todays_doses()
        total = len(doses)
        given = sum(1 for s in doses if s.state == "on")
        skipped = [s for s in doses if s.attributes.get("skipped_today")]
        pending = [
            s.name
            for s in doses
            if not dose_handled(s.state, s.attributes.get("skipped_today"))
        ]
        return {
            "patient": self._patient,
            "patient_type": self._patient_type,
            "total": total,
            "given": given,
            "skipped": len(skipped),
            "skipped_doses": [s.name for s in skipped],
            "remaining": len(pending),
            "pending": pending,
        }

    async def async_added_to_hass(self) -> None:
        await super().async_added_to_hass()
        self._track_dose_changes()


class NeedsAttentionBinarySensor(_DoseLookupMixin, BinarySensorEntity):
    """Problem sensor: on (red) when a dose scheduled today is overdue.

    Re-evaluates every minute (not just on changes), so a dose crossing into
    "overdue" trips it red with no interaction. Fails safe toward "problem"
    rather than a false "all OK".
    """

    _attr_should_poll = False
    _attr_device_class = BinarySensorDeviceClass.PROBLEM
    _attr_has_entity_name = True

    def __init__(self, entry: ConfigEntry, patient: str, reset_time: str) -> None:
        self._patient = patient
        self._reset_time = reset_time
        self._attr_name = "Needs attention"
        self._attr_unique_id = f"{entry.entry_id}_needs_attention"
        self._attr_device_info = {
            "identifiers": {(DOMAIN, entry.entry_id)},
            "name": patient,
            "manufacturer": "Medication Reminder",
        }

    def _overdue(self) -> list:
        """This med-day's doses past their time + nag window and still not
        given. The due time is anchored to the medication day (which may be
        yesterday's date after midnight but before the reset), so a late dose
        stays overdue past midnight until the daily reset."""
        from .const import DEFAULT_NAG_MINUTES

        now = dt_util.now()
        day = self._med_day()
        overdue: list = []
        for s in self._todays_doses():
            if dose_handled(s.state, s.attributes.get("skipped_today")):
                continue  # given or skipped for today -> fine
            nag = s.attributes.get("nag_minutes", DEFAULT_NAG_MINUTES)
            # A relative/interval leg has no fixed clock time: it is due at its
            # computed due_at (previous dose's give time + offset). Until that is
            # set the chain has not reached it, so it is pending, not overdue. The
            # anchor (position 0) is a normal fixed-time dose and uses its time.
            due_at = s.attributes.get("due_at")
            is_leg = (
                s.attributes.get("relative")
                and int(s.attributes.get("chain_position") or 0) > 0
            )
            if is_leg:
                if not due_at:
                    continue  # pending: the previous dose is not taken yet
                due = dt_util.parse_datetime(due_at)
                if due is None:
                    overdue.append(s)
                    continue
                if now >= dt_util.as_local(due) + timedelta(minutes=int(nag)):
                    overdue.append(s)
                continue
            dose_time = s.attributes.get("dose_time")
            try:
                hour, minute = (int(p) for p in str(dose_time).split(":")[:2])
                due = now.replace(
                    year=day.year,
                    month=day.month,
                    day=day.day,
                    hour=hour,
                    minute=minute,
                    second=0,
                    microsecond=0,
                )
                # Snooze only quiets the phone reminder (see the reminder
                # blueprint). The glanceable panel still shows a snoozed-but-not-
                # taken dose as needing attention once past its window, by design.
                if now >= due + timedelta(minutes=int(nag)):
                    overdue.append(s)
            except (ValueError, TypeError, AttributeError):
                # Fail safe: a dose we cannot evaluate is treated as a problem.
                overdue.append(s)
        return overdue

    @property
    def is_on(self) -> bool:
        return bool(self._overdue())

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        overdue = self._overdue()
        return {
            "patient": self._patient,
            "overdue_count": len(overdue),
            "overdue": [s.name for s in overdue],
        }

    async def async_added_to_hass(self) -> None:
        await super().async_added_to_hass()
        self._track_dose_changes()
        self.async_on_remove(
            async_track_time_interval(self.hass, self._handle_interval, _CHECK_INTERVAL)
        )

    @callback
    def _handle_interval(self, _now) -> None:
        self.async_write_ha_state()


class SuppliesLowBinarySensor(BinarySensorEntity):
    """Problem sensor: on (red) when any of this patient's supplies needs
    attention: its units are at or below the reorder threshold, or a tracked
    prescription is out of refills (0 left, time for a new prescription).

    Aggregates the per-medication supply numbers (created by the number
    platform). A supply is "low" when its value is at or below its threshold.
    """

    _attr_should_poll = False
    _attr_device_class = BinarySensorDeviceClass.PROBLEM
    _attr_has_entity_name = True

    def __init__(self, entry: ConfigEntry, patient: str, notify_target: str) -> None:
        self._patient = patient
        self._notify = notify_target
        self._attr_name = "Supplies low"
        self._attr_unique_id = f"{entry.entry_id}_supplies_low"
        self._attr_device_info = {
            "identifiers": {(DOMAIN, entry.entry_id)},
            "name": patient,
            "manufacturer": "Medication Reminder",
        }

    def _supplies(self) -> list:
        """This patient's supply number entities."""
        return [
            s
            for s in self.hass.states.async_all("number")
            if s.attributes.get("patient") == self._patient
            and s.attributes.get("medication") is not None
        ]

    def _low(self) -> list:
        """Supplies at or below their threshold."""
        low = []
        for s in self._supplies():
            threshold = s.attributes.get("threshold")
            if threshold is None:
                continue
            try:
                if float(s.state) <= float(threshold):
                    low.append(s)
            except (ValueError, TypeError):
                continue
        return low

    def _refills_out(self) -> list:
        """Supplies tracking prescription refills that have none left."""
        return [s for s in self._supplies() if s.attributes.get("refills_out") is True]

    @property
    def is_on(self) -> bool:
        return bool(self._low() or self._refills_out())

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        low = self._low()
        out = self._refills_out()

        def _left(state) -> str:
            try:
                return str(int(float(state.state)))
            except (ValueError, TypeError):
                return state.state

        low_list = [f"{s.attributes.get('medication')}: {_left(s)} left" for s in low]
        out_list = [s.attributes.get("medication") for s in out]

        # A single readable line naming what needs attention, so a dashboard
        # markdown card or an external display can show the cause without having
        # to template the lists below. Reads "All supplies OK" when nothing is
        # low, matching the sensor being off.
        parts = []
        if low:
            parts.append(
                "Low: "
                + ", ".join(
                    f"{s.attributes.get('medication')} ({_left(s)} left)" for s in low
                )
            )
        if out_list:
            parts.append("Out of refills: " + ", ".join(out_list))
        reason = ". ".join(parts) + "." if parts else "All supplies OK"

        return {
            "patient": self._patient,
            "notify_service": self._notify,
            "reason": reason,
            "low_count": len(low),
            "low": low_list,
            "refills_out_count": len(out),
            "refills_out": out_list,
        }

    async def async_added_to_hass(self) -> None:
        await super().async_added_to_hass()

        @callback
        def _on_state_changed(event: Event) -> None:
            if not event.data.get("entity_id", "").startswith("number."):
                return
            new = event.data.get("new_state")
            if new is None or (
                new.attributes.get("patient") == self._patient
                and new.attributes.get("medication") is not None
            ):
                self.async_write_ha_state()

        self.async_on_remove(
            self.hass.bus.async_listen("state_changed", _on_state_changed)
        )


class SuppliesExpiringBinarySensor(BinarySensorEntity):
    """Problem sensor: on (red) when any of this patient's supplies is expired
    or within its expiry warning window.

    Reads the per-medication supply numbers' raw ``expiry_date`` /
    ``expiry_warn_days`` attributes and recomputes the status against now on a
    timer, so it trips on the date alone even when a supply is otherwise
    untouched. Mirrors the supplies-low sensor's shape (lists + a reason line).
    """

    _attr_should_poll = False
    _attr_device_class = BinarySensorDeviceClass.PROBLEM
    _attr_has_entity_name = True
    _attr_icon = "mdi:calendar-alert"

    def __init__(self, entry: ConfigEntry, patient: str, notify_target: str) -> None:
        self._patient = patient
        self._notify = notify_target
        self._attr_name = "Supplies expiring"
        self._attr_unique_id = f"{entry.entry_id}_supplies_expiring"
        self._attr_device_info = {
            "identifiers": {(DOMAIN, entry.entry_id)},
            "name": patient,
            "manufacturer": "Medication Reminder",
        }

    def _specs(self) -> list:
        """(medication, expiry_iso, warn_days) for this patient's supplies that
        track an expiry date."""
        specs = []
        for s in self.hass.states.async_all("number"):
            if s.attributes.get("patient") != self._patient:
                continue
            if s.attributes.get("medication") is None:
                continue
            expiry = s.attributes.get("expiry_date")
            if not expiry:
                continue
            specs.append(
                (
                    s.attributes.get("medication"),
                    expiry,
                    s.attributes.get(
                        "expiry_warn_days", DEFAULT_SUPPLY_EXPIRY_WARN_DAYS
                    ),
                )
            )
        return specs

    @property
    def is_on(self) -> bool:
        expired, expiring, _ = classify_expiries(self._specs(), dt_util.now())
        return bool(expired or expiring)

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        expired, expiring, reason = classify_expiries(self._specs(), dt_util.now())
        return {
            "patient": self._patient,
            "notify_service": self._notify,
            "reason": reason,
            "expired_count": len(expired),
            "expired": expired,
            "expiring_count": len(expiring),
            "expiring_soon": [
                f"{med} ({days_until_phrase(days)})" for med, days in expiring
            ],
        }

    async def async_added_to_hass(self) -> None:
        await super().async_added_to_hass()

        @callback
        def _on_state_changed(event: Event) -> None:
            if not event.data.get("entity_id", "").startswith("number."):
                return
            new = event.data.get("new_state")
            if new is None or (
                new.attributes.get("patient") == self._patient
                and new.attributes.get("medication") is not None
            ):
                self.async_write_ha_state()

        self.async_on_remove(
            self.hass.bus.async_listen("state_changed", _on_state_changed)
        )
        # Re-evaluate on the clock too, so an expiry crossing its warn window or
        # lapsing trips the sensor without waiting for a supply state write.
        self.async_on_remove(
            async_track_time_interval(self.hass, self._tick, _CHECK_INTERVAL)
        )

    @callback
    def _tick(self, _now: Any = None) -> None:
        self.async_write_ha_state()


class DoseGuardBinarySensor(RestoreEntity, BinarySensorEntity):
    """Over-dose guard for one as-needed (PRN) dose.

    A `problem` sensor that is on when taking another dose right now would be too
    soon (within the configured minimum interval since the last log) or would
    exceed the cap. It only warns; the Log dose button and the log_dose service
    never block. Restart-safe.

    The cap is measured one of two ways. By default it counts doses since the
    daily reset time (`cap_window_hours == 0`). When a rolling window is set, it
    counts them over a trailing window of that many hours instead, so the cap is
    "no more than max in any N hours". The minimum interval is the same either
    way.
    """

    _attr_should_poll = False
    _attr_has_entity_name = True
    _attr_device_class = BinarySensorDeviceClass.PROBLEM
    _attr_icon = "mdi:timer-alert-outline"

    def __init__(
        self,
        entry: ConfigEntry,
        patient: str,
        time: str,
        meds: str,
        min_interval_hours: float,
        max_per_day: int,
        reset_time: str,
        cap_window_hours: int = 0,
    ) -> None:
        self._patient = patient
        self._meds = meds
        self._min_interval = min_interval_hours
        self._max_per_day = max_per_day
        self._reset_time = reset_time
        self._cap_window = cap_window_hours
        self._rolling = cap_window_hours > 0
        self._last_taken: datetime | None = None
        self._count = 0
        self._period: str | None = None
        self._timestamps: list[datetime] = []
        self._attr_name = f"{meds} dose guard"
        self._attr_unique_id = (
            f"{entry.entry_id}_doseguard_{slugify(time + '_' + meds)}"
        )
        self._attr_device_info = {
            "identifiers": {(DOMAIN, entry.entry_id)},
            "name": patient,
            "manufacturer": "Medication Reminder",
        }

    def _period_key(self) -> str:
        return med_day(dt_util.now(), self._reset_time).isoformat()

    def _roll(self) -> None:
        cur = self._period_key()
        if self._period != cur:
            self._period = cur
            self._count = 0

    def _cap_count(self, now: datetime) -> int:
        """Doses counting toward the cap right now: the trailing-window count
        when a rolling window is set, otherwise the daily count."""
        if self._rolling:
            return doses_in_window(self._timestamps, self._cap_window, now)
        return self._count

    @property
    def is_on(self) -> bool:
        now = dt_util.now()
        return dose_too_soon(
            self._last_taken, self._min_interval, now
        ) or dose_over_cap(self._cap_count(now), self._max_per_day)

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        now = dt_util.now()
        count = self._cap_count(now)
        allowed = next_dose_allowed(self._last_taken, self._min_interval)
        attrs = {
            "patient": self._patient,
            "medications": self._meds,
            "too_soon": dose_too_soon(self._last_taken, self._min_interval, now),
            "over_cap": dose_over_cap(count, self._max_per_day),
            "min_interval_hours": self._min_interval,
            "max_per_day": self._max_per_day,
            "doses_today": count,
            "remaining_today": (
                max(self._max_per_day - count, 0) if self._max_per_day else None
            ),
            "next_allowed": allowed.isoformat() if allowed else None,
            "last_taken": self._last_taken.isoformat() if self._last_taken else None,
            "period": self._period,
        }
        # In rolling mode "doses_today"/"remaining_today" above already carry the
        # window count; add the window specifics and drop the daily period.
        if self._rolling:
            reset = next_window_reset(self._timestamps, self._cap_window, now)
            attrs["period"] = None
            attrs["cap_window_hours"] = self._cap_window
            attrs["next_reset"] = reset.isoformat() if reset else None
            attrs["window_log"] = [t.isoformat() for t in self._timestamps]
        return attrs

    async def async_added_to_hass(self) -> None:
        await super().async_added_to_hass()
        cur = self._period_key()
        last = await self.async_get_last_state()
        if last is not None:
            lt = last.attributes.get("last_taken")
            if lt:
                self._last_taken = dt_util.parse_datetime(lt)
            if self._rolling:
                restored = [
                    dt_util.parse_datetime(x)
                    for x in (last.attributes.get("window_log") or [])
                ]
                self._timestamps = prune_window(
                    restored, self._cap_window, dt_util.now()
                )
            elif last.attributes.get("period") == cur:
                try:
                    self._count = int(last.attributes.get("doses_today") or 0)
                except (ValueError, TypeError):
                    self._count = 0
        self._period = cur
        self.async_on_remove(
            self.hass.bus.async_listen(EVENT_DOSE_LOGGED, self._on_dose_logged)
        )
        self.async_on_remove(
            self.hass.bus.async_listen(EVENT_DOSE_UNLOGGED, self._on_dose_unlogged)
        )
        h, m, s = reset_hms(self._reset_time)
        self.async_on_remove(
            async_track_time_change(
                self.hass, self._on_reset, hour=h, minute=m, second=s
            )
        )
        # Re-check on a timer so "too soon" clears once the interval elapses.
        self.async_on_remove(
            async_track_time_interval(self.hass, self._tick, _CHECK_INTERVAL)
        )

    @callback
    def _on_dose_logged(self, event: Event) -> None:
        data = event.data
        if (
            data.get("patient") != self._patient
            or data.get("medications") != self._meds
        ):
            return
        when = dt_util.as_local(
            dt_util.parse_datetime(data.get("logged_at") or "") or dt_util.now()
        )
        self._last_taken = when
        if self._rolling:
            self._timestamps = prune_window(
                self._timestamps + [when], self._cap_window, dt_util.now()
            )
        else:
            self._roll()
            self._count += 1
        self.async_write_ha_state()

    @callback
    def _on_dose_unlogged(self, event: Event) -> None:
        """Roll the guard back one step when a PRN log is undone.

        Rolling mode drops the matching timestamp from the window; daily mode
        steps the count down (only for a dose in the current period) and
        restores the previous last-taken time, so an accidental log that tripped
        `too_soon` or `over_cap` clears."""
        data = event.data
        if (
            data.get("patient") != self._patient
            or data.get("medications") != self._meds
        ):
            return
        removed = dt_util.parse_datetime(data.get("logged_at") or "")
        if self._rolling:
            ts = list(self._timestamps)
            target = dt_util.as_local(removed) if removed else None
            if target in ts:
                ts.remove(target)
            elif ts:
                ts.pop()  # fall back to dropping the most recent
            self._timestamps = prune_window(ts, self._cap_window, dt_util.now())
            self._last_taken = self._timestamps[-1] if self._timestamps else None
        else:
            self._roll()
            if (
                removed is not None
                and med_day(dt_util.as_local(removed), self._reset_time).isoformat()
                == self._period
            ):
                self._count = max(self._count - 1, 0)
            prev = dt_util.parse_datetime(data.get("previous_logged_at") or "")
            self._last_taken = dt_util.as_local(prev) if prev else None
        self.async_write_ha_state()

    @callback
    def _on_reset(self, _now: datetime) -> None:
        # The rolling window self-prunes; only the daily counter resets here.
        if self._rolling:
            return
        self._period = self._period_key()
        self._count = 0
        self.async_write_ha_state()

    @callback
    def _tick(self, _now: datetime) -> None:
        if self._rolling:
            self._timestamps = prune_window(
                self._timestamps, self._cap_window, dt_util.now()
            )
        self.async_write_ha_state()
