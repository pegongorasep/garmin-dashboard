# Plan: mapa vivo (piloto: Yucatán) — 2026-12-21

**2026-12-22: explorer and zoom discarded by Pedro after trying them; the map stays as before, with tap reactions (phases P1–P4).**

P2 (data, done): `viaje/<pais>.yaml` has `reacciones` (places that react; the balloon keeps the wardrobe fact, the start city brings its
own) and `vida` (extras, priority order, no levels). `dashboard/viaje.py` `life_on_map` picks per route and direction what each map shows
(`vista.vida`, and `vista.vida_cerca` zoomed) using `DRAWING_BOXES`; the drawing of each `dibujo` in P3 must fit its box.
The sections about levels and zoom below are superseded.

Pedido de Pedro: que el mapa de Tu viaje sea más grande, explorable y divertido, «que esté vivo»; que se pueda acercar y
alejar; que haya cosas que se mueven (flamenco, lancha, jaguar) y que al tocarlas salga un dato curioso; algún easter
egg; y arreglar de una vez que el zoom «a veces es de una manera y a veces de otra». Sin volverlo complicado.

Piloto: **Yucatán**. Según cómo quede se decide Holanda y el Camino. Cada fase = un commit; Sonnet ejecuta, Opus revisa
y publica.

## Decisiones de Pedro (2026-12-21)

1. En la página el mapa es una **foto fija**; se explora en **pantalla completa**.
2. En pantalla completa: un dedo arrastra, dos dedos acercan y alejan.
3. Cosas puestas a mano en el mapa, con movimiento, y con dato curioso al tocarlas (todas las puestas a mano llevan dato).
4. Easter eggs: sí.
5. Empezar por Yucatán.

## Qué hay hoy (por qué se siente distinto cada vez)

`site/viaje_mapa.js` + `site/viaje.js` pintan tres mapas distintos según la ruta:

- **todo** (`mira.todo`): todas las rutas del país, fijo. Botón «Ver todo / Ver ruta / Ver zona».
- **una ruta entera**: fijo (rutas cortas).
- **de cerca** (`v.cerca`, `dashboard/viaje.abre_cerca`): solo rutas con ≥ 9 lugares y ≥ 130 km (el Camino, la vuelta de
  Holanda). Se arrastra; con `eje: x` solo de lado, con `xy` libre y **atrapa el scroll de la página**
  (`touch-action: none`). Segundo botón «Ver todo / Acercar» (`mira.lejos`).

No hay pellizco. El lienzo es fijo (400×390). Cada país tiene 2 adornos de tierra y 2 de mar (`deco`, `mar` del YAML)
puestos al azar con semilla; ninguno está en su lugar real ni se puede tocar.

## Cómo queda

### 1. La foto (en la página)

- Siempre **la ruta entera** que se está mirando, encuadrada igual para todas las rutas y países. Nunca se arrastra:
  el scroll de la página nunca se atora.
- Los nombres a la vista los sigue decidiendo Python (`nombres_visibles`); los demás lugares van con punto y dibujo.
  En rutas con muchos pueblos (Camino) el dibujo de los lugares sin nombre se achica para que no se encimen: la
  regla la decide Python (`vista.chicos`: índices de lugares que van chicos), no el JS.
- Se quitan: `cerca`, `eje`, `lejos`, `todo`, `franja`, los botones «Ver todo/Ver ruta/Ver zona» y «Acercar», y
  `arrastre` sobre la foto. `abre_cerca` y sus constantes se borran de Python y de la API.
- Un solo botón nuevo, siempre en el mismo lugar (abajo a la derecha, 44 px): **«Explorar»**. Tocar el mapa donde no
  hay nada también abre el explorador. Tocar una ciudad (globito), tu monito (menú) y ↻ siguen igual.
- Las cosas vivas de nivel 1 que caen en el encuadre también salen en la foto y se mueven.
- Altura fija: la foto conserva `aspect-ratio: 400 / 390`.

### 2. El explorador (pantalla completa)

- `<dialog>` a pantalla completa (mismo patrón que `escenas.js`). El SVG llena la pantalla.
- Se ve **todo el país**: la ruta que se mira resaltada con lo recorrido, las demás punteadas (lo que hoy es «Ver zona»).
- Abre siempre igual: centrado en tu monito (o en el inicio si no hay ruta), a ~100 km de ancho.
- Gestos: un dedo arrastra; dos dedos acercan/alejan sobre el punto entre los dedos; doble toque acerca; rueda del
  ratón en la compu. Botones de 44 px: `+`, `−`, «centrar en mí» y `✕`. Teclado: flechas, `+`, `−`, Esc.
