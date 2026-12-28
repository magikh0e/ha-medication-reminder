"""Config and options flow for the Medication Reminder integration."""

from __future__ import annotations

from typing import Any

import voluptuous as vol

from homeassistant import config_entries
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers import (
    config_validation as cv,
    entity_registry as er,
    selector,
)
from homeassistant.util import dt as dt_util, slugify

from .const import (
    CONF_ANCHOR_DATE,
    CONF_ARCHIVED,
    CONF_ARCHIVED_AT,
    CONF_ARCHIVED_REASON,
    ALERT_LEVEL_CRITICAL,
    ALERT_LEVEL_DEFAULT,
    ALERT_LEVEL_TIME_SENSITIVE,
    CONF_ALERT_LEVEL,
    CONF_CAP_WINDOW_HOURS,
    CONF_CYCLE_OFF,
    CONF_ASK_UNITS,
    CONF_CYCLE_ON,
    CONF_DAYS,
    CONF_DOSES,
    CONF_DOSE_UNITS,
    CONF_END_DATE,
    CONF_EXTRA_TIMES,
    CONF_INTERVAL_DAYS,
    CONF_MAX_PER_DAY,
    CONF_MED_BRAND,
    CONF_MED_DOSAGE,
    CONF_MED_FULL_NAME,
    CONF_MED_NAME,
    CONF_MED_PRESCRIBED_FOR,
    CONF_MED_STRENGTH,
    CONF_MEDICATIONS,
    CONF_MEDS,
    CONF_MIN_INTERVAL_HOURS,
    CONF_MONTH_DAYS,
    CONF_NAG_INTERVAL,
    CONF_NAG_MINUTES,
    CONF_NOTIFY,
    CONF_PATIENT,
    CONF_PATIENT_TYPE,
    CONF_PAUSE_SWITCHES,
    CONF_PLAN_VIEW,
    CONF_RELATIVE_COUNT,
    CONF_RELATIVE_OFFSET_HOURS,
    CONF_STREAK,
    CONF_RESET_TIME,
    CONF_SCHEDULE_TYPE,
    CONF_SKIP_BUTTONS,
    CONF_SUPPLIES,
    CONF_SUPPLY_COST,
    CONF_SUPPLY_EXPIRY,
    CONF_SUPPLY_EXPIRY_WARN_DAYS,
    CONF_SUPPLY_LOT,
    CONF_SUPPLY_MED,
    CONF_SUPPLY_PER_DOSE,
    CONF_SUPPLY_REFILLS,
    CONF_SUPPLY_REFILL_ADD,
    CONF_SUPPLY_REFILL_TO,
    CONF_SUPPLY_THRESHOLD,
    CONF_SUPPLY_UNIT,
    CONF_SUPPLY_UNITS,
    CONF_TIME,
    CONF_TIME_FORMAT,
    DEFAULT_ASK_UNITS,
    DEFAULT_CYCLE_OFF,
    DEFAULT_CYCLE_ON,
    DEFAULT_DAYS,
    DEFAULT_DOSE_UNITS,
    DEFAULT_INTERVAL_DAYS,
    DEFAULT_CAP_WINDOW_HOURS,
    DEFAULT_MAX_PER_DAY,
    DEFAULT_MIN_INTERVAL_HOURS,
    DEFAULT_MONTH_DAYS,
    DEFAULT_NAG_INTERVAL,
    DEFAULT_NAG_MINUTES,
    DEFAULT_PATIENT_TYPE,
    DEFAULT_RELATIVE_COUNT,
    DEFAULT_RELATIVE_OFFSET_HOURS,
    DEFAULT_RESET_TIME,
    DEFAULT_PAUSE_SWITCHES,
    DEFAULT_STREAK,
    DEFAULT_PLAN_VIEW,
    DEFAULT_SKIP_BUTTONS,
    DEFAULT_SCHEDULE_TYPE,
    DEFAULT_SUPPLY_COST,
    DEFAULT_SUPPLY_EXPIRY_WARN_DAYS,
    DEFAULT_SUPPLY_PER_DOSE,
    DEFAULT_SUPPLY_REFILLS,
    DEFAULT_SUPPLY_REFILL_ADD,
    DEFAULT_SUPPLY_REFILL_TO,
    DEFAULT_SUPPLY_THRESHOLD,
    DEFAULT_ALERT_LEVEL,
    DEFAULT_SUPPLY_UNITS,
    DEFAULT_TIME_FORMAT,
    DOMAIN,
    SCHEDULE_CYCLE,
    SCHEDULE_INTERVAL,
    SCHEDULE_MONTHLY,
    SCHEDULE_PRN,
    SCHEDULE_RELATIVE,
    SUPPLY_UNITS,
    dose_max_per_day,
    dose_min_interval_hours,
    expand_dose_times,
    partial_skip_meds,
    relative_count,
    split_medications,
)


def _notify_selector(hass: HomeAssistant) -> selector.SelectSelector:
    """Dropdown of available notify services (groups + per-device)."""
    services = sorted(hass.services.async_services().get("notify", {}))
    return selector.SelectSelector(
        selector.SelectSelectorConfig(
            options=services,
            mode=selector.SelectSelectorMode.DROPDOWN,
            custom_value=True,
        )
    )


def _type_selector() -> selector.SelectSelector:
    """Dropdown of patient types (drives the patient icon)."""
    return selector.SelectSelector(
        selector.SelectSelectorConfig(
            options=[
                {"value": "person", "label": "Person"},
                {"value": "dog", "label": "Dog"},
                {"value": "cat", "label": "Cat"},
                {"value": "bird", "label": "Bird"},
                {"value": "rabbit", "label": "Rabbit"},
                {"value": "other", "label": "Other"},
            ],
            mode=selector.SelectSelectorMode.DROPDOWN,
        )
    )


def _time_format_selector() -> selector.SelectSelector:
    """12-hour vs 24-hour display for dose times in entity names."""
    return selector.SelectSelector(
        selector.SelectSelectorConfig(
            options=[
                {"value": "12h", "label": "12-hour (2:00 PM)"},
                {"value": "24h", "label": "24-hour (14:00)"},
            ],
            mode=selector.SelectSelectorMode.DROPDOWN,
        )
    )


def _alert_level_selector() -> selector.SelectSelector:
    """How hard this patient's reminders push through silent / Do Not Disturb.

    The reminder blueprint reads this and sets the notification's iOS
    interruption-level and Android channel/importance accordingly.
    """
    return selector.SelectSelector(
        selector.SelectSelectorConfig(
            options=[
                {
                    "value": ALERT_LEVEL_DEFAULT,
                    "label": "Default (normal notification)",
                },
                {
                    "value": ALERT_LEVEL_TIME_SENSITIVE,
                    "label": "Time-sensitive (plays a sound, breaks through)",
                },
                {
                    "value": ALERT_LEVEL_CRITICAL,
                    "label": "Critical (overrides silent & Do Not Disturb)",
                },
            ],
            mode=selector.SelectSelectorMode.DROPDOWN,
        )
    )


def _days_selector() -> selector.SelectSelector:
    """Multi-select of the days of the week a dose applies to."""
    return selector.SelectSelector(
        selector.SelectSelectorConfig(
            options=[
                {"value": "mon", "label": "Monday"},
                {"value": "tue", "label": "Tuesday"},
                {"value": "wed", "label": "Wednesday"},
                {"value": "thu", "label": "Thursday"},
                {"value": "fri", "label": "Friday"},
                {"value": "sat", "label": "Saturday"},
                {"value": "sun", "label": "Sunday"},
            ],
            multiple=True,
            mode=selector.SelectSelectorMode.LIST,
        )
    )


