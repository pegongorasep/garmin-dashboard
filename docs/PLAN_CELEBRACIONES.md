# Plan: celebraciones de logros (2026-11-28)

**Estado: C1 a C6 construidas (commits locales, 2026-11-28); pendiente de publicar C3 a C6 (Opus revisa, publica y mueve `stable` solo si cambia un archivo suyo).**

Requisitos: `REQUISITOS_CELEBRACIONES.md` (manda en el qué; lo [S] se da por bueno al aprobar este plan).
Referencia visual: `docs/prototipos/celebraciones.html` (dibujos, tiempos y curvas; los colores y textos, de los tokens y de i18n).

## Decisiones que cierra este plan

1. Todo lo [S] de los requisitos queda como está escrito, con los detalles de abajo.
2. **Carrera agregada sin distancia:** cuenta la corrida más larga de ese día.
3. **Dos corridas el día de la carrera:** cuenta una, la más cercana a la distancia (dentro de ±10 %). Lo que Garmin marca como carrera
   cuenta siempre, además.
4. **Récord que se celebra:** solo mejor tiempo por distancia, y solo si ya había un tiempo anterior. La «corrida más larga» no: con
   un plan que sube saldría casi cada semana.
5. **Plan terminado:** al completar todas las sesiones de la última semana o cuando esa semana acaba, con 2/3 del plan o más.
6. **Semana sin sesiones** (pausa) no cuenta como completa. Semana repetida que se completa cuenta como otra semana.
7. Los puntos de «carrera» que ya se veían por el nombre de la corrida dejan de salir (se pueden marcar a mano con ⋯).

## Cómo funciona

- **Python decide** (`dashboard/celebraciones.py`, puro): clave nueva `celebraciones` de `data.json` = `{"hoy": [...], "cuerpo": {...} | null}`.
  Va en `CLAVES` (no obligatoria) de `dashboard/validar.py`. Se calcula **sin** saber qué vio cada teléfono.
- `hoy`: lista ya en orden (plan > carrera > semana > récord > sesión), solo lo que está en su ventana. Cada una:
  `{id, tipo, fecha, ...datos}`. `id` estable y sin nada de Garmin:
  - `sesion:<fecha>:<k>` (k-ésima sesión hecha de ese día; así no se re-celebra si la asignación se mueve). Datos: nombre, minutos.
  - `semana:<lunes>`; datos: sesiones, minutos, `pasada` true/false.
  - `record:<metros>:<fecha>`; datos: antes_s, ahora_s. `carrera:<fecha>:<k>`; datos: km, tiempo_s. `plan:<inicio>`; datos: semanas, hechas, total.
- `cuerpo`: la última medición contra la anterior: `{id: "inbody:<fecha>", fecha, tipo: grasa|musculo|ambas|prime|null, superado, datos}`. Va aunque
  `tipo` sea null: el teléfono necesita la fecha para saber hasta dónde vio.
- **El teléfono compara** (`localStorage` `celebrado-<llave>`, llave = `ui.primer_inicio.barras.llave`): ids vistos de Hoy (se podan a los
  21 días) y la fecha más nueva de InBody vista. Sin registro = primera vez: anota todo y no celebra. Medición más vieja que la vista: nada.
  Sin `llave` (coach, build local) o sin almacenamiento: nada.
- **La tarjeta** es un nodo que vive en memoria: repintar la vista o cambiar de pestaña la vuelve a poner sin animar. Se anota como vista
  al terminar la animación o con ✕. Espera ~1 s con su vista visible, se abre (única vez que cambia la altura) y corre.
  Con la tarjeta abierta y algo nuevo tras sincronizar, se cambia el contenido y se anima.
- Una tarjeta por pantalla; los demás logros nuevos son líneas. Varias sesiones sin otra cosa: «¡2 sesiones cumplidas!» con lista.

## Reglas para todas las fases

