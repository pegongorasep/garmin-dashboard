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