def _schedule_type_selector() -> selector.SelectSelector:
    """Dropdown: day-of-week schedule vs every-N-days."""
    return selector.SelectSelector(
        selector.SelectSelectorConfig(
            options=[
                {"value": "weekdays", "label": "On chosen days of the week"},
                {"value": "interval", "label": "Every N days"},
                {"value": "cycle", "label": "On/off cycle (X days on, Y days off)"},
                {"value": "monthly", "label": "Monthly (on chosen days of the month)"},
                {
                    "value": "relative",
                    "label": "Relative/interval (N a day, each timed from the last)",
                },
                {
                    "value": "prn",
                    "label": "As needed (PRN) - no schedule, no reminders",
                },
            ],
            mode=selector.SelectSelectorMode.DROPDOWN,
        )
    )


def _month_days_selector() -> selector.SelectSelector:
    """Multi-select of days of the month (1-31) for a monthly schedule.

    A day past a given month's length (e.g. 31 in February) is clamped to the
    last day at scheduling time, so a monthly dose is never skipped.
    """
    return selector.SelectSelector(
        selector.SelectSelectorConfig(
            options=[{"value": str(d), "label": str(d)} for d in range(1, 32)],
            multiple=True,
            mode=selector.SelectSelectorMode.DROPDOWN,
        )
    )


def _interval_selector() -> selector.NumberSelector:
    """Whole-number box for the every-N-days interval."""
    return selector.NumberSelector(
        selector.NumberSelectorConfig(
            min=1,
            max=365,
            step=1,
            mode=selector.NumberSelectorMode.BOX,
            unit_of_measurement="days",
        )
    )


def _cycle_selector(low: int) -> selector.NumberSelector:
    """Whole-number box for an on/off cycle's day counts."""
    return selector.NumberSelector(
        selector.NumberSelectorConfig(
            min=low,
            max=365,
            step=1,
            mode=selector.NumberSelectorMode.BOX,
            unit_of_measurement="days",
        )
    )


def _relative_offset_selector() -> selector.NumberSelector:
    """Hours between one relative/interval dose and the next."""
    return selector.NumberSelector(
        selector.NumberSelectorConfig(
            min=0.5,
            max=24,
            step=0.5,
            mode=selector.NumberSelectorMode.BOX,
            unit_of_measurement="hours",
        )
    )


def _relative_count_selector() -> selector.NumberSelector:
    """How many doses a day a relative/interval chain has (2 or more)."""
    return selector.NumberSelector(
        selector.NumberSelectorConfig(
            min=2,
            max=12,
            step=1,
            mode=selector.NumberSelectorMode.BOX,
            unit_of_measurement="doses",
        )
    )


def _min_interval_selector() -> selector.NumberSelector:
    """Hours between as-needed doses for the over-dose guard (0 = no limit)."""
    return selector.NumberSelector(
        selector.NumberSelectorConfig(
            min=0,
            max=48,
            step=0.5,
            mode=selector.NumberSelectorMode.BOX,
            unit_of_measurement="hours",
        )
    )


def _max_per_day_selector() -> selector.NumberSelector:
    """Daily cap on as-needed doses for the over-dose guard (0 = no limit)."""
    return selector.NumberSelector(
        selector.NumberSelectorConfig(
            min=0,
            max=24,
            step=1,
            mode=selector.NumberSelectorMode.BOX,
            unit_of_measurement="doses",
        )
    )


def _cap_window_selector() -> selector.NumberSelector:
    """How the cap is measured: 0 counts per day (reset time), a positive value
    counts over a rolling window of that many hours instead."""
    return selector.NumberSelector(
        selector.NumberSelectorConfig(
            min=0,
            max=168,
            step=1,
            mode=selector.NumberSelectorMode.BOX,
            unit_of_measurement="hours",
        )
    )


def _minutes_selector(low: int, high: int) -> selector.NumberSelector:
    """A minutes number box in steps of 5."""
    return selector.NumberSelector(
        selector.NumberSelectorConfig(
            min=low,
            max=high,
            step=5,
            mode=selector.NumberSelectorMode.BOX,
            unit_of_measurement="min",
        )
    )


def _count_selector() -> selector.NumberSelector:
    """A whole-number box for supply counts (pills/doses on hand)."""
    return selector.NumberSelector(
        selector.NumberSelectorConfig(
            min=0,
            max=9999,
            step=1,
            mode=selector.NumberSelectorMode.BOX,
        )
    )


def _cost_selector() -> selector.NumberSelector:
    """A money box for the per-unit cost (0 = do not track cost)."""
    return selector.NumberSelector(
        selector.NumberSelectorConfig(
            min=0,
            step=0.01,
            mode=selector.NumberSelectorMode.BOX,
        )
    )


def _unit_selector() -> selector.SelectSelector:
    """A dropdown of common medication units/forms, with a custom value allowed."""
    return selector.SelectSelector(
        selector.SelectSelectorConfig(
            options=list(SUPPLY_UNITS),
            mode=selector.SelectSelectorMode.DROPDOWN,
            custom_value=True,
        )
    )


def _amount_selector() -> selector.NumberSelector:
    """A box for a units-consumed amount, allowing halves/quarters (e.g. 0.5)."""
    return selector.NumberSelector(
        selector.NumberSelectorConfig(
            min=0,
            max=99,
            step=0.25,
            mode=selector.NumberSelectorMode.BOX,
        )
    )


def _date_selector() -> selector.DateSelector:
    """A date picker for a supply's expiry; yields an ISO date string."""
    return selector.DateSelector()


def _lot_selector() -> selector.TextSelector:
    """A free-text box for a supply's batch/LOT identifier."""
    return selector.TextSelector()


def _warn_days_selector() -> selector.NumberSelector:
    """A whole-day box for how far ahead of expiry to start warning."""
    return selector.NumberSelector(
        selector.NumberSelectorConfig(
            min=0,
            max=365,
            step=1,
            mode=selector.NumberSelectorMode.BOX,
        )
    )


class MedicationReminderConfigFlow(config_entries.ConfigFlow, domain=DOMAIN):
    """Initial flow: one config entry per patient (pet or person)."""

    VERSION = 1

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> config_entries.ConfigFlowResult:
        """Ask for the patient's name, type, and who to notify."""
        errors: dict[str, str] = {}
        if user_input is not None:
            patient = user_input[CONF_PATIENT].strip()
            await self.async_set_unique_id(patient.lower())
            self._abort_if_unique_id_configured()
            return self.async_create_entry(
                title=patient,
                data={CONF_PATIENT: patient},
                options={
                    CONF_DOSES: [],
                    CONF_PATIENT_TYPE: user_input[CONF_PATIENT_TYPE],
                    CONF_NOTIFY: str(user_input[CONF_NOTIFY]).removeprefix("notify."),
                    CONF_RESET_TIME: DEFAULT_RESET_TIME,
                    CONF_NAG_MINUTES: DEFAULT_NAG_MINUTES,
                    CONF_NAG_INTERVAL: DEFAULT_NAG_INTERVAL,
                    CONF_TIME_FORMAT: DEFAULT_TIME_FORMAT,
                    CONF_ALERT_LEVEL: DEFAULT_ALERT_LEVEL,
                },
            )
        schema = vol.Schema(
            {
                vol.Required(CONF_PATIENT): str,
                vol.Required(
                    CONF_PATIENT_TYPE, default=DEFAULT_PATIENT_TYPE
                ): _type_selector(),
                vol.Required(CONF_NOTIFY): _notify_selector(self.hass),
            }
        )
        return self.async_show_form(step_id="user", data_schema=schema, errors=errors)

    @staticmethod
    @callback
    def async_get_options_flow(
        config_entry: config_entries.ConfigEntry,
    ) -> "MedicationReminderOptionsFlow":
        return MedicationReminderOptionsFlow(config_entry)