- Sin librerías, sin scripts en el HTML, colores solo de `tokens.css` (si faltan oro, plata o listón: `diseno/tokens.json` y `scripts/tokens.py`).
- El confeti y las alturas caben en la caja fija del dibujo. Con «reducir movimiento», cuadro final y sin ↻.
- Textos en `es.yaml` y `en.yaml` + build. Subir `VERSION` de `sw.js` y su aserción en cada fase que toque el sitio.
- Configs, datos y `data.json` viejos siguen funcionando. Ninguna fase toca los archivos de `stable`
  (`paquete.py`, `subir.py`, `garmin_connect.py`, `motor.yml`).
- No integrar el cambio suelto de `.claude/worktrees/animaciones`.
- Un agente Sonnet nuevo por fase, un commit `Celebraciones C<n>: …`, `pytest -q -n auto` y `ruff check .` en verde, sin navegador (Pedro
  revisa en su celular). Opus revisa el diff y publica por fase. Reporte de 15 líneas o menos.

## Fases

**C1. Dibujos y catálogo** (nada cambia en la app)
- `site/celebraciones.js` (objeto `CELEBRA`): `CELEBRA.escena(tipo, datos)` → `{svg, dura, pinta(ms)}` (las nueve, portadas del prototipo con
  funciones compartidas) y `CELEBRA.tarjeta({titulo, lineas, escena, onCerrar, onFin})` con ↻ y ✕ (etiquetas accesibles). CSS en `componentes.css`.
- Alta en `ESTATICOS_SITE`, `sw.js`, `index.html`, `catalogo.html`. Catálogo: grupo «Celebraciones», las nueve con la misma función y datos de ejemplo.
- Pruebas (node, estilo `test_sitio_arte.py`): cada escena pinta inicio y fin sin error y sin NaN; reducir movimiento; ✕ y fin avisan una vez.

**C2. Sesión y semana en Hoy**
- `dashboard/celebraciones.py` con sesión (hecha, hoy o ayer) y semana (la actual y la anterior), clave en `build.py` y `validar.py`.
- `site/celebra_hoy.js`: memoria del teléfono, qué es nuevo, título y líneas, espera y tarjeta arriba de Hoy. Se llama al pintar Hoy.
- Se quita lo anterior: `sesionCumplida`, `semanaVista` y demás de `app.js`, `DS.animar.logro` y su CSS y ejemplo, `test_sitio_sesion_cumplida.py`
  (sus casos que valgan pasan a la prueba nueva). `DS.animar.unaVez` y el resto se quedan. Se borra del teléfono `semana-vista-*`.
- `calculo._huella_codigo` incluye las subcarpetas (`metricas/`, `construir/`): hoy un deploy puede dejar `data.json` viejo en caché.
- Cuentas de prueba: botón «Completa la semana» y «Completa la semana pasada» (junto a «Llega una corrida»).
- Pruebas: ventana (hoy, ayer, antier), cruce de domingo a lunes, pausa, repetida, semana pasada + sesión nueva, primera vez no celebra,
  salir antes de terminar vuelve a salir, repintar no re-anima, dos sesiones.

**C3. Carreras: reconocerlas bien**
- `metricas/carreras.marcar(actividades, historial, config)`: una sola pasada al inicio del build que decide `es_carrera` de cada corrida e
  **ignora** la bandera que subió el tubo (trae la detección por nombre): evento de Garmin, meta o `corrida.carreras` de ese día, o marca a mano.
  Los que hoy llaman `es_carrera` en `construir/` y `run_rows` leen lo ya decidido. La `es_carrera` por nombre queda solo para el tubo (decide qué
  detalle baja); así no se mueve `stable`. Si una carrera no trae `ritmos_km`, se sacan de `serie`.
- `ajustes.py`: `corrida.carreras` acepta fecha suelta (como hoy: cualquier corrida del día, la más larga) o `{fecha, distancia_km}`; las metas
  conservan su distancia; nueva `corrida.marcas_carrera: {"<inicio AAAA-MM-DDTHH:MM>": true|false}` (lo manual gana). Todo con valor por defecto.
