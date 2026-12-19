# GPS fixtures shared by Android, iOS and the server

Scripted outings with the result the app must show. Every platform runs the same files and must agree
(`docs/PLAN_GPS.md`, section 4). The files are JSON, one per scenario.

## Format

```json
{
  "description": "what the scenario does",
  "now_ms": 181000,
  "events": [
    {"type": "fix", "t_ms": 0, "lat": 19.4325977, "lon": -99.1331951, "accuracy_m": 4.0, "alt_m": null},
    {"type": "pause", "t_ms": 60500},
    {"type": "resume", "t_ms": 120000},
    {"type": "restart", "t_ms": 300000}
  ],
  "expected": {
    "distance_m": 366.316, "moving_ms": 118000, "elapsed_ms": 121500, "splits_ms": [],
    "avg_pace_s_km": 322.13, "current_pace_s_km": 313.53,
    "gait": "run", "gps_status": "good", "trail_kinds": ["moving", "gap", "moving"]
  }
}
```

- All times are milliseconds since the start of the outing (`t_ms` of a fix is the time of the fix; the app also
  receives it at that same moment). `now_ms` is when the screen is read.
- Events are in order. `fix`: a GPS fix (`accuracy_m` is 999.0 when the phone gave none). `pause` / `resume`: the
  person taps Pause / Continue (no fixes arrive in between). `restart`: the app process died after the last event
  and comes back at `t_ms`; the points saved so far are read again and the time from the last point to `t_ms`
  counts as a pause.
- `expected` (at `now_ms`): distance, time in movement, running clock (pauses excluded), kilometer splits (time in
  movement of each), average pace and pace right now in s/km (`null` = shown as "–:––"), `gait` (`still`, `walk`,
  `run`), `gps_status` (`good`, `weak`, `none`) and `trail_kinds` (the drawn route as runs of `moving` and `gap`).
- Tolerance when comparing: 1 m for distances, 1000 ms for times and splits, 1 s/km for paces. Text and the number of
  items must be equal.

## The expected values are recorded, not computed by hand

`expected` is what the Android engine does under the current `apps/shared/gps_rules.json` (the first recording was
the Android app before the engine was extracted; since G5 each rule change re-records only the fixtures it touches,
and the commit explains the diff). Odd results are part of the record: the point of the fixtures is to see them.
`recovery` still counts its plausible jump over the dead time as moving time (more than the clock): the replay does
not cut the step at a pause that starts at the last saved fix.

## Regenerating

- Events: `python scripts/gps_fixtures.py` (deterministic: seeded noise). An existing `expected` block is kept.
- Expected: `cd apps/android && GPS_FIXTURES_RECORD=1 ./gradlew testDebugUnitTest --tests '*OutingFixturesTest'`
  rewrites the `expected` blocks from the current Android behavior. Review the diff of the JSON files.
- Android test: `OutingFixturesTest` (reads this folder through `../../shared/gps_fixtures`).
