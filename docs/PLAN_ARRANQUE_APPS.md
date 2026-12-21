# PLAN_ARRANQUE_APPS: first start of the apps and a Health connection tied to the account

Agreed with Pedro on 2026-12-21. Android and iPhone must behave the same.

## What Pedro saw (Pixel 9, after clearing the app's data)

- Tapping «Permitir» on the alerts screen: the Android permission dialog does not show right away. Cause: `MainActivity`
  sets `avisoNotif = false` and launches the permission, and the same state change runs `ofrecerReloj()`, which opens
  `ConnectActivity` on top; the system dialog shows only after coming back.
- After connecting Health Connect the screen shows the status and nothing says what comes next.
- Someone without a smartwatch has no clear way out.
- Worry: after a logout or a change of account, Health data must never reach another account.

## What exists

- Both apps disconnect Health on a web logout (`cerrarSesionLocal` → `Sources.disconnect`; iOS `AppModel.signOut`).
- `POST /api/app/actividades` (web/sources/routes.py) stores into the session's account; without a valid session → 401.
- Gap: the app uploads with whatever session it has; a connection made by person A keeps uploading if B logs in without a
  web logout in between (session expired, deleted, app path that skips `sesionCerrada`).

## Design

### First start (both apps, right after login, before the web)
1. Alerts screen. «Permitir» → the system dialog shows at once; nothing else opens until it is answered.
2. «¿Tienes un reloj inteligente?» — «Sí, conectarlo» / «No tengo». «No tengo» → the app (web home), offer marked done.
3. «Sí» → the existing connect step (Health Connect / Apple Health permission). Cancelled → back to step 2.
4. Connected → «¡Listo! Tu reloj está conectado» + big «Seguir» → the app.
5. Later, Entreno › ☰ › Conectar reloj opens the status screen as today (last sync, disconnect).
6. Shown once per install and account (after a logout the next account gets it again).

### Connection key (server-enforced)
- `POST /api/app/conexion` (app session, CSRF rules of the app API): creates a random key for the session's account; the
  server stores only its hash (new table, migration; included in account download/delete). Returns the key once.
- Every `POST /api/app/actividades` sends it (header `X-Ahi-Conexion`). Server: key of the same account → stores; key of
  another account or unknown/revoked → 409 `{"error": "otra_cuenta"}` and stores nothing; no session → 401 as today.
  Uploads without the header keep working during the transition (old app versions), flagged in the log.
- App: connect = get the key, then read Health. Upload OK → advance the read anchor; 409 → disconnect locally and offer
  connecting to the current account; 401 → stop syncing, back to login; nothing is marked uploaded unless accepted.
- Logout keeps disconnecting as today; the server key is revoked on logout when possible.

## Phases (one commit each; tests first for every behavior)
- A1 · Server: table + migration, `POST /api/app/conexion`, check in `/api/app/actividades`, revoke, account download/delete, tests (`web_ctx`).
- A2 · Android (done): first-start flow (alerts fix, question, «Seguir»), key on connect and on every upload, 409/401 handling, unit tests.
- A3 · iPhone (done): the same in SwiftUI + AhiCore, tests.
- A4 · Builds: APK 0.6.0; iOS build for App Store review; docs/CONTRATO_APP.md updated.
