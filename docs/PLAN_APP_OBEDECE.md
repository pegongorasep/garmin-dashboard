# Plan: the apps collect and obey, the server decides

Agreed with Pedro on 2026-12-23, right after docs/PLAN_PAUSAS.md: fewer store releases. Not in scope (Pedro said no):
remote texts for native screens, moving native screens to the web.

## Contract (additive; old apps and old servers keep working)

### Server -> app: `fuentes` in `GET /api/app/version` and in every `POST /api/app/actividades` answer

```json
"fuentes": {
  "activa": true,
  "releer": {"id": 1, "dias": 30},
  "diagnostico": {"id": 0},
  "max_dias_releer": 30,
  "lote": 20,
  "cada_min": 15,
  "fc_min": 25, "fc_max": 250,
  "extras": []
}
```

- The top-level `releer` stays too (build 13 reads it there); newer apps read `fuentes.releer` and fall back to it.
- `activa: false` = the app reads nothing from the health store and uploads nothing until it is true again (kill switch).
- `diagnostico.id` higher than the last one obeyed (connected apps only) = send a diagnostic-only upload now, store the id.
  A first connection just stores it. Same rule shape as `releer`.
- `max_dias_releer`, `lote`, `cada_min`, `fc_min`, `fc_max` replace the compiled constants. The app keeps the last config it
  received (like the GPS rules) and clamps every number to a safe range (days 1..90, batch 1..50, minutes 15..1440,
  bpm 20..260, fc_min < fc_max); a missing or bad value = the compiled default.
- `extras`: names of workout metadata the server wants, off for now (`[]`). iOS: keys of `HKWorkout.metadata` (for example
  `HKElevationAscended`, `HKIndoorWorkout`), which need no new permission. Android: Health Connect has no such bag; it sends none.
- All of it lives in one place on the server (`web/sources/config.py`), so changing a number is one edit and a web deploy.

### App -> server: new optional fields of each activity

- `tipo_origen`: the raw exercise type code of the platform (HKWorkoutActivityType raw value / Health Connect exerciseType).
  `tipo` stays as it is; the server only stores the raw code for now (a later remap needs no app release).
- `pausas`: list of `[kind, from_s, to_s]`, seconds from the start, kind `"manual" | "auto" | "pausa"` (unknown), at most
  200 entries, sorted, inside the workout. The sums `pausa_manual_s/pausa_auto_s/pausa_s` keep being sent and keep being
  what the rule uses today.
- `extras`: object with only the keys the server asked for: value = number, boolean, short string (<= 40), or
  `[number, "unit"]` for quantities (unit as HealthKit prints it: `m`, `kcal`, `degC`, `%`, `count`...). At most 20 keys.
  Never GPS, never names or notes.

Stored as three nullable columns of the activity row (`tipo_origen` int, `pausas` JSON, `extras` JSON). Nothing of this
reaches `data.json` yet.

## Why extras stop at metadata

Checked 2026-12-23: calories of the workout, cadence, power and steps need new health permissions on both platforms
(iOS: activeEnergyBurned, stepCount, runningPower; Android: one permission per record type). A new permission always
needs a store release and both stores ask to justify every health type requested, so asking for them "just in case" is
not an option. Elevation gain and indoor/outdoor come inside the iOS workout itself (metadata), no permission.

## Phases (one local commit each)

1. Server: `web/sources/config.py`, `fuentes` in both answers, validation + storage of the three fields (migration 0078), tests.
2. Android: config store + clamps, kill switch, diagnostic on demand, `tipo_origen`, `pausas` list. Tests first.
3. iOS: the same plus `extras` from metadata. Tests first, twins of the Android tests (tests/test_ios_paridad.py).
4. Docs: `docs/CONTRATO_APP.md`.

## Per-account orders (2026-12-24)

Ask ONE account's app to re-read N days and/or send a diagnostic, without bothering anyone else:
`gcloud run jobs execute ahi-cli --args=pedir-fuentes,<email|name|username>,--releer,--dias,7,--diagnostico[,--si]` (without `--si` it only prints).
Three columns on `usuarios` (`fuentes_releer_n`, `fuentes_dias`, `fuentes_diag_n`, migration 0082); counter 0 = the global id exactly as before.
With a counter > 0 the account's id is `global_id * 100_000 + counter` (a later global raise still reaches it); `dias` is clamped to 1..`max_dias_releer`.
Used by every upload answer (activities, sleep). `GET /api/app/version` is anonymous and cached, so it stays global. No app update needed.
