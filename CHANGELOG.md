# Changelog

All notable changes to this project are documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [0.51.0] - 2027-01-01
Run as beta 0.51.0b1, now promoted to stable.

### Added
- You can now **archive a dose** you are done with, without losing its record. Archiving is a soft delete: the dose stops creating entities and drops out of everything that reads the active set, so it is no longer due, planned in the pill-box, counted in the current-medications summary, or part of the adherence streak, but it stays in your configuration so you can bring it back later. Its medication's supply is left exactly as it was, both the count and the supply-matches-a-dose check, so no Repairs warning appears. Find it under Configure, Doses: **Archive a dose** lists your active doses with an optional reason to note why, and **Restore an archived dose** brings one back, recreating its entities on the next reload. This is separate from Pause, which quiets a dose temporarily while keeping its entities; archive retires it and removes its entities until you restore it. (Requested by GitHub user Jurich2004, #59.)

### Fixed
- A **paused dose no longer shows up as due or decrements supply.** When a dose was paused, the example dashboards still listed it as a due, tappable dose and counted it in the day's total, and marking it given would bring that medication's supply down, even though the status sensors correctly treated a paused dose as not due. A paused dose is now left out of the dashboards' doses-today summary and the mark-given controls, and it never decrements supply by any route (a dashboard tap, an NFC tag, or an automation). If you do not pause doses, this did not affect you.

