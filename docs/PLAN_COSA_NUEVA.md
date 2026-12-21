# PLAN_COSA_NUEVA: the «you won a thing» moment in Viajes

Agreed with Pedro on 2026-12-21.

## What Pedro sees today (the problem)

- Personal trip card in Viajes › Mi viaje: after the monito runs, the new thing falls on it (`sePone`) and a small globito says
  «¡Nuevo: <cosa>!». Easy to miss: only once per phone, only if the card was fully on screen while it ran.
- Group trip card in Viajes (`sencilloTarjetaGrupo` → `tarjetaCamino({... monitos: false})`): the mini map grows, the monitos run
  and it collapses (`carreraMonitos` in `site/viaje_hoy.js`), but **nothing falls and no globito ever shows**, because
  `hayPaso` requires `v.monitos !== false`. Python already sends `paso` in `ui.viajes_grupo` (only the viewer's).

## What we build

1. **Same moment, inside the mini-map animation** (group cards): grow → run → if the place that gives your thing was crossed
   in this run, it falls on **your** monito (`sePone`, only yours; the others run without it) → the globito shows next to
   your monito → the map **stays expanded until the person closes the globito** (tap on it, outside or Escape) → collapses.
   No timer.
2. **Globito text** (personal and group, same look): «¡Ganaste: <cosa>!» / «En <lugar>» / the thing's `dato` /
   «Verla en grande ›». Prizes from dances (`paso.titulo`) keep their own title and have no place line.
3. **Replay**: the ↻ button replays everything: run, the thing falls, globito (even if already seen), only when the place
   is inside the replayed range (`v.km_antes` < place km ≤ `v.km`). Prizes without a place: replay shows them too.
   Tapping your monito (personal card) still reopens the globito.
4. First time on its own: once per phone and thing (same `viaje-cosa-<cuenta>-<cosa>` key as today).
5. Only in Viajes. Nothing in Entreno.

## Phases (one commit each)

### F1 · Python: `paso.lugar`
- `dashboard/vestuario.paso` adds `lugar` = the place's name as shown on the map (same name as in `lugares[].nombre`
  of that card, already in the request language). Never the place id.
- `dashboard/validar._paso_vale`: keys `{cosa, nombre, dato}` plus optional `lugar` (str). Premio stays as is.
- Tests: `tests/test_vestuario.py` (lugar present, matches a `lugares[].nombre` of `ui.viaje`), validar accepts/rejects.

### F2 · Site: group cards and the new globito
- `site/viaje_hoy.js`:
  - `hayPaso` no longer depends on `monitos`; in group cards the falling thing and the globito live in the expanded
    drawing (`con` / `dc`), on the viewer's monito.
  - `carreraMonitos`: after the run, if the thing applies (first time: `nueva()`; replay: place crossed in range), stay
    expanded, `sePone` on the viewer's monito in `dc`, then the globito; collapse when the globito closes.
  - Personal `reinicia` (↻): after the run, the thing falls and the globito shows again when the place is in range.
  - Globito: «¡Ganaste: {nombre}!», then «En {lugar}» line when `paso.lugar`, then `dato`, then «Verla en grande ›».
- `site/componentes.js`: `DS.globoUno(g, alCerrar?)`: optional callback when it closes (used to collapse).
- i18n `sitio.viaje.cosa_ganaste` («¡Ganaste: {nombre}!» / «You won: {nombre}!») and `sitio.viaje.cosa_en`
  («En {lugar}» / «In {lugar}»); regenerate `site/i18n/*.json`. Old `sitio.viaje.cosa_nueva` removed if unused.
- Fixed height: the grown map height stays the same while the globito is open (globito sits over the drawing).
- «Reducir movimiento»: no run, no fall; the globito still shows once (personal already behaves like this).
- Bump `VERSION` in `site/sw.js` and its assertions. `/diseno` sample of the globito with the new text.
- Tests: a node test for the group card (paso + km_antes before the place: after the run there is a `.vr-globo` with
  «¡Ganaste», the card is still grown; closing it collapses; ↻ shows it again).

## Second round (2026-12-21, after Pedro tried it)

The fall on the mini map works but «se ve muy poco». What must show is the big celebration card, like the InBody record one
(`CELEBRA.tarjeta` + `CELEBRA_HOY`), at the top of the Viajes screen (above the group / trip card).