- Límites: de lejos, el país entero cabe en la pantalla; de cerca, ~15 km de ancho. No se puede salir del país.
- Lo dibujado a mano (ciudades, monitos, cosas, nombres) mide **lo mismo en pantalla** a cualquier zoom: va en un grupo
  con `transform: scale(var(--map-k))`, y el explorador solo cambia `viewBox` y esa variable. Nada se repinta al mover.
- Detalle por nivel: cada cosa y cada adorno de relleno tiene `nivel` 1–3. El SVG lleva `data-nivel` (1 lejos, 2 medio,
  3 cerca) y el CSS muestra lo que toca. De lejos se ve limpio; al acercar aparecen cosas.
- Tocar una ciudad: el mismo globito de hoy. Tocar una cosa: globito con su nombre y su dato.
- Los monitos del grupo salen como en el mapa de hoy. La carrera animada y el ↻ se quedan en la foto (no en el explorador).

### 3. Vida: cosas puestas a mano (Yucatán)

En `viaje/yucatan.yaml`, clave nueva `vida` (opcional; un país sin ella funciona igual que hoy):

```yaml
vida:
  # [id, dibujo, longitud, latitud, tierra|mar, nivel, nombre, nombre_en, dato, dato_en]
```

Python (`viaje/__init__.py`) la lee y la valida; `web/viaje._mapa` la manda ya en el idioma de la persona como
`mapa.vida: [{dibujo, lon, lat, nivel, nombre, dato}]` (sin `id`: no se guarda nada de esto en la base). El JS solo pinta.

Lista del piloto (el ejecutor verifica cada dato en una fuente pública antes de escribirlo; si uno no se puede
confirmar, se cambia por otro, no se inventa):

| Cosa | Dónde | Se mueve | Dato |
|---|---|---|---|
| Flamencos | Celestún | se balancean, uno baja la cabeza | Son rosas por lo que comen: camarones y algas diminutas. |
| Flamencos (2) | Río Lagartos | igual | Nacen grises; el rosa les llega con los años. |
| Lancha de pescadores | frente a Progreso | se mece y avanza un poco | Aquí se pesca el pulpo maya, que solo vive en estas aguas. |
| Asteroide / cráter | mar frente a Chicxulub | destello lento | Aquí cayó hace 66 millones de años el asteroide que acabó con los dinosaurios. |
| Cenote | cerca de Valladolid | ondas; alguien se echa un clavado | En Yucatán casi no hay ríos a la vista: el agua corre bajo tierra. |
| Jaguar | selva del sur (Calakmul) | camina un tramo y regresa, mueve la cola | Es el felino más grande de América, y le gusta nadar. |
| Mono araña | Punta Laguna | se columpia | Usa la cola como si fuera una quinta mano. |
| Tucán | selva del centro | mueve la cabeza | Su pico es enorme pero muy ligero. |
| Iguana | junto a Uxmal | sube y baja la cabeza | Toma el sol en las ruinas para calentarse. |
| Abeja melipona | oriente (Valladolid–Tizimín) | vuela en ochos | No tiene aguijón; los mayas la crían desde hace siglos. |
| Carrito de marquesitas | Mérida | humito | La marquesita nació en Mérida: crujiente y con queso de bola. |
| Barco pirata | mar frente a Campeche | se mece | Campeche levantó su muralla para defenderse de los piratas. |
| Tortuga marina | frente a Akumal | nada en círculo | Akumal significa «lugar de tortugas» en maya. |
| Tiburón ballena | norte de Holbox | pasa despacio | Es el pez más grande del mundo y solo come plancton. |
| Manatí | bahía de Chetumal | sale a respirar | A esta bahía le dicen el santuario del manatí. |
| Pelícanos | costa norte | cruzan volando | Se clavan en picada desde lo alto para pescar. |

Nivel 1 (se ven siempre, también en la foto): flamencos de Celestún, lancha, jaguar, tiburón ballena, barco pirata.
Los demás, nivel 2 o 3.

El relleno al azar (ceiba, agave, olas) se queda, con nivel: más denso al acercar. El flamenco y la lancha dejan de
salir al azar (`mar` de Yucatán pasa a olas y gaviotas).

Movimiento: solo CSS (`transform`/`opacity`), dentro de `@media (prefers-reduced-motion: no-preference)`. Con
movimiento reducido las cosas están quietas y se pueden tocar igual. Colores solo con variables `--viaje-*`
(`diseno/tokens.json` si hace falta alguno nuevo; nunca a mano en `tokens.css`).

### 4. Easter eggs (Yucatán)

- **El alux**: un duende maya escondido en la selva; solo se ve con el zoom al máximo y cada día está en uno de 3
  escondites (Python elige con la fecha: `mapa.vida` trae un solo alux). Al tocarlo: «¡Encontraste al alux! Dicen que
  cuida la milpa… y que esconde las cosas.»