- Al crear un plan nuevo (`crudo_nuevo` tira las metas `en_plan`) o borrar una meta ya pasada, esta se guarda como `{fecha, distancia_km}` en
  `corrida.carreras`: la carrera no se pierde.
- Menú ⋯ en el detalle de la actividad (solo corridas): «Marcar como carrera» / «Quitar como carrera». Python manda `ref` (hash corto del inicio) solo si
  puede editar; `POST /actividad/carrera` (y bajo `/a/<id>`) con CSRF, `puede_editar` y `aplicar_cambio` (sale en el historial y se deshace).
  Vale para corridas de Garmin, encadenadas (la primera pieza) y a mano.
- Pruebas: ±10 % en el borde, dos corridas, sin distancia, nombre no cuenta, bandera vieja del tubo ignorada, marca y quita, plan nuevo, permisos.

**C4. Logros y contadores**
- Migración `0024`: tabla `logros` (usuario, tipo `semana`|`plan`, clave, fecha, detalle JSON; única por usuario+tipo+clave). Las carreras se
  cuentan en vivo de `carreras` (los datos de Garmin nunca se borran).
- `web/logros.py`: al calcular `data.json` fuera de caché, agrega semanas completas y plan terminado que falten (recupera las del plan actual).
  Una semana ya terminada no se borra nunca; la semana en curso se quita si deja de estar completa. No escribe si quien pide es el coach o el grupo.
- `cuenta.py` (descargar y borrar) y `datos_prueba.reiniciar`.
- `ui.logros` (fuera de la caché) → tarjeta «Tus logros» en Progreso, solo lo que sea ≥ 1. Grupo: en el perfil de `persona.py`, semanas y planes con
  `compartir_plan`, carreras con `compartir_actividades`, nada si está pausado.
- Pruebas: cambiar de plan no pierde la cuenta, idempotente, permisos del grupo, descarga, borrado, migración de ida y vuelta.

**C5. InBody en Cuerpo**
- `celebraciones.cuerpo`: última contra la anterior (grasa ≥ 0.5 puntos menos, músculo ≥ 0.3 kg más) y prime contra el prime anterior a ella (las dos
  cosas). `superado` si mejora alguna; igual en ambas = alcanzado. Sin anterior, nada.
- La tarjeta sale arriba de Progreso › Cuerpo en la primera visita; reusa la memoria y la tarjeta de C2 (incluye el modo «solo cuerpo»).
- Cuentas de prueba: «Nuevo InBody» con grasa / músculo / ambas / prime / sin mejora.
- Pruebas: umbrales en el borde, prime marcado y sin marca, menos grasa con menos músculo no es prime, varias de golpe, medición vieja, datos incompletos.

**C6. Récord, carrera y plan terminado**
- Récord: mejor marca con y sin las corridas de hoy y ayer. Varias distancias: la más larga anima, las otras son líneas.
- Carrera: de `carreras` (C3). Plan: `plan_terminado` con 2/3 (la tarjeta actual de «plan terminado» de Hoy no cambia de regla; solo la celebración).
- Cuentas de prueba: «Récord», «Carrera» y «Termina el plan».
- Pruebas: orden de prioridad con todo junto, primer tiempo de una distancia no celebra, ventana, plan con menos de 2/3, sin plan.
- Cierre: `AGENTS.md` (mapa, migración, `VERSION`), `docs/README.md`, estado de este plan.

## Riesgos

- **C3** cambia qué sale como carrera para todos: las reconocidas solo por nombre desaparecen. Antes de publicar, contar en `./run_web.sh`
  (solo mirar) cuántas pierde la cuenta de Pedro y decírselo.
- **C4** es la única con migración (tabla nueva; no toca las existentes).
- El teléfono que no guarda nada (modo privado) no celebra.

Tamaño: C1 mediana, C2 mediana, C3 grande, C4 mediana, C5 chica, C6 mediana.