### F3 · Python: `paso.nuevo`
- `paso` (personal `ui.viaje` and the viewer's in each `ui.viajes_grupo`) gets `nuevo: true` when the viewer crossed that
  place (table `pasos_lugar`, this zone, any route/origin) within the last 7 days (`hora` «hoy»). Absent otherwise.
  Only the viewer's own data; still no dates nor place ids leave. `validar._paso_vale` accepts optional `nuevo` (bool).
- One query per request for all cards (no query per group).

### F4 · Site: the celebration card in Viajes
- `CELEBRA_HOY`: a third place `viajes` (`#vista-viaje`), painted from `renderSencillo` (site/vista_viajes.js).
  Collect the `paso` with `nuevo` from `ui.viaje` and `ui.viajes_grupo` (dedupe by `cosa`), keep the ones not yet seen on
  this phone (same `celebrado-<llave>` record, new section `viajes: {cosa: 1}`; pruning keeps it small), one card for all.
- Content: title «¡Ganaste: {nombre}!» (one) or «¡Ganaste {n} cosas!» (several); lines «En {lugar} · {grupo}» (or just
  «En {lugar}» for the personal trip) and the `dato` of the first; a «Ver mi monito ›» link (`#monito/<zona>`).
- New escena `cosa` in `CELEBRA` (site/celebraciones.js): the big monito (`CORREDOR.figura`) wearing what it has, the new
  thing(s) fall on it and settle, sparkle and confetti; same contract `{svg, dura, cruzo, pinta(ms), grande}`. Needs
  corredor.js + vestuario.js (already loaded in Viajes: `cargarViajeHoy`); wait for them before showing.
- `CELEBRA.tarjeta` gets an optional `liga: {texto, href}` under the lines.
- The globito and the mini-map fall stay as they are; the card does not replace them.
- Tests (failing first where it's a behavior): pure content function (one / several / group name / seen filtered out),
  the card shows in Viajes once per phone and thing (DOM harness), escena `cosa` paints at 0, mid and end without errors.

## Third round (2026-12-21): show what you won

Pedro saw the card: good size, but it doesn't show the things, and the figure is the generic celebration one (no photo, no
clothes), not his monito. Agreed design:
1. The things appear alone and big at the center, one after another (several side by side), with a gold glow behind and a
   small hop, their name under each.
2. Then they fly to the real monito (`CORREDOR.figura`: photo, clothes, watch) standing at one side, cheering, and settle
   with the spark: it wears them.
3. Under the scene, one row per thing: small drawing + name + «Pola de Allande · The run club».
4. The `dato` only with one thing. Title: one → «¡Ganaste: {nombre}!»; several → «¡Ganaste {n} cosas!».
5. Loose drawings come from `vestuario.js` (`COSAS`, `CAJAS`), the same Mi monito uses; nothing new to draw.

## Fourth round (2026-12-21): Pedro saw it in /diseno

Likes it, but: names overlap (side by side), too fast, it freezes at the end, and it should not be seen only once.
1. Shown every time Viajes opens until the person taps ✕ (only ✕ marks it seen; finishing the animation does not). Python's
   7-day `nuevo` window ends it otherwise.
2. The full animation plays the first time each day (phone's local date); later that day the card appears already at its
   final frame, with ↻.
3. One thing at a time at the center (never side by side): appears with glow (~0.5 s), holds (~1.5 s), flies to the monito
   (~1 s), then the next. Long names wrap to two lines inside the scene width.
4. After the last thing, the monito celebrates 3 times (hop + arms; a small gold glint on the new thing) and then stays
   still; ↻ replays everything. No infinite loop. Reduced motion: final frame.

Status F6 (done): scene `cosa` is one thing at a time (0.5 s appear + 1.5 s hold + 1 s fly = 3 s each, names wrap to 2 lines),
then 3 cheers (700 ms each, gold glints) and a still final frame (`pinta` clamps at `dura`; dura = 5.9 s for 1 thing, 8.9 s for 2).
Viajes: only ✕ marks seen (`onFin` does not); `viajes_dia` in `celebrado-<llave>` = local day it last played; same day → card at final frame.

## Fifth round (2026-12-21): F7
- Rows (one per thing) and the `dato` line appear as each thing lands on the monito (`escena.llega: [ms...]`; the tarjeta reveals by `ms` only, space reserved with opacity 0). Final frame / reduced motion: all visible.
- «Ver mi monito ›» now sits outside the hidden reveal and ↻ is never hidden: both always visible.
- Three clear cheers of 1100 ms (crouch, jump 26 units with arms up, land, pause), each with its own confetti burst and gold glint; then still. `dura` = 7300 ms with 1 thing, 10300 ms with 2.

## Sixth round (2026-12-21): F8
- Rows and the `dato` appear when each thing appears at the center (`escena.sale`), not when it lands (`llega` stays for the landing spark). Normal speed: 350 ms appear + 900 ms hold + 650 ms fly per thing (1.9 s), three 750 ms cheers; `dura` = 4700 ms with 1 thing, 6600 ms with 2.