- **El asteroide**: al tocar el cráter de Chicxulub, además del dato, cruza una estrella fugaz y un dinosaurio chiquito
  se asoma un momento.

No se guarda nada en la base ni se cuentan «descubiertos» (eso sería otro plan).

## Fases

**M0. Muestra** — `docs/muestras/mapa_vivo.html`: una sola página suelta con Yucatán, la foto, el explorador con
pellizco y 5 cosas moviéndose (flamenco, lancha, jaguar, tortuga, cenote) con su globito. Sirve para que Pedro apruebe
cómo se ve y cómo se siente antes de tocar el sitio. **Pedro la revisa en su teléfono antes de M1.**

**M1. Cámara y mapa legible** (no cambia nada a la vista) — archivo nuevo `site/mapa_camara.js` (`MAPA_CAMARA`, puro, en
inglés): estado `{cx, cy, zoom}`, `fit(box, padding)`, `panBy`, `zoomAt(point, factor)`, `clamp(limits)`, `viewBox()`.
Pruebas en node. `viaje_mapa.js` se reescribe legible (nombres descriptivos, renglones ≤ 140, un paso por renglón; ver
`docs/PLAN_JS_LEGIBLE.md`) y usa la cámara para lo que hoy hace `zoomDe`/`ponerVB`. Las 58 pruebas de
`tests/test_sitio_viaje.py` y `tests/test_viaje_cerca.py` pasan **sin tocarlas**.

**M2. Explorador** (se suma; lo viejo sigue) — `site/mapa_explorar.js` (`MAPA_EXPLORAR.open({d, ruta, km, corredores})`):
diálogo, gestos, botones, niveles de detalle, tamaño constante en pantalla, globito de ciudad. Botón «Explorar» en la
foto. Pruebas en node de los gestos (pan, pellizco, límites, centrar) y en `tests/test_pantallas_node.py`. Probar el
pellizco en el emulador (`emulator-5554`): la página no debe hacer zoom, solo el mapa.

**M3. Foto fija, una sola regla** — se borran `cerca`/`eje`/`lejos`/`todo`/`franja`/`arrastre` y sus botones en el JS,
`abre_cerca` y `CERCA_*` en `dashboard/viaje.py`, la clave `cerca` de la API; entra `vista.chicos`. Se actualizan las
pruebas de esos modos (se borran las de `test_viaje_cerca.py` que ya no aplican; se agregan: ninguna ruta de ningún
país deja lugares encimados en la foto). Revisar las tres zonas, en especial el Camino completo y la vuelta de Holanda.
**Se publica M1–M3 juntos.**

**M4. `vida` en Python** — YAML de Yucatán, lector y validación (`viaje/__init__.py`), `mapa.vida` en `web/viaje._mapa`
y en el viaje de grupo, alux del día. Pruebas: cada cosa `tierra` cae dentro de la costa y cada `mar` fuera; ninguna a
menos de N km de un lugar de ruta; es/en completos; un país sin `vida` sale igual que antes; nada de ids en la salida.

**M5. Dibujos y movimiento** — `site/mapa_vida.js` (`MAPA_VIDA`: un dibujo por id, sus animaciones, `draw(thing)`),
pintado en la foto (nivel 1) y en el explorador (todos), globito al tocar (cada cosa es un botón con `aria-label` =
nombre). Prueba que compara los `dibujo` del YAML con el catálogo del JS (como `test_vestuario_sitio.py`). Entrada en
`/diseno` (`catalogo.html`) con todas las cosas.

**M6. Easter eggs y pulido** — alux, asteroide; modo oscuro; movimiento reducido; que con 16 cosas animadas el
explorador se mueva fluido en un teléfono lento (pausar animaciones fuera de la vista si hace falta); docs
(`MAPA_MODULOS.md`, `DETALLE_MODULOS.md`). **Se publica M4–M6 juntos.**

Después: Pedro decide si se hace la `vida` de Holanda y del Camino (solo YAML + dibujos: M4 y M5 ya sirven para todos).

## Reglas que aplican (AGENTS.md)

- Código, identificadores y comentarios nuevos en inglés. Sin librerías de JS.
- Archivo nuevo de `site/`: `ESTATICOS_SITE`, `index.html`, `VERSION` de `sw.js` y sus aserciones.
- Python decide (qué cosas, dónde, qué dicen, cuál alux hoy, qué lugares van chicos); el JS solo pinta.
- Altura fija: nada de la página cambia de alto al abrir o cerrar el explorador.
- Las apps nativas ven el mapa dentro de la web: no hay nada que cambiar en `apps/`, solo probar el pellizco.