## [0.50.0] - 2026-12-19
### Added
- The **Dutch (nl)** translation is brought to full parity with 0.49.0. The strings added in that release (supply expiry, per-patient reminder urgency, and the as-needed cap window) are now translated, so the Dutch configuration screens match the current feature set. (Contributed by GitHub user VGrol, #85.)
- The **Russian (ru)** translation is completed, with full coverage of the configuration screens. (Contributed by GitHub user interkom, #13.)
- The **Swedish (sv)** translation is updated to cover the newer strings. (Contributed by GitHub user el97, #81.)

### Fixed
- The **Current medications** card in the example dashboards no longer renders as a blank card when a patient is kept but all of their doses are removed. The card's strict markdown template called `| first` on an empty sequence, which is a hard error under the frontend's strict rendering (and easy to miss, because Developer Tools, Template is not strict), and it took the whole card down. The card now skips a patient with no doses and reads the patient type only when a dose exists. Applied across all five example dashboards. (Reported and fixed by GitHub user andycastles, #84.)

### Changed
- The English wording for the as-needed **cap window** and **max doses** settings is clarified. (#13.)

### Deprecated
- The as-needed (mark-given) **switch is now disabled by default for new PRN doses** so they stop creating it. It never tracked anything for a PRN dose: supply, last-taken, the over-dose guard, undo, and adherence are all driven by the **Log dose** and **Undo last dose** buttons, so toggling the switch only flipped a persisted boolean that nothing acted on. Scheduled and relative doses are unaffected; the switch stays their mark-given control. Existing PRN doses keep their switch for now, and a future major release removes the PRN switch entirely. (#80.)

## [0.49.0] - 2026-12-08
Run as betas 0.49.0b1 through b3 by opt-in testers, now promoted to stable. Thanks to GitHub user masasin for testing #70 and #72 on a real regimen.

### Added
- A rolling-window option for the as-needed (PRN) over-dose guard. The guard's daily cap counted doses against the medication day and reset them all at the daily reset, so three doses at 11:00, 17:00 and 23:00 freed the cap at the next reset even though they fell within a few hours of each other. A dose can now set a **cap window (hours)** instead, so the cap is counted over a rolling window of that many hours (no more than the cap in any N hours), which is the correct shape for a safety limit like paracetamol or an NSAID. In window mode the guard exposes `cap_window_hours`, `next_reset` (when the oldest dose in the window ages out and a slot frees), and `window_log` (the dose times still counting); the daily mode is unchanged. Leave the window at 0 to keep the daily cap. (Requested by GitHub user masasin, #70.)
- An **undo for a logged as-needed (PRN) dose**. Each PRN dose now has an "Undo last dose" button (and an `unlog_dose` service) that walks back the most recent log for an accidental tap: the supply is put back by exactly what that log removed, the doses-today and days-this-month counts step down, and the over-dose guard rolls back a step so a mistaken log stops reading as too soon or over the cap. The days-this-month count now keeps a per-day tally, so two doses on one day followed by one undo correctly keeps the day. (Requested by GitHub user masasin, #72.)
- A readable **`reason`** attribute on the Supplies-low sensor, naming which medications are low and which are out of refills in one line (for example "Low: Aspirin (3 left). Out of refills: Warfarin."), so a dashboard or external display can show the cause without templating the existing lists. The list attributes are unchanged. (Requested by GitHub user TZer0, #76.)
- Per-patient **Reminder urgency** (Configure, Reminder settings): default, time-sensitive, or critical. A critical medication's reminders can break through Silent and Do Not Disturb (a critical alert with sound on iPhone, a high-importance channel on Android) while routine reminders stay normal. It is exposed as an `alert_level` attribute on the dose switches, and the reminders blueprint reads it to set the push urgency on that patient's due and missed notifications. default leaves notifications exactly as before. **Re-import the "Medication Reminder - dose reminders" blueprint** (Settings, Automations & Scenes, Blueprints, the three-dot menu, Re-import) to pick this up; a HACS update alone does not. On iPhone, critical alerts also need the Critical Alerts permission allowed for the Home Assistant app. (#78.)
- Optional **expiry date and batch/LOT tracking** on a supply. In Track/Edit a supply you can now record when the stock on hand expires, its batch/LOT, and how many days ahead to warn (default 30). The supply entity gains `expiry_date`, `days_until_expiry`, `expired`, `expiring_soon` and `lot` attributes, and a new per-patient `binary_sensor.<patient>_supplies_expiring` turns red when any supply is expired or close to it, with `expired`/`expiring_soon` lists and a readable `reason` line. It only appears once a supply has an expiry date, and re-checks on a timer so it trips on the date alone. Leave the date blank to skip expiry tracking. (#79.)

### Fixed
- A variable-amount as-needed (PRN) dose logged with the **Log dose** button (or the `log_dose` service) now records the amount you actually took. The button recorded the dose's configured amount regardless of its amount control, so for a dose set to ask for its amount the supply came down by the wrong quantity and the "last taken" history stored the wrong amount; the mark-given switch path got this in 0.48.2 (#71), the Log-dose path is fixed now. The amount follows what you set: an explicit value passed to the service, otherwise the dose's amount control, otherwise its configured amount, and the new PRN undo (#72) restores exactly that. The `log_dose` service also gains an optional **Amount taken** field. (Reported by GitHub user masasin, #72.)
- A harmless but noisy error, "Unable to remove unknown job listener", no longer appears in the log when a medication supply entity is torn down (a configuration change reloads the entry, or Home Assistant restarts) after startup. The supply schedules a one-time startup catch-up that removes its own listener when it fires, which left a stale unsubscribe handle the entity still tried to cancel on teardown. The handle is now cleared once it fires. There was no functional impact: the catch-up still ran and supply counts were always correct.

## [0.48.4] - 2026-12-01
### Fixed
- Reminder notifications no longer silently fail to arrive on iPhone for a dose with a long medication list. The notification blueprints tag each reminder with a value built from the dose's full entity id, and on iOS Home Assistant sends that tag as the APNs `apns-collapse-id` header, which Apple caps at 64 bytes. A dose that groups several medications (or has long names) produced a tag over that limit, so the whole notification was rejected and the iPhone got no reminder at all; Android was unaffected. Every notification tag is now hashed to a short fixed length, well under the limit, while staying stable per dose so reminders still group and clear correctly. **Re-import the blueprints** (Settings, Automations & Scenes, Blueprints, the three-dot menu, Re-import) to pick up the fix. (Reported by GitHub user fcr1993, #75.)

### Changed
- The README now links the project wiki, a companion reference with troubleshooting, recipes, and the full entity, service, and blueprint docs, and its long per-entity attribute lists were trimmed in favour of that reference.

## [0.48.3] - 2026-11-28
### Fixed
- The pill-box plan view no longer undercounts a medication that falls in the same time slot more than once. The plan builder was replacing a slot's quantity instead of adding to it, so a medication listed twice in one dose, or taken as two doses at the same time, showed a single unit in that slot rather than the combined total. Quantities for the same medication in the same time slot now add up, while the same medication at different times still shows as separate columns. (Reported by GitHub user JelleKoster in discussion #62.)

## [0.48.2] - 2026-11-28
### Added
- Turkish (tr) translation. The integration's configuration screens are now available in Turkish, joining German, Dutch, and Swedish at full coverage. Home Assistant shows them when your language is set to Turkish. (Contributed by GitHub user P1LOTRX, #68.)

### Fixed
- An as-needed (PRN) dose set to ask for the amount when marking now gets its amount control. If you turned on "Ask for amount when marking" for a PRN medication, the dose stored the setting but no amount field was ever created, so you could not adjust the quantity at mark time and the supply came down by the dose's configured amount rather than what you actually took. PRN doses now get the same amount control that scheduled doses already had: set it to the amount you are about to take before you mark the dose given, and the stock decreases by that amount. The amount field also carries the medication's unit, so a dose measured by weight or volume reads in that unit instead of a bare number. (Reported by GitHub user masasin, #71.)

## [0.48.1] - 2026-11-17
### Added
- The bundled dashboards now show how many prescription refills are left for each tracked supply. A new read-only **Prescription refills** card sits under **Supplies on hand** on the single-card, sections, and two-column layouts, and the figure is added to the supply line on the admin layout. It auto-discovers your supplies, stays hidden unless a supply has refills configured, and flags the last fill when refills run out, so you can see refills at a glance without opening the supply's settings. Re-paste (or re-import) your dashboard to pick it up. (Requested by GitHub user conundrum89, #65.)
- A dashboards gallery: `dashboards/README.md` now shows a screenshot of each bundled layout beside its YAML, so you can see what each one looks like before choosing.

### Changed
- German and Dutch translations are back to 100% coverage for the relative/interval dose fields added in 0.48.0. Swedish was already completed for them by GitHub user el97 (#66).

## [0.48.0] - 2026-11-15
### Added
- Relative/interval dose schedules, for a medication taken several times a day with each dose timed from when you actually took the one before rather than at fixed clock times. The Add/Edit dose form has a new **Relative/interval** schedule option: pick the first dose's time, how many doses a day, and the hours between them. The first dose is a normal fixed-time reminder (the anchor); when you mark it given the next dose becomes due that many hours later, and each dose you mark schedules the next, up to the day's count, then the chain stops until the next morning re-anchors it from the first dose. Because the timing follows the actual mark, a dose taken late pushes the rest of the day out with it, so a strict gap (an antibiotic every 6 hours, or a twice-daily medication at least 6 hours apart) stays correct however your day shifts. Each dose in the chain is a full dose switch, so supply, adherence, mark/skip/snooze, and the daily reset all work as they do for any other dose. Existing doses are unaffected. To receive the relative reminders you need to re-import the "Medication Reminder - dose reminders" blueprint, which now times a relative dose off its computed next-due; your other reminders are unchanged. (Requested by GitHub user mnul, #40.)

## [0.47.1] - 2026-11-15
### Fixed
- The supply run-out estimate no longer stays blank for a medication that has not been used since startup. The estimated run-out date (and the related doses-per-week and cost figures) is derived from a medication's scheduled doses, and it was recomputed only when the supply's count next changed. At startup a supply could publish its first value before the dose entities had finished loading, find no matching dose, and cache an empty run-out that persisted until the next change, so supplies whose dose had not been marked given or refilled since the last restart stayed blank while their stock and doses-left still looked right. The supply now refreshes these derived values on the catch-up pass it runs just after startup, once the dose entities are available, so every supply fills in without waiting to be touched. (Reported by GitHub user msacharewicz, #63.)

## [0.47.0] - 2026-11-14
### Added
- Dose switches now expose a `reset_time` attribute carrying the patient's configured daily reset time. This is for dashboards and templates: a dose's `dose_time` is a bare `HH:MM`, so when the daily reset is set to something other than midnight (for example 04:00) a dose scheduled before the reset belongs to the previous medication day, and `today_at(dose_time)` can land on the wrong date. With `reset_time` available alongside `dose_time` on each dose entity, a template has the boundary it needs to place every dose on the correct day. It is an extra attribute only; nothing about the integration's behaviour changes. (Requested by GitHub user msacharewicz, #64.)

## [0.46.5] - 2026-11-12
### Fixed
- Supply now deducts for a dose marked given a day late (or early). A medication scheduled for a specific day, for example a weekly dose on Saturdays, did not come down from the stock if it was marked given after the day had rolled over (say on Sunday morning), because the supply only decremented when the dose was due on the current medication day. Consumption now follows the mark itself: marking a scheduled dose given decrements the supply whether it is on time, a day late, or early, as long as it is still within the medication's course. A dose past its end date, or an as-needed (PRN) med, is unchanged. (Reported by GitHub user pppingme, #61.)

## [0.46.4] - 2026-11-10
### Fixed
- The adherence streak no longer counts paused medications as missed. If a dose was paused (suspended), the streak sensor still treated it as due for the day, but a paused med is never marked given or skipped, so every day scored as a miss: the streak stuck at 0 and the 30-day adherence percentage read 0%. Paused doses are now left out of the streak scoring, the same way they are already left out of the pill-box plan, so a day on which every due dose was taken or paused counts as a clean day and the streak keeps running. Only affects setups using both the opt-in pause switches and the opt-in adherence streak. (Reported by GitHub user Fleurelle13, #60.)

## [0.46.3] - 2026-10-31
### Fixed
- Supply stock no longer drops by an extra dose after a refill or a manual count. When a dose had already been marked given and you then added a package or set the count by hand, the next reload re-subtracted that same dose, so a bottle that should have read 41 came back as 40. Adding a package now keeps the day's consumption record intact, so an un-mark still gives back exactly what came off, while a manual count or a set-to refill is treated as authoritative: the already-given doses are remembered as counted, so reconciliation cannot deduct them again and an un-mark cannot inflate the total, and a dose genuinely missed while the integration was not listening is still caught. (Contributed by GitHub user aandreimc-cyber, #57.)
- A dose with an end date now stops counting as scheduled once the course is over. The dose switch was not carrying the configured end date into its schedule and exposed state attributes, so a finished course could still report as scheduled for today, show as pending or overdue, and have its medication counted down from the supply. The end date added in 0.46.0 is now honoured everywhere the switch is read, not only by `is_due`; doses without an end date are unchanged. (Contributed by GitHub user aandreimc-cyber, #58.)

## [0.46.2] - 2026-10-24
### Fixed
- Bundled dashboards now sort the time-ordered cards by dose time instead of display name. The **Mark given**, **Dose amounts**, **Took most of it**, and **Pause a medication** auto-entities cards sorted alphabetically by the entity name, so in 12-hour format a dose like "10:00 PM" sorted before "2:00 PM" and the list fell out of chronological order. They now sort on the `dose_time` attribute (24-hour `HH:MM`), so every layout lists doses in true time order regardless of the 12h/24h display setting. The supply, as-needed, and adherence cards are unchanged (they are name-ordered by design). Re-paste (or re-import) your dashboard to pick up the fix. (Reported by a user.)

## [0.46.1] - 2026-10-24
### Added
- Swedish (`sv`) translation, a new complete locale at 100% coverage against `en.json`. (Contributed by GitHub user el97, #54.)

### Changed
- Dutch (`nl`) and German (`de`) translations completed to 100% against `en.json`, topping up the config labels and descriptions added through 0.46.0. (Dutch by GitHub user VGrol, #52; German by GitHub user RookieIVG, #53.)
- Documentation: the README now covers every feature through 0.46.0 (pause, start and end dates, strict reminders, multiple times per dose, unit / form labels, and the adherence streak), and the roadmap notes the entity-name localization work (the self-contained half of #49). No change to the integration's behaviour.

## [0.46.0] - 2026-10-18
### Added
- End date for a dose. The Add and Edit dose form has a new optional **End date** field: set it and the medication stops reminding after that date, for a course with a set length (e.g. 7 days or 3 months). It is honoured by `is_due` for every schedule type (daily, specific weekdays, every N days, cycle, monthly), so the dose simply drops off once the course is over. Leave it blank to continue indefinitely, as before. An end date before the start date is rejected with a clear error rather than silently never firing. Complements the start date added in 0.42.0. (Requested by a community member on the Home Assistant forum, tracked in #50.)

## [0.45.0] - 2026-10-17
### Added
- Adherence streak. A new opt-in **Adherence streak** setting (Reminder settings, off by default) adds a `sensor.<patient>_adherence_streak` whose value is the number of consecutive completed days on which every scheduled dose was taken. It also reports `longest_streak`, `last_missed`, and an `adherence_percent` over the last 30 days. A skipped dose (skip today) keeps the streak but counts against the percentage; a missed dose breaks it; a day with no doses due is neutral; and a gap (Home Assistant was off) ends the current streak. Because the integration otherwise forgets each day at the reset, the sensor keeps a small persisted per-day history (last 120 days): at the daily reset the day that just ended is scored from the doses given or skipped during it. As-needed (PRN) doses are not counted. The bundled dashboards show an "Adherence streak" card (hidden unless the option is on). Turning the option off removes the sensor but keeps the history, so re-enabling resumes where it left off. (Requested on the tracker, #39.)

## [0.44.0] - 2026-10-17
### Added
- Add a medication at several times in one go. The Add a dose form has a new optional **Additional times** field: enter extra 24-hour times (comma, semicolon, or space separated, e.g. `14:00, 20:00`) and one dose is created per time, all sharing the same medications, schedule, and options, so a twice or three-times-daily med no longer means filling in the whole form again for each time. Leave it blank for a single time. Invalid entries are reported before anything is saved, and the usual duplicate check is applied to each time. Editing is unchanged (one time per dose, since each time is its own dose with its own state). (Requested by a community member on the Home Assistant forum, tracked in #44.)
- Medication unit / form labels. A tracked supply can now carry a **Unit / form** (tablets, capsules, drops, ml, bottles, syringes, pens, or a custom value), set when adding or editing the supply. It is used as the entity's unit, so the stock count and the adjustable-amount field read e.g. "30 tablets" or "5 drops" wherever they are shown (device page, cards, dashboards), instead of a bare number. Optional and blank by default, so existing supplies are unchanged. The quantities themselves are unchanged; this only labels them. (Requested by a community member on the Home Assistant forum, tracked in #48.)

## [0.43.0] - 2026-10-13
### Added
- Strict reminders. A new **Strict reminders** input on the reminder blueprint (off by default) hides the Remind me later and Skip today buttons from the reminder and missed-dose notifications, leaving only Mark given, so a reminder can only be cleared by actually marking the dose given. For people who rely on the nag and do not want an easy dismiss. The snooze and skip services still work from the dashboard and automations; this only changes the notification buttons, and it is per automation, so one patient can run strict while another does not. Default is unchanged (all three buttons). **Re-import the reminder blueprint** (or set `strict_reminders` in the companion automations) to use it. (Requested by a community member on the Home Assistant forum, tracked in #43.)

## [0.42.0] - 2026-10-13
### Added
- Pause (suspend) a medication. A new opt-in **Pause switches** setting (Reminder settings, off by default) adds a pause toggle to each scheduled dose. Turn it on to suspend that med until you switch it back off, for example when a doctor puts it on hold or a med is seasonal: no reminders, nothing flagged as missed or overdue, the dose left out of the "all doses given" summary and the pill-box plan, and no supply counted down. Unlike skip today (which clears one day and comes back at the daily reset), a pause persists across days and restarts until resumed. The pause state lives on the dose and is honoured only while the option is on, so turning the option off resumes every dose and removes the toggles. The bundled dashboards show a "Pause a medication" card (hidden unless the option is on), and the reminder blueprint and companion automations treat a paused dose as not scheduled. Pause toggles are added for scheduled doses only; as-needed (PRN) meds have no schedule to suspend. **Re-import the reminder blueprint** (or re-paste the companion automations) so a paused dose stops reminding. (Requested by a community member on the Home Assistant forum, tracked in #41.)

### Fixed
- A dose's start date now works for every schedule type. Previously the start date was only applied to the "every N days" and on/off cycle schedules; for a daily, specific-weekdays, or monthly dose the field was shown but silently discarded on save, so reminders started immediately and the chosen date appeared to revert to the current date when the dose was reopened. The start date is now a universal "no reminders before this date" honoured by any schedule, and it is stored for all of them. The field is also properly optional: leave it blank for no start constraint (it no longer defaults to today), and it is pre-filled only when the dose already has one. (Reported by a community member on the Home Assistant forum, tracked in #42.)

## [0.41.2] - 2026-10-12
### Fixed
- Supply counts no longer drift above what is on hand. A dose marked given decrements its supply only when the integration catches the mark as a live `off -> on` event; if that event landed while the supply entity was not listening (an entry reload, which the options flow triggers on every change, or a restart between the mark and startup), the dose still restored as given but the decrement was lost, leaving the count high with no trail. The supply now catches up on load, re-counting any dose marked given for the current day that it has not already recorded, deduped so it can only recover a missed decrement and never double-count. Separately, the per-dose tracking (the once-per-day dedupe, the scheduled-today check, and the un-mark refund) is now keyed on the medication day, using the patient reset-time boundary rather than the raw calendar date, so a dose taken after midnight no longer shares a date with the next day's dose and silently cancels its decrement.

## [0.41.1] - 2026-10-05
### Changed
- Russian (`ru`) translation completed to 100% against `en.json`. Added the Russian labels and descriptions for the config fields introduced since the locale last caught up: adjustable quantity at mark time (`ask_units`), the partial-dose skip buttons option, and the pill-box plan view option. Maintainer top-up; other locales still fall back to English for these keys until their contributors add them (see #13).

## [0.41.0] - 2026-10-04
### Added
- Weekly pill-box plan view. A new opt-in per-patient **Pill-box plan view** (Reminder settings, off by default) for filling a pill organiser: pick a day and see, in one table, each medication and the quantity to put in each time-slot compartment. One row per med, a column per time slot, computed for the actual date (so every-N-days, on/off cycles, and monthly schedules come out right, e.g. odd vs even weeks), with the amount from the dose's own value, else the supply's per-dose, else 1. When on, it adds `number.<patient>_planoffset` (the day to show, 0 = today; resets to today at midnight) and `sensor.<patient>_plan` (the day's plan in its `times` / `rows` attributes). The bundled dashboards show a "Pill-box plan" card (the day stepper plus the table), hidden unless the option is on. Built entirely from the integration's existing dose/supply/detail data via a pure `build_day_plan` helper, so the plan always matches the schedule. (Requested by @ph-dekeyser, tracked in #37.)

## [0.40.2] - 2026-10-04
### Fixed
- Editing a dose from as-needed (PRN) to a scheduled type (or otherwise changing which entities a dose has) no longer leaves the old entities behind as "unavailable". Previously an edit only pruned a dose's entities when its time or medications changed; changing just the schedule type kept the same entity id, so the PRN-only entities (log-dose button, last-taken, doses-today, days-this-month, dose-guard) were not recreated but were not removed either, and lingered in the "As needed (PRN)" dashboard card as unavailable. An in-place edit now prunes exactly the auxiliary entities the new configuration no longer creates (and keeps the dose switch, so its state survives), covering PRN<->scheduled either way, a removed over-dose guard, and a turned-off adjustable-amount field. (Reported by @ph-dekeyser in #38.)

## [0.40.1] - 2026-10-03
### Changed
- Documentation: clarified the two ways to add the reminder automations. The blueprint files use Home Assistant's `!input` tag and only work when imported by URL; pasting their contents into `automations.yaml` or a YAML editor gives an `unknown scalar tag !` parse error. The paste-this-YAML route uses only `companion-automations.yaml`, which has no `!input`. Added a note to the README spelling this out. No functional change. (Reported by a community member on the Home Assistant forum.)

## [0.40.0] - 2026-10-03
### Added
- Grouped reminders by time. When several doses are due for the same patient at the same time, the reminder blueprint now sends **one** combined notification listing them (tap it to open the dashboard and act on each), instead of a separate notification per dose. A new **Group reminders at the same time** blueprint input (on by default) toggles it; turn it off for one notification per dose with the Mark given / Skip / Remind me later buttons on each. Single-dose reminders and the missed-dose escalation are unchanged, so most setups see no difference. This makes keeping a med on its own dose (for an independent schedule or an adjustable amount) painless, since several per-med doses at one time no longer mean several notifications. The grouped notification clears when any of its doses is marked given, skipped, or snoozed. **Re-import the two reminder blueprints** (reminders + notification actions), or re-paste the companion automations, to get it. (Requested by @ph-dekeyser on the Home Assistant forum, tracked in #36.)

## [0.39.0] - 2026-10-02
### Added
- Adjustable quantity at mark time, for a med whose dose varies (e.g. adjusted from a reading). A per-dose **Ask for amount when marking** option (in Add/Edit a dose, off by default) adds a `number.<patient>_<time>_<meds>_amount` input per dose: set the amount about to be taken, mark the dose given by any means (dashboard, notification, service), and the matching supply decrements by that amount instead of the dose's configured one. The `medication_reminder.mark_given` service also gains an optional `units` to pass the amount directly (for automations), and the `medication_reminder_dose_given` event carries it. The bundled dashboards show a "Dose amounts" card for the opted-in doses. Off by default, so doses with a fixed amount get no extra field or entity. Builds on the per-dose amounts from 0.28.0. (Requested by @ph-dekeyser on the Home Assistant forum, tracked in #35.)

## [0.38.0] - 2026-10-01
### Added
- Snooze a reminder ("Remind me later"). A new "Remind me later" button on the reminder and missed-dose notifications, and a `medication_reminder.snooze` service, defer a dose's reminder by a configurable delay (default 30 minutes) without marking it given or skipped. The reminder goes quiet and comes back once, later, if the dose is still not handled. The missed-dose escalation is **deferred, not cancelled**, so a snoozed-then-forgotten dose still escalates. The delay is a per-dose `snooze_until` time on the switch; the reminder automation pushes its whole nag/missed window out to the later of the dose time and that snooze. Marking the dose given or skipped, and the daily reset, clear the snooze. The snooze delay is a blueprint input (`Snooze delay (minutes)`) on the mark-given/notification-actions blueprint, so re-import the two reminder blueprints (or re-paste the companion automations) to get the button. The glanceable "needs attention" panel still shows a snoozed-but-untaken dose once past its window; snooze only quiets the phone reminder. (Requested by a community member on the Home Assistant forum, tracked in #32.)

## [0.37.0] - 2026-10-01
### Added
- Skip a dose for the day. A new `medication_reminder.skip_today` service and a "Skip today" button on the reminder and missed-dose notifications clear a dose for the current day without recording it as taken and without deducting any supply. Skipped is a third state, distinct from given and not-given: the switch carries a `skipped_today` attribute and fires a `medication_reminder_dose_skipped` event (visible in history), the `needs_attention` sensor no longer flags it as overdue, and `all_doses_given` counts it as handled (with new `skipped` / `skipped_doses` attributes). The bundled dashboards show skipped doses on the today summary as handled rather than pending. It resets at the daily reset time, and marking the dose given cancels the skip (restoring supply if it had briefly been given). Distinct from the partial-dose skip (0.35.0/0.36.0), which skips one med in a dose that is still taken; this skips the whole dose. The reminder and mark-given blueprints and the companion automations gained the Skip button, so re-import the blueprints (or re-paste the companion automations) to get it. (Requested by a community member on the Home Assistant forum, tracked in #33.)

## [0.36.0] - 2026-09-30
### Added
- Partial-dose skip buttons on the dashboard. A new **Partial-dose skip buttons** option in Reminder settings (off by default) creates, for each scheduled dose that groups two or more meds, a one-tap `button.<patient>_<time>_<meds>_skip_<med>` per med: "Mark given, skip <med>". Pressing it marks the whole dose given with that one med in the `skipped` list, so the dose counts as taken while that med's supply is left alone, the common "one pill was missing" case, without the `mark_given` service. The bundled dashboards (sections, single-card, two-column, caregiver) auto-discover these into a "Took most of it" card that shows only for doses due and not yet given. Single-med and PRN doses get no buttons; skipping more than one med at once still uses the service with a full `skipped` list. Builds on the partial dose marking from 0.35.0 (#30).

## [0.35.0] - 2026-09-30
### Added
- Partial dose marking. The `medication_reminder.mark_given` service takes a new optional `skipped` list naming meds in a grouped dose that were not actually taken. The dose is still marked given, but the supply for each skipped med is left alone, so you no longer have to split a sometimes-missing med into its own dose to keep its count accurate. The skipped meds show as a `skipped` attribute on the dose switch and in the `medication_reminder_dose_given` event (visible in history), and clear on un-mark and the daily reset. Skips are applied when the dose is first marked given, not on a later time-correction. (Requested by a community member on the Home Assistant forum, tracked in #30.)

## [0.34.1] - 2026-09-29
### Changed
- Documentation: aligned the README with the current feature set after cross-checking it against the actual entities, attributes, config fields, events, and services. Added Russian to the Highlights and Acknowledgements language lists; noted that `supplies_low` also trips when a tracked prescription runs out of refills; added day-of-month to the "no false alarms on off-days" list and Patient type to the Settings list; completed the switch attribute contract (`dose_units`, `nag_minutes`, `nag_interval`, `time_format`) and the dose-guard list (`last_taken`); and corrected the dose entity-id example to `switch.<patient>_<time>_<meds>`. No functional change.

## [0.34.0] - 2026-09-29
### Added
- Russian (`ru`) translation of the configuration UI, contributed by @interkom (who first requested localization in #8). Home Assistant loads it automatically for Russian users; any untranslated key falls back to English. Completed to 100% coverage against `en.json`, including the new refills-remaining fields.

## [0.33.0] - 2026-09-29
### Added
- Prescription refills remaining. Each tracked supply can now hold an optional **Refills remaining** count (in Track a medication supply / Edit a supply): the number of refills the pharmacy script still allows, separate from the pill-count on hand. Each press of the refill button counts it down by one, and the supply exposes `refills_remaining`, `refills_configured`, and `refills_out` attributes. When it reaches zero, `binary_sensor.<patient>_supplies_low` turns red (with a `refills_out` list of which prescriptions are out) so an automation can prompt to book a doctor visit and get a new prescription before running out. Leave it at 0 to skip refill tracking; existing supplies are unaffected. (Requested by a community member on the Home Assistant forum, tracked in #31.)

## [0.32.2] - 2026-09-25
### Changed
- Documentation: Home Assistant's auto-generated device page sorts dose entities alphabetically by name, so in 12-hour time format the AM/PM dose times can read out of chronological order. Noted in the README, with the fixes: the bundled dashboards sort by each dose's scheduled time and are unaffected, and switching a patient to 24-hour time format also sorts correctly on that device page. No functional change.

## [0.32.1] - 2026-08-26
### Fixed
- "Needs attention" and "All doses given" now roll their day over at the patient's daily reset time instead of midnight. A dose left un-given late in the evening cleared its red "needs attention" the moment the clock passed midnight, even with a later reset time set, because those two sensors judged the day by the calendar date while the dose switches already reset at the configured time. They now use the same daily-reset boundary the switches use, so a late dose keeps nagging until the reset time passes. Set the reset time (Settings) to a small-hours value like 03:00 or 06:00 to give late doses that grace; the default 00:01 behaves as before. (Reported by Tomoyochan in #28.)

## [0.32.0] - 2026-08-20
### Added
- Italian (`it`) translation of the configuration UI, contributed by @apilone (#26). Home Assistant loads it automatically for Italian users; any untranslated key falls back to English.

## [0.31.2] - 2026-08-20
### Fixed
- Removing a dose or a supply now deletes its entities instead of leaving them behind. "Remove a dose" and "Remove a supply" dropped the item from the configuration but never removed the matching entities, so a removed supply's number and refill button (and a removed dose's switch, plus a PRN dose's log button and its last-taken / doses-today / days-this-month / dose-guard entities) lingered as "unavailable" under the patient. They are now pruned on removal, the same as an edit already prunes a renamed dose, which also fixes the same leftovers when a PRN dose's time or medications are edited. Delete any leftover unavailable entities once from the device page.

### Changed
- German translation brought to full coverage by @RookieIVG (#23), filling the cost-tracking (0.27.0) and per-dose amount (0.28.0) keys.

## [0.31.1] - 2026-08-20
### Fixed
- Supply counts could drift in both directions during normal use. The per-dose decrement tracking lived only in memory, so an entry reload (the options flow reloads on every Configure change) or a restart between marking a dose given and un-marking it dropped the restore or let a re-toggle double-count (both leave the count too low). Two other paths inflated a count: un-marking a dose on a nearly empty supply restored the full per-dose amount even though less had actually come off, and un-marking after a refill or a manual correction added the dose back on top of the new value. The tracking is now persisted across reloads and restarts, records the exact amount removed, and is cleared by a refill or a manual set. If a count has already drifted, set that supply number to the true count once and it will hold.

## [0.31.0] - 2026-08-19
### Added
- Rolling 30-day usage sensor for as-needed (PRN) meds: `sensor.<patient>_<med>_days_this_month` counts the distinct days a PRN med was logged in the last 30 days, with a `dates` attribute listing which days (an archive you can keep). Aimed at meds with a days-per-month limit, e.g. acute pain or migraine medication kept under about 10 days a month to avoid overuse. Restart-safe, and the window rolls forward on its own. (Requested by alva-seal in #21.)

### Fixed
- The reminder notification now clears whenever a dose is marked given, not only when its "Mark given" button is tapped. Marking a dose from the dashboard, an NFC tag, or the `mark_given` service left the notification on the phone; the mark-given automation now also triggers on the `medication_reminder_dose_given` event and clears the `med_<oid>` / `med_missed_<oid>` tags. Re-import the mark-given blueprint (or re-paste `companion-automations.yaml`). (Reported by RobertGalatNordic in #22.)

## [0.30.0] - 2026-08-14
### Added
- Spanish (Latin America) translation (`es.json`) of the configuration UI, contributed by @markjimenezpy (#19). Home Assistant loads it automatically for Spanish users; any untranslated key falls back to English.

## [0.29.0] - 2026-07-31
### Added
- Dashboards now show a dose's amount next to the medication when "Units consumed (this dose)" is set (e.g. "Marcoumar ½"), so a half-pill day reads differently from a full one at a glance. Fractions render as ½/¼/¾, whole numbers as-is, and doses left on the supply default are unchanged. The dashboards are copy-in, so re-paste the one you use to pick it up. (Requested by ph-dekeyser in #18.)

## [0.28.3] - 2026-07-31
### Fixed
- The Buy me a coffee button rendered at full resolution in the HACS info panel. It is now a repo-hosted image sized to 42px, since markdown (unlike the old HTML tag) cannot set image dimensions and HACS strips HTML.

## [0.28.2] - 2026-07-31
### Fixed
- README images now render in the HACS info panel. They were using relative paths and raw HTML `<img>` tags, which HACS strips or cannot resolve, so it blanks the image source. All images are now markdown with absolute raw URLs, and the logo has a smaller copy so it displays at a sensible size. No functional change to the integration.

## [0.28.1] - 2026-07-31
### Changed
- Set `integration_type` to `service` in the manifest, so the integration presents correctly in the Home Assistant integrations UI instead of falling back to the generic default. Suggested by @frenck during the HACS default-store review. No functional change.

### Notes
- The integration was merged into the [default HACS store](https://github.com/hacs/default/pull/8536), so it now installs by searching HACS directly, with no custom repository needed.

## [0.28.0] - 2026-07-24
### Added
- Per-dose consumption amounts, with fractions. "Units consumed per dose" now accepts fractional amounts (e.g. `0.5` for half a pill), and each dose has an optional **Units consumed (this dose)** field that overrides the medication's default. This lets a single supply track a medication taken at different amounts on different days (e.g. half a pill most days, a whole pill on a couple) without a second supply or a helper automation: add two doses with the same medication name, set the amount on each. Un-marking a dose restores exactly what it decremented. Existing whole-number setups are unchanged.

## [0.27.0] - 2026-07-11
### Added
- Optional per-medication cost tracking. **Configure, Supplies** (Track a supply or Edit a supply) now has a **Cost per unit** field. Set it and the supply's `number` entity exposes `cost_per_unit`, `value_on_hand`, `cost_per_dose`, and `est_monthly_cost` attributes; the monthly estimate uses the same schedule cadence as the run-out date, so it is 0 for as-needed doses. Leave the cost at 0 to skip it, and existing supplies are unaffected until you set one.
- French translation (`fr.json`) of the configuration UI. Home Assistant loads it automatically for French users; any untranslated key falls back to English.

## [0.26.0] - 2026-07-03
### Fixed
- The `simulate_med_reminder` example script now applies its field defaults when called without them (e.g. from a dashboard button), so it no longer renders an invalid `notify.` service; a bare call sends a sample reminder to `persistent_notification`.

### Added
- Caregiver and admin dashboards for a roles split. `dashboards/lovelace-caregiver.yaml` is a simplified, safe-to-share view (status, mark given, as-needed logging, low-supply refill buttons, current medications) with no config and no editable supply counts. `dashboards/lovelace-admin.yaml` is the manage-and-audit view (per-patient setup audit, editable supply counts, attention/guard sensors, History/Logbook pointers for adherence and who marked or refilled, and a test-reminder button). Give caregivers a non-admin Home Assistant user and the caregiver dashboard, and mark the admin dashboard "Admin only". See "Roles & sharing" in the README.
- Tapping a notification's body (not an action button) can open a dashboard. Every notification blueprint (dose reminders, early-dose warning, low-supply reminder, un-mark alert) gained an **Open dashboard when the notification is tapped** input (or a `dashboard_path` variable in the companion automations); set it to a Lovelace path like `/lovelace-meds/0` and it wires `clickAction` (Android) and `url` (iOS) into the notification. Re-import the blueprints to get it.

## [0.25.2] - 2026-07-03
### Added
- Responsive dashboard `dashboards/lovelace-sections.yaml`: a Sections-view layout that shows one clean column on a phone and up to three columns on a tablet or desktop, from the same auto-discovering cards. Paste it into a dashboard's Raw configuration editor.

### Changed
- The dashboards' Current medications card now lists each medication's dose times and cadence (daily, chosen weekdays, every N days, on/off cycle, monthly, or as-needed), so the provider-facing card shows the "when" as well as the "what".
- Each dashboard file now opens with a banner naming exactly where to paste it (Add Card, Manual for the single-card files; Raw configuration editor for the Sections dashboard), to avoid pasting the wrong one.
- Documented that the reminder's Mark given button shows on the notification on Android and is revealed by long-pressing (or pulling down) the notification on iPhone.

## [0.25.1] - 2026-07-01
### Changed
- The refill button now shows which refill mode it uses, making the per-supply **Add on refill (package refill)** setting easier to discover. It exposes `refill_mode` (`set` or `add`) and `refill_amount` attributes and uses a distinct icon per mode (a plus-package in add mode). It also now carries `patient` / `medication` attributes so it can be placed on a dashboard alongside the supply (proposed by @RookieIVG in #15). The entity id stays `<med> refill` in both modes, so existing automations keep working.

## [0.25.0] - 2026-06-30
### Added
- Per-supply refill mode. A supply's refill button still defaults to setting the count to the configured refill amount, but you can now switch it to **Add on refill (package refill)**, which adds the refill amount to what is left (e.g. 17 + 30 = 47, capped at the max) instead of resetting. Set it per supply in **Configure, Supplies** under Track a supply or Edit a supply. Requested in a GitHub issue (#12).

### Changed
- Added a translation coverage check (a Translations CI job and `scripts/check_translations.py`) plus a contributor guide at `translations/README.md`, so it is easy to see which locales are missing keys after a release. Locales without a key fall back to English, so a gap never breaks anything.

## [0.24.1] - 2026-06-30
### Added
- German translation, contributed by @RookieIVG (#10), and Dutch translation, contributed by @VGrol (#11). Home Assistant loads the matching locale automatically.

## [0.24.0] - 2026-06-23
### Fixed
- Tracked supplies can now be edited. "Track a supply" was add-only, and because a config-flow form cannot change its other fields when you pick a medication from the dropdown, choosing a med never loaded its current units / threshold, and re-saving an already-tracked med silently collided on the same supply entity (so the numbers appeared not to change). **Configure, Supplies** now has an **Edit a supply** step that pre-fills the chosen medication's current units, per-dose, threshold, and refill amount so you can change them, and **Track a supply** now rejects a medication that already has a supply (pointing you to Edit). Reported in #9.

## [0.23.3] - 2026-06-23
### Changed
- The every-N-days interval now accepts up to 365 days (was capped at 60), so quarterly meds (every ~90 days), semi-annual, and yearly doses fit the interval schedule. (Requested in a GitHub issue.)

## [0.23.2] - 2026-06-23
### Fixed
- Reminder notifications now follow the patient's 12-hour / 24-hour time-format setting. The reminder, missed-dose, early-dose, and un-mark alerts previously always showed 12-hour time (e.g. "6:00 PM") even when the patient was set to 24-hour, so the text now matches the dose entities and dashboard. Re-import the blueprints to pick this up.

## [0.23.1] - 2026-06-17
### Fixed
- Two doses with the same time and the same medications no longer silently collide into one switch entity. The Add and Edit dose steps now reject a duplicate time + medication with a clear error (the dose's entity id is its time plus medications, so a duplicate would have dropped one of them).
- Reminder and dashboard times now use a portable 12-hour format, so they render on a Windows-hosted Home Assistant instead of erroring on the non-portable `%-I` strftime flag. Notifications keep the no-leading-zero look (e.g. "8:00 AM"); the example dashboards show a leading zero ("08:00 AM"). Re-import the blueprints to pick this up.
- A stray `notify.` prefix on a patient's notify target is now stripped when saved, so a mistakenly entered `notify.mobile_app_x` cannot turn the reminder service call into `notify.notify.…`.

### Changed
- Reminder settings now notes that the re-nag interval works best as a multiple of 5, since reminders are evaluated on a 5-minute tick.

## [0.23.0] - 2026-06-17
### Added
- Optional critical missed-dose alert. The reminders blueprint has a new **Critical missed-dose alert** toggle (and the companion automation a `critical_missed` variable) that makes the missed-dose notification override Silent and Do Not Disturb: `interruption-level: critical` plus a critical sound on iPhones, and a high-importance channel on Android, in one payload. Off by default (normal time-sensitive). iPhones need Critical Alerts allowed for the Home Assistant app; re-import the blueprint to get the new toggle.

## [0.22.1] - 2026-06-17
### Changed
- Grouped the Configure menu into submenus to keep it short: **Doses** (add / edit / remove), **Supplies** (track / remove), **Medication details** (add / edit / remove), and **Reminder settings**. Each action is one tap deeper, but the top menu is now four items instead of nine.

## [0.22.0] - 2026-06-17
### Added
- Edit medication detail. **Configure** has a new **Edit medication detail** step: pick a medication that already has detail, change anything on a form pre-filled with its current values, and save to update it (no re-typing). Pairs with the existing Add and Remove medication detail steps.

## [0.21.1] - 2026-06-17
### Changed
- Polished the Configure menu: retitled "Manage doses" to "Manage medications" (it also covers supplies, medication detail, and reminder settings), and shortened the supply options to "Track a supply" and "Remove a supply".

## [0.21.0] - 2026-06-16
### Added
- Edit a dose in place. **Configure** has a new **Edit a dose** step: pick a dose, change anything on a form pre-filled with its current values, and save to replace it (no remove-and-re-add, no retyping). Editing only the schedule keeps the same entity and its history; changing the time or medications starts a fresh entity, and the old one is pruned so it does not linger as unavailable. (Requested by GitHub user weswark.)

## [0.20.2] - 2026-06-16
### Fixed
- A dose marked given could revert to "not given" after an ungraceful Home Assistant shutdown (crash, OOM-kill, power loss, hard reboot) shortly after it was marked, a double-dose risk. The give-time was only flushed to disk by Home Assistant's periodic restore dump (about every 15 minutes) and on a graceful stop. It is now written to a dedicated store on every mark, un-mark, and daily reset, so the given state survives ungraceful shutdowns too. Doses already marked given are migrated to the store on upgrade, and the store is removed when a patient is deleted.

## [0.20.1] - 2026-06-16
### Added
- Un-mark alert: an optional companion automation and blueprint (`unmark_alert.yaml`) that notifies caretakers when a dose that was marked given is un-marked (flipped back to not given), so an accidental tap by another caretaker is visible instead of silent. Fires on the `medication_reminder_dose_undone` event; the daily reset does not trigger it.

### Changed
- Medication detail now picks the medication from a dropdown of the ones already used in the patient's doses, instead of a free-text field, so detail can only attach to a real medication and cannot be misspelled into an orphaned duplicate. If a patient has no doses yet, the step explains to add one first.
- Supply tracking likewise picks the medication from a dropdown of the doses, so a tracked supply always matches a dose and decrements, instead of a free-typed name that could silently never decrement and trip the Repairs warning. (Prompted by GitHub issue #5.)

## [0.20.0] - 2026-06-16
### Added
- Per-medication detail. In **Configure** you can now add reference info for a medication, kept separate from the short dose name: a full name, strength (e.g. "5mg"), brand, the condition it was prescribed for, and a dosage summary (e.g. "2 tablets twice a day"). A new `sensor.<patient>_medications` lists every medication the patient takes (gathered from their doses), enriched with that detail; its state is the count of distinct medications, and its `medications` and `summary` attributes give a ready-to-share "current medications" list to hand a vet or doctor. (Suggested by GitHub user VGrol.)

## [0.19.0] - 2026-06-15
### Added
- Over-dose guard for as-needed (PRN) doses. When you add a PRN dose you can set a **minimum number of hours between doses** and a **maximum number of doses per day** (0 for either means no limit). With at least one set, the dose gains a `binary_sensor.<patient>_<med>_dose_guard` (device class `problem`) that turns on when taking another dose right now would be too soon (within the interval since the last log) or would exceed the daily cap. It only warns, never blocks, and exposes `too_soon`, `over_cap`, `next_allowed`, `doses_today`, and `remaining_today` attributes for dashboards and automations. This is the "no less than 4 hours apart" pain-med case. (Idea from community member IOT7712.)

## [0.18.5] - 2026-06-15
### Fixed
- README screenshots render correctly on the HACS info page again. Repository housekeeping moved the images into an `images/` folder; the previous release's README still pointed at the old paths, so this release ships the updated README with absolute image URLs. No change to the integration itself.

## [0.18.4] - 2026-06-15
### Changed
- Renamed the repository from `ha-medication-reminder-hacs` to `ha-medication-reminder` (the HACS default store does not allow "HACS" in repository names). Updated the documentation and issue-tracker URLs, README links and images, and blueprint source URLs. The integration domain (`medication_reminder`) and your existing setup are unchanged; HACS follows the rename automatically.

## [0.18.3] - 2026-06-15
### Changed
- Dropped the alpha label now that the integration has been through real-world user testing. The README and repository description no longer mark it as alpha. The safety guidance stays: it is a reminder aid, not a medical device, so confirm dosing with your doctor or vet.

## [0.18.2] - 2026-06-15
### Added
- Brand icon bundled with the integration (`custom_components/medication_reminder/brand/icon.png` and `icon@2x.png`), so the Medication Reminder logo shows on the HACS card and in Settings, Devices & Services. Home Assistant 2026.3 and later loads brand images directly from the integration, so no entry in the home-assistant/brands repository is needed; on older versions there is no change.

## [0.18.1] - 2026-06-14
### Fixed
- A tracked supply whose medication name contains a slash (combo drugs and fractional doses such as `Carbimazol 5mg (1/2)`, `TMP/SMX`, or `Lisinopril/HCTZ`) no longer warns "no matching dose" and now decrements correctly. Medication strings are split into separate meds only on `&`, `+`, a comma, or a slash with spaces around it; a bare slash is kept as part of the name. (Reported by a community member.)
### Changed
- Dashboards: the schedule overview now lists each patient's timed doses first (sorted by time) and groups as-needed (PRN) doses at the bottom of their block, instead of the as-needed ones floating to the top. Re-copy `lovelace-card.yaml` or `lovelace-card-2col.yaml` to pick this up. (Suggested by a community member.)

## [0.18.0] - 2026-06-10
### Added
- As-needed (PRN) doses now track **how many were taken today**. Each PRN dose gains a `sensor.<patient>_<med>_doses_today` count that increments on every Log dose press (or `log_dose` call) and resets at the patient's daily reset time, restart-safe, so you can answer "how many doses of this have I had today?" at a glance. The bundled dashboards' "As needed (PRN)" card now shows it next to the Log dose button and last-taken time (re-copy the dashboard to pick it up). (Suggested by a community member.)
### Fixed
- Dashboards: the status banner no longer throws a template error when another integration also exposes a `*_needs_attention` sensor (e.g. a plant monitor). The medication banner now only counts sensors that carry a `patient` attribute. Re-copy `lovelace-card.yaml` or `lovelace-card-2col.yaml` to pick this up.

## [0.17.0] - 2026-06-10
### Added
- As-needed (PRN) doses now record **when they were last taken**. Each PRN dose gains a `sensor.<patient>_<med>_last_taken` (device class `timestamp`) that updates every time the dose is logged and survives restarts, so you can see how long it has been since the last one.
- New **`medication_reminder.log_dose` service** to log a PRN dose at a specified time. Target a "Log dose" button and pass an optional `taken_at`; with no time it records "now" (the same as tapping the button). This is the "Specify Time" counterpart for PRN meds, matching `mark_given` for scheduled doses. Logging via the service decrements the supply and updates the "last taken" sensor just like a button tap.
- The bundled dashboards' "As needed (PRN)" card now shows each med's "last taken" time alongside its Log dose button. Re-copy the dashboard to pick this up.
### Notes
- This is the groundwork for a PRN over-dose guard (warn when a med is logged again sooner than a set interval, e.g. a pain med taken no less than 4 hours apart); the warning automation builds on the new "last taken" sensor next.

## [0.16.0] - 2026-06-09
### Added
- New **`medication_reminder.mark_given` service** to record a dose taken at a specified time. Target a dose switch and pass an optional `given_at`; with no time it records "now" (the same as tapping the switch). This is the "Specify Time" counterpart to the one-tap "Take Now", e.g. logging at 9:00 that a dose was actually taken at 8:00. Correcting the time on a dose already marked given updates the timestamp without re-warning or re-decrementing supply, and the early-dose warning now reflects the recorded give-time.
### Changed
- Bundled dashboards: the today-summary lines (overdue, upcoming, and "already given") now lead with the medication and only show the patient name in multi-patient households, so a single-patient setup reads "Macrogol at 21:42" instead of "Bossie Macrogol at 21:42". Re-copy the dashboard to pick this up.

## [0.15.1] - 2026-06-09
### Changed
- As-needed (PRN) display polish: a PRN dose is now named by its medication (e.g. "Ibuprofen (as needed)") instead of a meaningless time, and the schedule-overview no longer shows a placeholder 00:00 for it. Re-copy the bundled dashboard to pick up the schedule-overview change.

## [0.15.0] - 2026-06-09
### Added
- New **monthly (day-of-month)** dose schedule type: a dose fires on one or more chosen days of the month (e.g. the 1st, or the 1st and 15th). A chosen day past a given month's length (the 31st in February) clamps to that month's last day, so a monthly dose is never silently skipped. It works with the next-dose sensor, calendar, supply run-out estimate, and dashboards like the other schedule types.

## [0.14.0] - 2026-06-09
### Added
- New **"As needed (PRN)"** dose schedule type, for medications taken only when needed (pain meds, rescue inhalers, etc.). A PRN dose never reminds, nags, or shows as overdue, and stays off the next-dose sensor and calendar.
- A **"Log dose" button** on each PRN dose. Pressing it records one dose and decrements that medication's tracked supply, with no once-per-day limit, so meds taken several times a day are each counted and refill / run-out tracking stays accurate. (PRN doses have no schedule, so the daily on/off switch does not count them.)
- The bundled dashboards (`lovelace-card.yaml` and `lovelace-card-2col.yaml`) gain an **"As needed (PRN)"** card holding the Log dose buttons, and label PRN meds as "As needed" in the schedule overview.

## [0.13.1] - 2026-06-02
### Added
- Inline hint on the dose "Medications" field, explaining the separators (&, +, /, or a comma) used to track each medication individually.
### Changed
- All entities now use `has_entity_name`. Each entity's name is composed from its patient device (e.g. "Kaupo Needs attention") rather than repeating the patient in the name string. Friendly names display the same as before and existing entity IDs are unchanged; new installs get slightly cleaner entity IDs.
### Documentation
- New "Safety & fail-safes" section in the README summarizing the integration's safety behaviour (fail-safe overdue detection, missed-dose escalation, the early-dose warning, reversible marking, restart-safe state, supply run-out protection, the Repairs misconfiguration check, and off-day alarm suppression), plus a "Fail-safe by design" highlight. No functional change.

## [0.13.0] - 2026-06-02
### Added
- Next-dose sensor per patient (`sensor.<patient>_next_dose`, device class `timestamp`): the time of the soonest upcoming dose, computed from each dose's schedule (any schedule type). Handy for dashboards and "remind me before" automations; its attributes include the medications for that dose.
- Medication calendar per patient (`calendar.<patient>_medication`): a read-only calendar with one event per due dose, which makes the every-N-days and on/off-cycle schedules easy to see laid out over the weeks.
- Downloadable diagnostics for a patient entry (config plus the current state of every entity it created), to make supporting issues easier.
- Repairs warning when a tracked supply's medication matches no dose, so it would never decrement. It appears under Settings, Repairs and clears itself once you fix the spelling or remove the supply.

## [0.12.0] - 2026-06-01
### Added
- On/off cycle schedules (e.g. 21 days on / 7 days off), for cyclic regimens like oral contraceptives or cyclic HRT. When adding a dose, choose schedule type "On/off cycle", set the days on and days off, and a start date; the dose is due through the on-stretch and skipped through the off-stretch, repeating. Exposed on each dose switch as `cycle_on` / `cycle_off`, and honoured by the status sensors, supply run-out estimate, companion automations, and dashboard via the shared `is_due` rule.
- One-tap refill button per tracked supply (`button.<patient>_<med>_refill`). Pressing it restocks that medication to its configured refill amount instead of editing the number by hand. It fires a `medication_reminder_supply_refill` event that the supply number listens for.
- Test suite and CI. A `tests/` directory with pytest unit tests for the schedule logic (day-of-week, every-N-days, on/off cycle, and run-out cadence), plus GitHub Actions workflows running pytest and hassfest on every push and pull request.

## [0.11.2] - 2026-06-01
### Fixed
- Doses marked given before 0.11.1 (which have no stored give-time) no longer drift to the restart time on every reboot. On restore, a given dose with no recorded `given_at` now adopts its last known change time and keeps it, so the dashboard's "Already given at ..." freezes instead of changing each restart. Doses marked given from 0.11.1 onward already keep their exact give-time.

## [0.11.1] - 2026-06-01
### Fixed
- The dashboard's "Already given at ..." time no longer resets after a Home Assistant restart. Each dose now records a `given_at` timestamp when it is marked given and persists it across restarts (the on/off state was already restart-safe; only the displayed give-time was resetting to the startup time). The dashboard reads `given_at`, falling back to `last_changed` for doses that were already given before upgrading.

## [0.11.0] - 2026-06-01
### Added
- Every-N-days dose schedules (e.g. every other day, every third day). When adding a dose you can now choose the schedule type "Every N days" with an interval and a start date; the dose is due on the start date and every N days after. Day-of-week scheduling is still the default, and existing doses are unchanged (they default to the day-of-week behaviour). Each dose switch now also carries `schedule_type`, `interval_days`, `anchor_date`, and a computed `scheduled_today` attribute, and a single `is_due` rule decides "due today" for the status sensors, the supply run-out estimate, the companion automations, and the dashboard. Suggested by a community member.

## [0.10.0] - 2026-06-01
### Added
- Early-dose warning, a soft over-dose guard. The dose switch now fires a `medication_reminder_dose_given` event when a dose is marked given, carrying `patient`, `dose_time`, `medications`, `days`, `notify_service`, `scheduled_today`, and `minutes_early`. The new `med_early_given` companion automation listens for it and notifies the caretaker when a dose is marked given well before its scheduled time (default 30 minutes early; set `early_grace_minutes: 0` to warn on any early marking). It warns rather than blocks, so you keep control, and the warning carries two action buttons (Companion app): "undo" un-marks the dose if it was a mistake, "intended" dismisses. Un-marking a dose (the undo, or a manual toggle-off) now restores that dose's supply count via a new `medication_reminder_dose_undone` event; the daily reset does not restore, since a given dose was actually taken. Idea from community member IOT7712.
- Importable blueprints for every companion automation (reminders and missed-dose escalation, mark given from notification, low-supply refill, early-dose warning), under `blueprints/automation/medication_reminder/`. Add them with a one-click import and update them by re-importing, instead of copy-pasting YAML. Copying `companion-automations.yaml` still works as the alternative.

## [0.9.0] - 2026-05-31
### Added
- Supply and refill tracking, per medication. In Configure you can now "Track a medication supply" with the units on hand, units consumed per dose, a low-stock threshold, and a refill amount. Each tracked medication gets a settable `number` entity that decrements when a dose containing that medication is marked given today (once per dose per day, restart-safe, and never on the daily reset). It exposes `doses_left` and an `est_runout_date` computed from the schedule. A per-patient "supplies low" `binary_sensor` (device class `problem`) goes red when any supply reaches its threshold, and a new companion automation sends a refill reminder. Idea from Home Assistant Community member Tadies, who built it on a dashboard with counter helpers.

## [0.8.0] - 2026-05-30
### Added
- Day-of-week scheduling per dose. When adding a dose you can pick which days it applies to (Monday through Sunday); defaults to every day. A dose is only reminded, counted as pending, or flagged overdue on its scheduled days. Exposed as a `days` attribute, which the companion automations and the status sensors respect. Existing doses default to every day, so nothing changes for them.

## [0.7.0] - 2026-05-30
### Added
- Time format option (12-hour or 24-hour) in Reminder settings. Dose entity names show the time in the chosen format (e.g. `2:00 PM` or `14:00`). Exposed as a `time_format` attribute. Defaults to 12-hour, so existing setups are unchanged.

## [0.6.0] - 2026-05-30
### Added
- Per-patient "needs attention" sensor (`binary_sensor`, device class `problem`): red when a dose is overdue (past its time by the nag window and still not given), green when all is well. It re-evaluates on a 60-second timer so it trips on elapsed time alone, with no interaction, and fails safe toward "problem" rather than a false "all clear". Drives a simple red/green status panel and any light, siren, or notification you wire to it.

## [0.5.0] - 2026-05-30
### Added
- Patient type (Person, Dog, Cat, Bird, Rabbit, Other), chosen in the config flow and editable in Reminder settings. It sets the icon on the patient's "all doses given" sensor and is exposed as a `patient_type` attribute. Dose switches keep the pill icon.

## [0.4.0] - 2026-05-30
### Added
- Per-patient `binary_sensor` that is on when all of that patient's doses are given today, with `total`, `given`, `remaining`, and `pending` attributes. Useful for automations and dashboards.

## [0.3.0] - 2026-05-30
### Added
- Per-patient reminder settings in the UI (Configure, Reminder settings): daily reset time, nag window, and re-nag interval. These are exposed as switch attributes (`nag_minutes`, `nag_interval`) that the companion automations read, so changes take effect with no YAML edits.

## [0.2.2] - 2026-05-30
### Changed
- Dose entity names now show the medications inline, e.g. `Buddy 2:00 PM (Trazodone)`, so the toggle list matches the summary card.

## [0.2.1] - 2026-05-30
### Changed
- Dose entity names now display the time in 12-hour format (e.g. `2:00 PM` instead of `14:00`).

## [0.2.0] - 2026-05-29
### Added
- Per-patient notify target, selectable in the config flow and editable via the options flow.
- `notify_service` attribute on each dose switch, so the companion automations route reminders to the right person or group per patient.

## [0.1.0] - 2026-05-29
### Added
- Initial alpha release.
- UI config flow: add a patient, then add or remove doses (time + medications).
- One switch per dose (on = given today), grouped under a device per patient.
- Daily reset of all doses at 00:01; given/not-given state survives restarts.
- Companion automations for actionable, nagging, missed-dose reminders.
- Bundled dashboard card (12-hour summary + auto-entities).
