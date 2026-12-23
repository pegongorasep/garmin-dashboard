# Plan: workout time without manual pauses

Agreed with Pedro on 2026-12-23 (case: an Apple Watch run paused by hand showed 24:48 and 8:11 /km in the app
against 21:28 and 7:05 /km on the watch).

## Rule (lives on the server)

- Time of a workout = total (end − start) − **manual** pauses. Auto-pause and standing still without pausing count.
- When the source cannot tell manual from automatic pauses: time = total − all pauses.
- Pace uses that same time. Nothing uses "moving time".

## What the apps send (facts only, no rule)

New optional fields of the standard activity (`web/sources/standard.py`); old app versions keep working without them:

- `pausa_manual_s`: seconds paused by the person.
- `pausa_auto_s`: seconds paused by the watch on its own.
- `pausa_s`: seconds paused when the kind is unknown.

`duracion_s` stays as it is (end − start) so old servers and old apps agree; the server derives the time shown.

## Phases (one local commit each)

1. **Server.** Migration 0077: three nullable columns on the activity row. `standard.py` validates them (>= 0, sum <= total).
   One pure function gives the counted time from total and pauses; `duracion_s` stored = counted time. Tests first:
   manual only, auto only, unknown, none, absurd values. Check `web/sources/dedupe.py` (it matches by duration).
2. **iOS.** Read `HKWorkout.workoutEvents`: `.pause/.resume` → manual, `.motionPaused/.motionResumed` → auto. No events but
   `duration` < total → `pausa_s` = the gap. Failing test first in `SourcesTests`. Diagnostic gains the pause counts per kind.
3. **Android.** Read `ExerciseSessionRecord.segments` of type PAUSE → `pausa_s`. Same test and diagnostic.
4. **Re-send what was already uploaded: the server asks for it.** No one-off code in the apps. Every answer of the
   upload endpoint carries `"releer": {"id": N, "dias": D}` (`RESCAN_ID`/`RESCAN_DAYS`, constants on the server). Each app
   keeps the last id it obeyed; when the server's is higher it sets `rescanSince` to D days back (capped by its own
   `maxRescanDays`, the mechanism already exists) and stores the id. A first connection just stores the id (nothing to
   re-read). To make every installed app re-read again later: raise `RESCAN_ID` and deploy the web. The server updates by
   `source_id`, so nothing is duplicated. This release ships with id 1, so apps re-read once when they update.
5. **Garmin tube.** `dashboard/construir/actividades.py`: pace from `duration`, not `movingDuration`.

## Open

- Apple does not document which events its own Workout app saves for auto-pause: confirm with a real watch through the
  diagnostic of phase 2 before trusting the manual/auto split.
- Whether Samsung, Fitbit or Garmin write PAUSE segments to Health Connect is unknown; the diagnostic will tell.
- iOS needs a new App Store build; until people update, everything stays as today.