class MedicationReminderOptionsFlow(config_entries.OptionsFlow):
    """Add or remove doses, and change reminder settings."""

    def __init__(self, config_entry: config_entries.ConfigEntry) -> None:
        self._entry = config_entry
        self._edit_index: int | None = None
        self._edit_med_name: str | None = None
        self._edit_supply_med: str | None = None

    async def async_step_init(
        self, user_input: dict[str, Any] | None = None
    ) -> config_entries.ConfigFlowResult:
        """Top menu, grouped into submenus to keep it short."""
        return self.async_show_menu(
            step_id="init",
            menu_options=["doses", "supplies", "med_details", "settings"],
        )

    async def async_step_doses(
        self, user_input: dict[str, Any] | None = None
    ) -> config_entries.ConfigFlowResult:
        return self.async_show_menu(
            step_id="doses",
            menu_options=[
                "add_dose",
                "edit_dose",
                "remove_dose",
                "archive_dose",
                "restore_dose",
            ],
        )

    async def async_step_supplies(
        self, user_input: dict[str, Any] | None = None
    ) -> config_entries.ConfigFlowResult:
        return self.async_show_menu(
            step_id="supplies",
            menu_options=["add_supply", "edit_supply", "remove_supply"],
        )

    async def async_step_med_details(
        self, user_input: dict[str, Any] | None = None
    ) -> config_entries.ConfigFlowResult:
        return self.async_show_menu(
            step_id="med_details",
            menu_options=["medication_detail", "edit_medication", "remove_medication"],
        )

    async def async_step_add_dose(
        self, user_input: dict[str, Any] | None = None
    ) -> config_entries.ConfigFlowResult:
        """Add one dose: a time, the medications, and how it repeats.

        Schedule type "weekdays" uses the days picker (the default, unchanged
        behaviour); "interval" uses every-N-days from a start date; "cycle"
        uses X days on / Y days off from a start date; "prn" is as-needed with
        no schedule (never reminds, logged manually); "monthly" fires on chosen
        days of the month. The fields for the other types are ignored on save.
        """
        if user_input is not None:
            base = self._dose_from_input(user_input)
            # One dose per time: the primary time plus any extra times entered.
            times, invalid = expand_dose_times(
                user_input.get(CONF_TIME), user_input.get(CONF_EXTRA_TIMES)
            )
            new_doses = [{**base, CONF_TIME: t} for t in times]
            error = None
            if invalid or not new_doses:
                error = "invalid_time"
            elif self._end_before_start(user_input):
                error = "end_before_start"
            elif any(self._dose_key_exists(d) for d in new_doses):
                error = "duplicate_dose"
            if error:
                return self.async_show_form(
                    step_id="add_dose",
                    data_schema=self._dose_schema(user_input, allow_multi=True),
                    errors={"base": error},
                )
            options = dict(self._entry.options)
            doses = list(options.get(CONF_DOSES, []))
            doses.extend(new_doses)
            options[CONF_DOSES] = doses
            return self.async_create_entry(title="", data=options)
        return self.async_show_form(
            step_id="add_dose", data_schema=self._dose_schema({}, allow_multi=True)
        )

    def _dose_key_exists(
        self, dose: dict[str, Any], skip_index: int | None = None
    ) -> bool:
        """Whether another dose already has this dose's time + medications (which
        would collide on the same switch entity id). skip_index ignores the dose
        being edited."""

        def key(d: dict[str, Any]) -> str:
            return slugify(
                str(d.get(CONF_TIME, ""))[:5] + "_" + str(d.get(CONF_MEDS, ""))
            )

        target = key(dose)
        for i, d in enumerate(self._entry.options.get(CONF_DOSES, [])):
            if i != skip_index and key(d) == target:
                return True
        return False

    @staticmethod
    def _dose_from_input(user_input: dict[str, Any]) -> dict[str, Any]:
        """Build a dose record from the add/edit form input. Fields for schedule
        types other than the chosen one are ignored."""
        stype = user_input.get(CONF_SCHEDULE_TYPE, DEFAULT_SCHEDULE_TYPE)
        dose = {
            CONF_TIME: str(user_input[CONF_TIME])[:5],
            CONF_MEDS: user_input[CONF_MEDS],
            CONF_SCHEDULE_TYPE: stype,
            CONF_DOSE_UNITS: float(user_input.get(CONF_DOSE_UNITS, 0) or 0),
            CONF_ASK_UNITS: bool(user_input.get(CONF_ASK_UNITS, False)),
        }
        if stype == SCHEDULE_INTERVAL:
            dose[CONF_INTERVAL_DAYS] = int(
                user_input.get(CONF_INTERVAL_DAYS, DEFAULT_INTERVAL_DAYS)
            )
            dose[CONF_DAYS] = list(DEFAULT_DAYS)
        elif stype == SCHEDULE_CYCLE:
            dose[CONF_CYCLE_ON] = int(user_input.get(CONF_CYCLE_ON, DEFAULT_CYCLE_ON))
            dose[CONF_CYCLE_OFF] = int(
                user_input.get(CONF_CYCLE_OFF, DEFAULT_CYCLE_OFF)
            )
            dose[CONF_DAYS] = list(DEFAULT_DAYS)
        elif stype == SCHEDULE_MONTHLY:
            dose[CONF_MONTH_DAYS] = [
                int(d) for d in (user_input.get(CONF_MONTH_DAYS) or DEFAULT_MONTH_DAYS)
            ]
            dose[CONF_DAYS] = list(DEFAULT_DAYS)
        elif stype == SCHEDULE_RELATIVE:
            # N doses a day, the first at the chosen time (the anchor), each later
            # one timed from when the previous was taken. Runs on the chosen days;
            # ask-for-amount is not offered here (legs share the chain's amount).
            dose[CONF_RELATIVE_COUNT] = int(
                user_input.get(CONF_RELATIVE_COUNT, DEFAULT_RELATIVE_COUNT)
            )
            dose[CONF_RELATIVE_OFFSET_HOURS] = float(
                user_input.get(
                    CONF_RELATIVE_OFFSET_HOURS, DEFAULT_RELATIVE_OFFSET_HOURS
                )
            )
            dose[CONF_DAYS] = user_input.get(CONF_DAYS) or list(DEFAULT_DAYS)
            dose[CONF_ASK_UNITS] = False
        elif stype == SCHEDULE_PRN:
            # As needed: no schedule fields. days are ignored by is_due() for PRN,
            # but keep the key present for a uniform dose shape. The over-dose
            # guard (min interval / max per day) applies here.
            dose[CONF_DAYS] = list(DEFAULT_DAYS)
            dose[CONF_MIN_INTERVAL_HOURS] = float(
                user_input.get(CONF_MIN_INTERVAL_HOURS, DEFAULT_MIN_INTERVAL_HOURS)
            )
            dose[CONF_MAX_PER_DAY] = int(
                user_input.get(CONF_MAX_PER_DAY, DEFAULT_MAX_PER_DAY)
            )
            dose[CONF_CAP_WINDOW_HOURS] = int(
                user_input.get(CONF_CAP_WINDOW_HOURS, DEFAULT_CAP_WINDOW_HOURS)
            )
        else:
            dose[CONF_DAYS] = user_input.get(CONF_DAYS) or list(DEFAULT_DAYS)
        # Start date (anchor): honoured as a universal "no reminders before this
        # date" by is_due for every scheduled type. For interval and cycle it is
        # also the cadence origin, so there it defaults to today when left blank;
        # for daily/weekly and monthly it is stored only when a date is given.
        if stype in (SCHEDULE_INTERVAL, SCHEDULE_CYCLE):
            dose[CONF_ANCHOR_DATE] = str(
                user_input.get(CONF_ANCHOR_DATE) or dt_util.now().date().isoformat()
            )[:10]
        elif stype != SCHEDULE_PRN:
            anchor = user_input.get(CONF_ANCHOR_DATE)
            if anchor:
                dose[CONF_ANCHOR_DATE] = str(anchor)[:10]
        # Optional end date: a universal "no reminders after this date", stored for
        # any scheduled type when given (PRN has no schedule to end).
        if stype != SCHEDULE_PRN:
            end = user_input.get(CONF_END_DATE)
            if end:
                dose[CONF_END_DATE] = str(end)[:10]
        return dose

    @staticmethod
    def _end_before_start(user_input: dict[str, Any]) -> bool:
        """True if an end date is set and falls before the start date."""
        anchor = user_input.get(CONF_ANCHOR_DATE)
        end = user_input.get(CONF_END_DATE)
        return bool(anchor and end and str(end)[:10] < str(anchor)[:10])

    def _dose_schema(self, d: dict[str, Any], allow_multi: bool = False) -> vol.Schema:
        """The add/edit dose form, pre-filled from dose d (empty d = defaults).

        ``allow_multi`` (the add flow only) adds an optional "additional times"
        field, so one trip through the form can create the same dose at several
        times. Editing stays one time per dose."""

        def _val(key: str, fallback: Any) -> Any:
            v = d.get(key)
            return fallback if v is None else v

        time_marker = (
            vol.Required(CONF_TIME, default=str(d[CONF_TIME])[:5])
            if d.get(CONF_TIME)
            else vol.Required(CONF_TIME)
        )
        meds_marker = (
            vol.Required(CONF_MEDS, default=d[CONF_MEDS])
            if d.get(CONF_MEDS)
            else vol.Required(CONF_MEDS)
        )
        # Optional start date: pre-filled only when the dose already has one, so a
        # new dose leaves it blank (no start constraint) instead of defaulting to
        # today, which looked like the chosen date reverting.
        anchor_marker = (
            vol.Optional(CONF_ANCHOR_DATE, default=str(d[CONF_ANCHOR_DATE])[:10])
            if d.get(CONF_ANCHOR_DATE)
            else vol.Optional(CONF_ANCHOR_DATE)
        )
        # Optional end date: pre-filled only when set; blank leaves no end.
        end_marker = (
            vol.Optional(CONF_END_DATE, default=str(d[CONF_END_DATE])[:10])
            if d.get(CONF_END_DATE)
            else vol.Optional(CONF_END_DATE)
        )
        extra_marker = (
            vol.Optional(CONF_EXTRA_TIMES, default=str(d[CONF_EXTRA_TIMES]))
            if d.get(CONF_EXTRA_TIMES)
            else vol.Optional(CONF_EXTRA_TIMES)
        )
        schema: dict[Any, Any] = {
            time_marker: selector.TimeSelector(),
            meds_marker: selector.TextSelector(),
            vol.Required(
                CONF_SCHEDULE_TYPE,
                default=_val(CONF_SCHEDULE_TYPE, DEFAULT_SCHEDULE_TYPE),
            ): _schedule_type_selector(),
            vol.Required(
                CONF_DAYS, default=list(_val(CONF_DAYS, DEFAULT_DAYS))
            ): _days_selector(),
            vol.Optional(
                CONF_INTERVAL_DAYS,
                default=int(_val(CONF_INTERVAL_DAYS, DEFAULT_INTERVAL_DAYS)),
            ): _interval_selector(),
            vol.Optional(
                CONF_CYCLE_ON, default=int(_val(CONF_CYCLE_ON, DEFAULT_CYCLE_ON))
            ): _cycle_selector(1),
            vol.Optional(
                CONF_CYCLE_OFF, default=int(_val(CONF_CYCLE_OFF, DEFAULT_CYCLE_OFF))
            ): _cycle_selector(0),
            anchor_marker: selector.DateSelector(),
            end_marker: selector.DateSelector(),
            vol.Optional(
                CONF_MONTH_DAYS,
                default=[str(x) for x in _val(CONF_MONTH_DAYS, DEFAULT_MONTH_DAYS)],
            ): _month_days_selector(),
            vol.Optional(
                CONF_RELATIVE_COUNT,
                default=int(_val(CONF_RELATIVE_COUNT, DEFAULT_RELATIVE_COUNT)),
            ): _relative_count_selector(),
            vol.Optional(
                CONF_RELATIVE_OFFSET_HOURS,
                default=float(
                    _val(CONF_RELATIVE_OFFSET_HOURS, DEFAULT_RELATIVE_OFFSET_HOURS)
                ),
            ): _relative_offset_selector(),
            vol.Optional(
                CONF_MIN_INTERVAL_HOURS,
                default=float(
                    _val(CONF_MIN_INTERVAL_HOURS, DEFAULT_MIN_INTERVAL_HOURS)
                ),
            ): _min_interval_selector(),
            vol.Optional(
                CONF_MAX_PER_DAY,
                default=int(_val(CONF_MAX_PER_DAY, DEFAULT_MAX_PER_DAY)),
            ): _max_per_day_selector(),
            vol.Optional(
                CONF_CAP_WINDOW_HOURS,
                default=int(_val(CONF_CAP_WINDOW_HOURS, DEFAULT_CAP_WINDOW_HOURS)),
            ): _cap_window_selector(),
            vol.Optional(
                CONF_DOSE_UNITS,
                default=float(_val(CONF_DOSE_UNITS, DEFAULT_DOSE_UNITS)),
            ): _amount_selector(),
            vol.Optional(
                CONF_ASK_UNITS,
                default=bool(_val(CONF_ASK_UNITS, DEFAULT_ASK_UNITS)),
            ): selector.BooleanSelector(),
        }
        if allow_multi:
            # Add the additional-times field right after the time field.
            ordered: dict[Any, Any] = {}
            for key, val in schema.items():
                ordered[key] = val
                if key is time_marker:
                    ordered[extra_marker] = selector.TextSelector()
            schema = ordered
        return vol.Schema(schema)

    async def async_step_remove_dose(
        self, user_input: dict[str, Any] | None = None
    ) -> config_entries.ConfigFlowResult:
        """Pick existing doses to remove."""
        doses = list(self._entry.options.get(CONF_DOSES, []))
        if user_input is not None:
            remove = set(user_input.get("remove", []))
            for i, dose in enumerate(doses):
                if str(i) in remove:
                    self._prune_dose_entity(dose)
            options = dict(self._entry.options)
            options[CONF_DOSES] = [
                d for i, d in enumerate(doses) if str(i) not in remove
            ]
            return self.async_create_entry(title="", data=options)
        choices = {
            str(i): f"{d[CONF_TIME]} - {d[CONF_MEDS]}" for i, d in enumerate(doses)
        }
        schema = vol.Schema(
            {vol.Optional("remove", default=[]): cv.multi_select(choices)}
        )
        return self.async_show_form(step_id="remove_dose", data_schema=schema)

    async def async_step_archive_dose(
        self, user_input: dict[str, Any] | None = None
    ) -> config_entries.ConfigFlowResult:
        """Archive a dose: take it out of the active set but keep its config.

        The dose's entities are pruned (like Remove) so none linger as
        "unavailable", but the dose stays in the stored list flagged as archived,
        with an optional reason and the time it was archived, so Restore can bring
        it back in one step. Supplies are untouched: an archived dose's medication
        keeps its stock count, and (because the dose stays in the list) it still
        satisfies the supply-matches-a-dose check.
        """
        doses = list(self._entry.options.get(CONF_DOSES, []))
        active = [(i, d) for i, d in enumerate(doses) if not d.get(CONF_ARCHIVED)]
        if not active:
            return self.async_abort(reason="no_active_doses")
        if user_input is not None:
            idx = int(user_input["dose"])
            reason = str(user_input.get(CONF_ARCHIVED_REASON, "") or "").strip()
            dose = dict(doses[idx])
            # Declutter first: remove the dose's entities so the reload does not
            # leave them behind as "unavailable". Restore recreates them.
            self._prune_dose_entity(dose)
            dose[CONF_ARCHIVED] = True
            dose[CONF_ARCHIVED_AT] = dt_util.now().isoformat()
            if reason:
                dose[CONF_ARCHIVED_REASON] = reason
            else:
                dose.pop(CONF_ARCHIVED_REASON, None)
            doses[idx] = dose
            options = dict(self._entry.options)
            options[CONF_DOSES] = doses
            return self.async_create_entry(title="", data=options)
        choices = [
            {"value": str(i), "label": f"{d[CONF_TIME]} - {d[CONF_MEDS]}"}
            for i, d in active
        ]
        schema = vol.Schema(
            {
                vol.Required("dose"): selector.SelectSelector(
                    selector.SelectSelectorConfig(
                        options=choices,
                        mode=selector.SelectSelectorMode.DROPDOWN,
                    )
                ),
                vol.Optional(CONF_ARCHIVED_REASON): selector.TextSelector(),
            }
        )
        return self.async_show_form(step_id="archive_dose", data_schema=schema)

    async def async_step_restore_dose(
        self, user_input: dict[str, Any] | None = None
    ) -> config_entries.ConfigFlowResult:
        """Restore an archived dose back into the active set.

        Clears the archive flags; the options-flow reload recreates the dose's
        entities. The existing duplicate-slug guard already counts archived doses,
        so a colliding active dose could never have been added meanwhile.
        """
        doses = list(self._entry.options.get(CONF_DOSES, []))
        archived = [(i, d) for i, d in enumerate(doses) if d.get(CONF_ARCHIVED)]
        if not archived:
            return self.async_abort(reason="no_archived_doses")
        if user_input is not None:
            idx = int(user_input["dose"])
            dose = dict(doses[idx])
            dose.pop(CONF_ARCHIVED, None)
            dose.pop(CONF_ARCHIVED_REASON, None)
            dose.pop(CONF_ARCHIVED_AT, None)
            doses[idx] = dose
            options = dict(self._entry.options)
            options[CONF_DOSES] = doses
            return self.async_create_entry(title="", data=options)

        def _label(d: dict[str, Any]) -> str:
            base = f"{d[CONF_TIME]} - {d[CONF_MEDS]}"
            reason = str(d.get(CONF_ARCHIVED_REASON, "") or "").strip()
            return f"{base} ({reason})" if reason else base

        choices = [{"value": str(i), "label": _label(d)} for i, d in archived]
        schema = vol.Schema(
            {
                vol.Required("dose"): selector.SelectSelector(
                    selector.SelectSelectorConfig(
                        options=choices,
                        mode=selector.SelectSelectorMode.DROPDOWN,
                    )
                )
            }
        )
        return self.async_show_form(step_id="restore_dose", data_schema=schema)

    async def async_step_edit_dose(
        self, user_input: dict[str, Any] | None = None
    ) -> config_entries.ConfigFlowResult:
        """Pick a dose to edit; its current values pre-fill the next step."""
        doses = list(self._entry.options.get(CONF_DOSES, []))
        if not doses:
            return self.async_abort(reason="no_doses")
        if user_input is not None:
            self._edit_index = int(user_input["dose"])
            return await self.async_step_edit_dose_details()
        options = [
            {"value": str(i), "label": f"{d[CONF_TIME]} - {d[CONF_MEDS]}"}
            for i, d in enumerate(doses)
        ]
        schema = vol.Schema(
            {
                vol.Required("dose"): selector.SelectSelector(
                    selector.SelectSelectorConfig(
                        options=options,
                        mode=selector.SelectSelectorMode.DROPDOWN,
                    )
                )
            }
        )
        return self.async_show_form(step_id="edit_dose", data_schema=schema)

    async def async_step_edit_dose_details(
        self, user_input: dict[str, Any] | None = None
    ) -> config_entries.ConfigFlowResult:
        """The pre-filled dose form; saving replaces the selected dose in place.

        Editing only the schedule keeps the same entity (its id is the time plus
        medications). Changing the time or medications is a new entity, so the
        old one is pruned to avoid leaving it unavailable.
        """
        doses = list(self._entry.options.get(CONF_DOSES, []))
        idx = self._edit_index
        if idx is None or idx >= len(doses):
            return self.async_abort(reason="no_doses")
        current = doses[idx]
        if user_input is not None:
            new_dose = self._dose_from_input(user_input)
            if self._end_before_start(user_input):
                return self.async_show_form(
                    step_id="edit_dose_details",
                    data_schema=self._dose_schema(user_input),
                    errors={"base": "end_before_start"},
                )
            if self._dose_key_exists(new_dose, skip_index=idx):
                return self.async_show_form(
                    step_id="edit_dose_details",
                    data_schema=self._dose_schema(user_input),
                    errors={"base": "duplicate_dose"},
                )
            slug_changed = new_dose[CONF_TIME] != str(current.get(CONF_TIME, ""))[
                :5
            ] or new_dose[CONF_MEDS] != current.get(CONF_MEDS)
            if slug_changed:
                # Time/medications changed: the entity id moves, so prune the
                # whole old set (it would otherwise linger as unavailable).
                self._prune_dose_entity(current)
            else:
                # Same entity id, but the schedule type or options may have
                # changed which auxiliary entities apply (e.g. PRN -> scheduled
                # drops the PRN sensors). Prune the ones no longer created.
                self._prune_stale_dose_entities(current, new_dose)
            doses[idx] = new_dose
            options = dict(self._entry.options)
            options[CONF_DOSES] = doses
            return self.async_create_entry(title="", data=options)
        return self.async_show_form(
            step_id="edit_dose_details", data_schema=self._dose_schema(current)
        )

    def _prune_dose_entity(self, dose: dict[str, Any]) -> None:
        """Remove all of a dose's entities from the registry so none linger as
        "unavailable" when the dose is removed, or when an edit changes its time
        or medications (which moves it to a new entity id). Covers the switch and
        every auxiliary entity a dose can create: the amount number, the per-med
        skip buttons, and (for as-needed/PRN doses) the log-dose button and the
        last-taken, doses-today, days-this-month, and dose-guard entities."""
        time = str(dose.get(CONF_TIME, ""))[:5]
        meds = str(dose.get(CONF_MEDS, ""))
        slug = slugify(time + "_" + meds)
        eid = self._entry.entry_id
        targets = [("switch", f"{eid}_{slug}")]
        targets.extend(self._dose_aux_ids(dose, include_all=True))
        registry = er.async_get(self.hass)
        for domain, unique_id in targets:
            entity_id = registry.async_get_entity_id(domain, DOMAIN, unique_id)
            if entity_id:
                registry.async_remove(entity_id)

    def _dose_aux_ids(
        self, dose: dict[str, Any], include_all: bool = False
    ) -> set[tuple[str, str]]:
        """The (domain, unique_id) of a dose's auxiliary entities (everything
        except the dose switch), by its schedule type and options.

        With ``include_all`` the per-type conditions are ignored and every
        possible auxiliary id is returned, so a full prune catches an entity even
        if the stored dose's options have since drifted.
        """
        time = str(dose.get(CONF_TIME, ""))[:5]
        meds = str(dose.get(CONF_MEDS, ""))
        slug = slugify(time + "_" + meds)
        eid = self._entry.entry_id
        stype = dose.get(CONF_SCHEDULE_TYPE) or ""
        ids: set[tuple[str, str]] = set()
        if include_all or stype == SCHEDULE_PRN:
            ids.add(("button", f"{eid}_logdose_{slug}"))
            ids.add(("sensor", f"{eid}_lasttaken_{slug}"))
            ids.add(("sensor", f"{eid}_dosestoday_{slug}"))
            ids.add(("sensor", f"{eid}_daysmonth_{slug}"))
            if include_all or dose_min_interval_hours(dose) or dose_max_per_day(dose):
                ids.add(("binary_sensor", f"{eid}_doseguard_{slug}"))
        if include_all or stype != SCHEDULE_PRN:
            if include_all or dose.get(CONF_ASK_UNITS):
                ids.add(("number", f"{eid}_amount_{slug}"))
            if include_all or self._entry.options.get(CONF_SKIP_BUTTONS):
                for med in partial_skip_meds(meds, stype):
                    ids.add(("button", f"{eid}_skipbtn_{slug}_{slugify(med)}"))
            if include_all or self._entry.options.get(CONF_PAUSE_SWITCHES):
                ids.add(("switch", f"{eid}_pause_{slug}"))
        # A relative dose expands into one switch per daily leg, each its own
        # entity id (..._r0, ..._r1, ...). The base slug alone misses them, so a
        # full prune (remove / archive) and a leg-count edit enumerate the legs.
        if include_all or stype == SCHEDULE_RELATIVE:
            for pos in range(relative_count(dose)):
                ids.add(("switch", f"{eid}_{slug}_r{pos}"))
        return ids

    def _prune_stale_dose_entities(
        self, old_dose: dict[str, Any], new_dose: dict[str, Any]
    ) -> None:
        """On an in-place dose edit (same time + medications), remove the
        auxiliary entities the new configuration no longer creates, so none
        linger as "unavailable" (e.g. the PRN entities when a dose changes from
        as-needed to a schedule). The dose switch is kept, so its state survives."""
        stale = self._dose_aux_ids(old_dose) - self._dose_aux_ids(new_dose)
        if not stale:
            return
        registry = er.async_get(self.hass)
        for domain, unique_id in stale:
            entity_id = registry.async_get_entity_id(domain, DOMAIN, unique_id)
            if entity_id:
                registry.async_remove(entity_id)

    def _prune_supply_entity(self, supply: dict[str, Any]) -> None:
        """Remove a supply's number and refill-button entities from the registry
        so they do not linger as "unavailable" after the supply is removed."""
        slug = slugify(str(supply.get(CONF_SUPPLY_MED, "")).strip())
        eid = self._entry.entry_id
        targets = [
            ("number", f"{eid}_supply_{slug}"),
            ("button", f"{eid}_refill_{slug}"),
        ]
        registry = er.async_get(self.hass)
        for domain, unique_id in targets:
            entity_id = registry.async_get_entity_id(domain, DOMAIN, unique_id)
            if entity_id:
                registry.async_remove(entity_id)

    def _dose_medications(self) -> list[str]:
        """Distinct medications used across this patient's doses, sorted."""
        seen: dict[str, str] = {}
        for dose in self._entry.options.get(CONF_DOSES, []):
            for med in split_medications(dose.get(CONF_MEDS)):
                seen.setdefault(med.lower(), med)
        return [seen[k] for k in sorted(seen)]

    async def async_step_add_supply(
        self, user_input: dict[str, Any] | None = None
    ) -> config_entries.ConfigFlowResult:
        """Track supply for one medication: units on hand, per-dose, threshold.

        The medication is chosen from the doses, so the supply always matches a
        dose and decrements. Adding one for a medication that is already tracked
        is rejected (use Edit a supply) because two would collide on the same
        supply entity.
        """
        med_names = self._dose_medications()
        if not med_names:
            return self.async_abort(reason="no_medications")
        if user_input is not None:
            med = str(user_input[CONF_SUPPLY_MED]).strip()
            if med.lower() in {m.lower() for m in self._supply_meds()}:
                return self.async_show_form(
                    step_id="add_supply",
                    data_schema=self._add_supply_schema(med_names, user_input),
                    errors={"base": "supply_exists"},
                )
            return self._save_supply(med, self._supply_record(med, user_input))
        return self.async_show_form(
            step_id="add_supply", data_schema=self._add_supply_schema(med_names, {})
        )

    async def async_step_edit_supply(
        self, user_input: dict[str, Any] | None = None
    ) -> config_entries.ConfigFlowResult:
        """Pick a tracked medication; its supply pre-fills the next step."""
        meds = self._supply_meds()
        if not meds:
            return self.async_abort(reason="no_supplies")
        if user_input is not None:
            self._edit_supply_med = str(user_input[CONF_SUPPLY_MED])
            return await self.async_step_edit_supply_details()
        schema = vol.Schema(
            {
                vol.Required(CONF_SUPPLY_MED): selector.SelectSelector(
                    selector.SelectSelectorConfig(
                        options=sorted(set(meds)),
                        mode=selector.SelectSelectorMode.DROPDOWN,
                    )
                )
            }
        )
        return self.async_show_form(step_id="edit_supply", data_schema=schema)

    async def async_step_edit_supply_details(
        self, user_input: dict[str, Any] | None = None
    ) -> config_entries.ConfigFlowResult:
        """The pre-filled supply form for the chosen medication; saving updates it."""
        med = self._edit_supply_med
        record = (
            next(
                (
                    s
                    for s in self._entry.options.get(CONF_SUPPLIES, [])
                    if str(s.get(CONF_SUPPLY_MED, "")).strip().lower()
                    == str(med).strip().lower()
                ),
                None,
            )
            if med
            else None
        )
        if record is None:
            return self.async_abort(reason="no_supplies")
        if user_input is not None:
            return self._save_supply(
                str(med).strip(), self._supply_record(str(med).strip(), user_input)
            )
        return self.async_show_form(
            step_id="edit_supply_details",
            data_schema=vol.Schema(self._supply_fields(record)),
            description_placeholders={"medication": str(med)},
        )

    def _supply_meds(self) -> list[str]:
        """Medications that currently have a tracked supply."""
        return [
            str(s.get(CONF_SUPPLY_MED, "")).strip()
            for s in self._entry.options.get(CONF_SUPPLIES, [])
            if str(s.get(CONF_SUPPLY_MED, "")).strip()
        ]

    @staticmethod
    def _supply_record(med: str, user_input: dict[str, Any]) -> dict[str, Any]:
        """A supply record from form input, keyed by medication."""
        return {
            CONF_SUPPLY_MED: med,
            CONF_SUPPLY_UNITS: int(user_input[CONF_SUPPLY_UNITS]),
            CONF_SUPPLY_UNIT: str(user_input.get(CONF_SUPPLY_UNIT, "") or "").strip(),
            CONF_SUPPLY_PER_DOSE: float(user_input[CONF_SUPPLY_PER_DOSE]),
            CONF_SUPPLY_THRESHOLD: int(user_input[CONF_SUPPLY_THRESHOLD]),
            CONF_SUPPLY_REFILL_TO: int(user_input[CONF_SUPPLY_REFILL_TO]),
            CONF_SUPPLY_REFILL_ADD: bool(user_input.get(CONF_SUPPLY_REFILL_ADD, False)),
            CONF_SUPPLY_COST: float(user_input.get(CONF_SUPPLY_COST, 0) or 0),
            CONF_SUPPLY_REFILLS: int(user_input.get(CONF_SUPPLY_REFILLS, 0) or 0),
            CONF_SUPPLY_EXPIRY: str(
                user_input.get(CONF_SUPPLY_EXPIRY, "") or ""
            ).strip(),
            CONF_SUPPLY_LOT: str(user_input.get(CONF_SUPPLY_LOT, "") or "").strip(),
            CONF_SUPPLY_EXPIRY_WARN_DAYS: int(
                user_input.get(
                    CONF_SUPPLY_EXPIRY_WARN_DAYS, DEFAULT_SUPPLY_EXPIRY_WARN_DAYS
                )
                or DEFAULT_SUPPLY_EXPIRY_WARN_DAYS
            ),
        }

    def _save_supply(
        self, med: str, record: dict[str, Any]
    ) -> config_entries.ConfigFlowResult:
        """Upsert a supply record (replace any with the same medication)."""
        options = dict(self._entry.options)
        supplies = [
            s
            for s in options.get(CONF_SUPPLIES, [])
            if str(s.get(CONF_SUPPLY_MED, "")).strip().lower() != med.lower()
        ]
        supplies.append(record)
        options[CONF_SUPPLIES] = supplies
        return self.async_create_entry(title="", data=options)

    def _supply_fields(self, s: dict[str, Any]) -> dict[Any, Any]:
        """The supply count fields, pre-filled from record s (empty s = defaults)."""
        # Optional unit/form: pre-filled only when set, so a new supply leaves it
        # blank (no unit) rather than defaulting to a value.
        unit_marker = (
            vol.Optional(CONF_SUPPLY_UNIT, default=str(s[CONF_SUPPLY_UNIT]))
            if s.get(CONF_SUPPLY_UNIT)
            else vol.Optional(CONF_SUPPLY_UNIT)
        )
        # Expiry date and batch/LOT: pre-filled only when already set, so a new
        # supply leaves them blank (untracked) rather than forcing a value.
        expiry_marker = (
            vol.Optional(CONF_SUPPLY_EXPIRY, default=str(s[CONF_SUPPLY_EXPIRY]))
            if s.get(CONF_SUPPLY_EXPIRY)
            else vol.Optional(CONF_SUPPLY_EXPIRY)
        )
        lot_marker = (
            vol.Optional(CONF_SUPPLY_LOT, default=str(s[CONF_SUPPLY_LOT]))
            if s.get(CONF_SUPPLY_LOT)
            else vol.Optional(CONF_SUPPLY_LOT)
        )
        return {
            vol.Required(
                CONF_SUPPLY_UNITS,
                default=int(s.get(CONF_SUPPLY_UNITS, DEFAULT_SUPPLY_UNITS)),
            ): _count_selector(),
            unit_marker: _unit_selector(),
            vol.Required(
                CONF_SUPPLY_PER_DOSE,
                default=float(s.get(CONF_SUPPLY_PER_DOSE, DEFAULT_SUPPLY_PER_DOSE)),
            ): _amount_selector(),
            vol.Required(
                CONF_SUPPLY_THRESHOLD,
                default=int(s.get(CONF_SUPPLY_THRESHOLD, DEFAULT_SUPPLY_THRESHOLD)),
            ): _count_selector(),
            vol.Required(
                CONF_SUPPLY_REFILL_TO,
                default=int(s.get(CONF_SUPPLY_REFILL_TO, DEFAULT_SUPPLY_REFILL_TO)),
            ): _count_selector(),
            vol.Required(
                CONF_SUPPLY_REFILL_ADD,
                default=bool(s.get(CONF_SUPPLY_REFILL_ADD, DEFAULT_SUPPLY_REFILL_ADD)),
            ): selector.BooleanSelector(),
            vol.Optional(
                CONF_SUPPLY_COST,
                default=float(s.get(CONF_SUPPLY_COST, DEFAULT_SUPPLY_COST) or 0),
            ): _cost_selector(),
            vol.Optional(
                CONF_SUPPLY_REFILLS,
                default=int(s.get(CONF_SUPPLY_REFILLS, DEFAULT_SUPPLY_REFILLS)),
            ): _count_selector(),
            expiry_marker: _date_selector(),
            lot_marker: _lot_selector(),
            vol.Optional(
                CONF_SUPPLY_EXPIRY_WARN_DAYS,
                default=int(
                    s.get(CONF_SUPPLY_EXPIRY_WARN_DAYS, DEFAULT_SUPPLY_EXPIRY_WARN_DAYS)
                ),
            ): _warn_days_selector(),
        }

    def _add_supply_schema(self, med_names: list[str], d: dict[str, Any]) -> vol.Schema:
        """The Track-a-supply form: a medication dropdown plus the count fields."""
        med_marker = (
            vol.Required(CONF_SUPPLY_MED, default=d[CONF_SUPPLY_MED])
            if d.get(CONF_SUPPLY_MED)
            else vol.Required(CONF_SUPPLY_MED)
        )
        return vol.Schema(
            {
                med_marker: selector.SelectSelector(
                    selector.SelectSelectorConfig(
                        options=med_names,
                        mode=selector.SelectSelectorMode.DROPDOWN,
                    )
                ),
                **self._supply_fields(d),
            }
        )

    async def async_step_remove_supply(
        self, user_input: dict[str, Any] | None = None
    ) -> config_entries.ConfigFlowResult:
        """Pick tracked medications to stop tracking supply for."""
        supplies = list(self._entry.options.get(CONF_SUPPLIES, []))
        if user_input is not None:
            remove = set(user_input.get("remove", []))
            for i, supply in enumerate(supplies):
                if str(i) in remove:
                    self._prune_supply_entity(supply)
            options = dict(self._entry.options)
            options[CONF_SUPPLIES] = [
                s for i, s in enumerate(supplies) if str(i) not in remove
            ]
            return self.async_create_entry(title="", data=options)
        choices = {
            str(i): f"{s[CONF_SUPPLY_MED]} ({s.get(CONF_SUPPLY_UNITS, 0)} on hand)"
            for i, s in enumerate(supplies)
        }
        schema = vol.Schema(
            {vol.Optional("remove", default=[]): cv.multi_select(choices)}
        )
        return self.async_show_form(step_id="remove_supply", data_schema=schema)

    async def async_step_medication_detail(
        self, user_input: dict[str, Any] | None = None
    ) -> config_entries.ConfigFlowResult:
        """Add or update reference detail for one medication.

        Optional fields (full name, strength, brand, prescribed-for, dosage) are
        kept separate from the short dose name. The medication is chosen from the
        ones already used in this patient's doses (not free text), so detail
        can only attach to a real medication and cannot be misspelled into a
        duplicate. Records are keyed by name; saving one again replaces it.
        """
        med_names = self._dose_medications()
        if not med_names:
            return self.async_abort(reason="no_medications")
        if user_input is not None:
            name = str(user_input[CONF_MED_NAME]).strip()
            return self._save_medication(
                name, self._medication_record(name, user_input)
            )
        schema = vol.Schema(
            {
                vol.Required(CONF_MED_NAME): selector.SelectSelector(
                    selector.SelectSelectorConfig(
                        options=med_names,
                        mode=selector.SelectSelectorMode.DROPDOWN,
                    )
                ),
                **self._medication_detail_fields({}),
            }
        )
        return self.async_show_form(step_id="medication_detail", data_schema=schema)

    async def async_step_edit_medication(
        self, user_input: dict[str, Any] | None = None
    ) -> config_entries.ConfigFlowResult:
        """Pick a medication that has detail; its values pre-fill the next step."""
        names = [
            str(m.get(CONF_MED_NAME, "")).strip()
            for m in self._entry.options.get(CONF_MEDICATIONS, [])
            if str(m.get(CONF_MED_NAME, "")).strip()
        ]
        if not names:
            return self.async_abort(reason="no_medication_detail")
        if user_input is not None:
            self._edit_med_name = str(user_input[CONF_MED_NAME])
            return await self.async_step_edit_medication_details()
        schema = vol.Schema(
            {
                vol.Required(CONF_MED_NAME): selector.SelectSelector(
                    selector.SelectSelectorConfig(
                        options=sorted(names),
                        mode=selector.SelectSelectorMode.DROPDOWN,
                    )
                )
            }
        )
        return self.async_show_form(step_id="edit_medication", data_schema=schema)

    async def async_step_edit_medication_details(
        self, user_input: dict[str, Any] | None = None
    ) -> config_entries.ConfigFlowResult:
        """The pre-filled detail form for the chosen medication; saving updates it."""
        name = self._edit_med_name
        record = (
            next(
                (
                    m
                    for m in self._entry.options.get(CONF_MEDICATIONS, [])
                    if str(m.get(CONF_MED_NAME, "")).strip().lower()
                    == str(name).strip().lower()
                ),
                None,
            )
            if name
            else None
        )
        if record is None:
            return self.async_abort(reason="no_medication_detail")
        if user_input is not None:
            return self._save_medication(
                str(name).strip(),
                self._medication_record(str(name).strip(), user_input),
            )
        return self.async_show_form(
            step_id="edit_medication_details",
            data_schema=vol.Schema(self._medication_detail_fields(record)),
            description_placeholders={"medication": str(name)},
        )

    @staticmethod
    def _medication_record(name: str, user_input: dict[str, Any]) -> dict[str, Any]:
        """A medication-detail record from form input, keyed by name."""
        return {
            CONF_MED_NAME: name,
            CONF_MED_FULL_NAME: str(user_input.get(CONF_MED_FULL_NAME, "")).strip(),
            CONF_MED_STRENGTH: str(user_input.get(CONF_MED_STRENGTH, "")).strip(),
            CONF_MED_BRAND: str(user_input.get(CONF_MED_BRAND, "")).strip(),
            CONF_MED_PRESCRIBED_FOR: str(
                user_input.get(CONF_MED_PRESCRIBED_FOR, "")
            ).strip(),
            CONF_MED_DOSAGE: str(user_input.get(CONF_MED_DOSAGE, "")).strip(),
        }

    def _save_medication(
        self, name: str, record: dict[str, Any]
    ) -> config_entries.ConfigFlowResult:
        """Upsert a medication-detail record (replace any with the same name)."""
        options = dict(self._entry.options)
        meds = [
            m
            for m in options.get(CONF_MEDICATIONS, [])
            if str(m.get(CONF_MED_NAME, "")).strip().lower() != name.lower()
        ]
        meds.append(record)
        options[CONF_MEDICATIONS] = meds
        return self.async_create_entry(title="", data=options)

    @staticmethod
    def _medication_detail_fields(d: dict[str, Any]) -> dict[Any, Any]:
        """The optional detail fields (full name, strength, brand, prescribed-for,
        dosage), pre-filled from record d (empty d = blank)."""

        def opt(key: str) -> vol.Optional:
            v = str(d.get(key, "")).strip()
            return vol.Optional(key, default=v) if v else vol.Optional(key)

        return {
            opt(CONF_MED_FULL_NAME): selector.TextSelector(),
            opt(CONF_MED_STRENGTH): selector.TextSelector(),
            opt(CONF_MED_BRAND): selector.TextSelector(),
            opt(CONF_MED_PRESCRIBED_FOR): selector.TextSelector(),
            opt(CONF_MED_DOSAGE): selector.TextSelector(),
        }

    async def async_step_remove_medication(
        self, user_input: dict[str, Any] | None = None
    ) -> config_entries.ConfigFlowResult:
        """Pick medications to clear the reference detail for."""
        meds = list(self._entry.options.get(CONF_MEDICATIONS, []))
        if user_input is not None:
            remove = set(user_input.get("remove", []))
            options = dict(self._entry.options)
            options[CONF_MEDICATIONS] = [
                m for i, m in enumerate(meds) if str(i) not in remove
            ]
            return self.async_create_entry(title="", data=options)
        choices = {str(i): str(m.get(CONF_MED_NAME, "")) for i, m in enumerate(meds)}
        schema = vol.Schema(
            {vol.Optional("remove", default=[]): cv.multi_select(choices)}
        )
        return self.async_show_form(step_id="remove_medication", data_schema=schema)

    async def async_step_settings(
        self, user_input: dict[str, Any] | None = None
    ) -> config_entries.ConfigFlowResult:
        """Patient type, notify target, reset time, nag window, and time format."""
        if user_input is not None:
            options = dict(self._entry.options)
            options[CONF_PATIENT_TYPE] = user_input[CONF_PATIENT_TYPE]
            options[CONF_NOTIFY] = str(user_input[CONF_NOTIFY]).removeprefix("notify.")
            options[CONF_RESET_TIME] = str(user_input[CONF_RESET_TIME])
            options[CONF_NAG_MINUTES] = int(user_input[CONF_NAG_MINUTES])
            options[CONF_NAG_INTERVAL] = int(user_input[CONF_NAG_INTERVAL])
            options[CONF_TIME_FORMAT] = user_input[CONF_TIME_FORMAT]
            options[CONF_ALERT_LEVEL] = user_input[CONF_ALERT_LEVEL]
            options[CONF_SKIP_BUTTONS] = bool(user_input.get(CONF_SKIP_BUTTONS, False))
            options[CONF_PLAN_VIEW] = bool(user_input.get(CONF_PLAN_VIEW, False))
            options[CONF_PAUSE_SWITCHES] = bool(
                user_input.get(CONF_PAUSE_SWITCHES, False)
            )
            options[CONF_STREAK] = bool(user_input.get(CONF_STREAK, False))
            # Turning the plan view off removes its entities so they do not linger.
            if self._entry.options.get(CONF_PLAN_VIEW) and not options[CONF_PLAN_VIEW]:
                self._prune_plan_entities()
            # Turning pause toggles off removes them (and resumes every dose, since
            # the dose switches ignore a restored paused flag with the option off).
            if (
                self._entry.options.get(CONF_PAUSE_SWITCHES)
                and not options[CONF_PAUSE_SWITCHES]
            ):
                self._prune_pause_entities()
            # Turning the streak off removes its sensor (the history store stays,
            # so re-enabling later resumes from where it left off).
            if self._entry.options.get(CONF_STREAK) and not options[CONF_STREAK]:
                self._prune_streak_entities()
            return self.async_create_entry(title="", data=options)
        opts = self._entry.options
        schema = vol.Schema(
            {
                vol.Required(
                    CONF_PATIENT_TYPE,
                    default=opts.get(CONF_PATIENT_TYPE, DEFAULT_PATIENT_TYPE),
                ): _type_selector(),
                vol.Required(
                    CONF_NOTIFY, default=opts.get(CONF_NOTIFY, "")
                ): _notify_selector(self.hass),
                vol.Required(
                    CONF_TIME_FORMAT,
                    default=opts.get(CONF_TIME_FORMAT, DEFAULT_TIME_FORMAT),
                ): _time_format_selector(),
                vol.Required(
                    CONF_ALERT_LEVEL,
                    default=opts.get(CONF_ALERT_LEVEL, DEFAULT_ALERT_LEVEL),
                ): _alert_level_selector(),
                vol.Required(
                    CONF_RESET_TIME,
                    default=opts.get(CONF_RESET_TIME, DEFAULT_RESET_TIME),
                ): selector.TimeSelector(),
                vol.Required(
                    CONF_NAG_MINUTES,
                    default=opts.get(CONF_NAG_MINUTES, DEFAULT_NAG_MINUTES),
                ): _minutes_selector(5, 240),
                vol.Required(
                    CONF_NAG_INTERVAL,
                    default=opts.get(CONF_NAG_INTERVAL, DEFAULT_NAG_INTERVAL),
                ): _minutes_selector(5, 120),
                vol.Optional(
                    CONF_SKIP_BUTTONS,
                    default=bool(opts.get(CONF_SKIP_BUTTONS, DEFAULT_SKIP_BUTTONS)),
                ): selector.BooleanSelector(),
                vol.Optional(
                    CONF_PLAN_VIEW,
                    default=bool(opts.get(CONF_PLAN_VIEW, DEFAULT_PLAN_VIEW)),
                ): selector.BooleanSelector(),
                vol.Optional(
                    CONF_PAUSE_SWITCHES,
                    default=bool(opts.get(CONF_PAUSE_SWITCHES, DEFAULT_PAUSE_SWITCHES)),
                ): selector.BooleanSelector(),
                vol.Optional(
                    CONF_STREAK,
                    default=bool(opts.get(CONF_STREAK, DEFAULT_STREAK)),
                ): selector.BooleanSelector(),
            }
        )
        return self.async_show_form(step_id="settings", data_schema=schema)

    def _prune_streak_entities(self) -> None:
        """Remove the adherence-streak sensor when the option is turned off, so it
        does not linger as unavailable."""
        eid = self._entry.entry_id
        registry = er.async_get(self.hass)
        entity_id = registry.async_get_entity_id("sensor", DOMAIN, f"{eid}_streak")
        if entity_id:
            registry.async_remove(entity_id)

    def _prune_plan_entities(self) -> None:
        """Remove the pill-box plan entities (offset number + plan sensor) when
        the plan view is turned off, so they do not linger as unavailable."""
        eid = self._entry.entry_id
        registry = er.async_get(self.hass)
        for domain, unique_id in (
            ("number", f"{eid}_planoffset"),
            ("sensor", f"{eid}_plan"),
        ):
            entity_id = registry.async_get_entity_id(domain, DOMAIN, unique_id)
            if entity_id:
                registry.async_remove(entity_id)

    def _prune_pause_entities(self) -> None:
        """Remove every dose's pause switch when the pause-switches option is
        turned off, so none linger as unavailable. The dose switches keep their
        state; their paused flag is ignored while the option is off."""
        eid = self._entry.entry_id
        registry = er.async_get(self.hass)
        for dose in self._entry.options.get(CONF_DOSES, []):
            time = str(dose.get(CONF_TIME, ""))[:5]
            meds = str(dose.get(CONF_MEDS, ""))
            slug = slugify(time + "_" + meds)
            entity_id = registry.async_get_entity_id(
                "switch", DOMAIN, f"{eid}_pause_{slug}"
            )
            if entity_id:
                registry.async_remove(entity_id)
