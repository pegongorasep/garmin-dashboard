# Dudas y hallazgos

## 1.2 RPE en el detalle de actividad (2026-10-24)

- Se pidió el detalle de **una** actividad: una corrida (2026-10-21) con `GET /activity-service/activity/{id}`. Guardado en `data/sample_activity_detail.json`.
- Claves de primer nivel: `activityId, activityUUID, activityName, userProfileId, isMultiSportParent, activityTypeDTO, eventTypeDTO, accessControlRuleDTO, timeZoneUnitDTO, metadataDTO, summaryDTO, locationName, splitSummaries`.
- Claves de `summaryDTO`: aerobicTrainingEffectMessage, anaerobicTrainingEffect, anaerobicTrainingEffectMessage, averageHR, averageMovingSpeed, averagePower, averageRunCadence, averageSpeed, averageTemperature, avgElevation, avgGradeAdjustedSpeed, bmrCalories, calories, differenceBodyBattery, **directWorkoutFeel**, **directWorkoutRpe**, distance, duration, elapsedDuration, elevationGain, elevationLoss, endLatitude, endLongitude, groundContactTime, maxElevation, maxHR, maxPower, maxRunCadence, maxSpeed, maxTemperature, maxVerticalSpeed, minActivityLapDuration, minElevation, minHR, minPower, minTemperature, moderateIntensityMinutes, movingDuration, normalizedPower, startLatitude, startLongitude, startTimeGMT, startTimeLocal, steps, strideLength, totalWork, trainingEffect, trainingEffectLabel, verticalOscillation, verticalRatio, vigorousIntensityMinutes, waterEstimated.
- **El RPE sí existe**: `summaryDTO.directWorkoutRpe = 50` y `summaryDTO.directWorkoutFeel = 50` en esta corrida.
- **Escala**: RPE guardado ×10 (50 = RPE 5). El script divide entre 10. `feel` también viene en pasos de 25 (0, 25, 50, 75, 100); se guarda tal cual, sin interpretar.
- Pendiente de confirmar con más datos: si las actividades antiguas (sin autoevaluación) traen la clave en `null` o ausente. El código guarda `null` en ambos casos.
- Nota de privacidad: el detalle trae coordenadas y `locationName`; por eso `activity_details.json` guarda solo `rpe` y `feel`.

## 1.3 Resultado real del pull (2026-10-24)

- 16 actividades de corrida/CrossFit en la ventana de 120 días; 8 con RPE, 8 sin RPE (`null`): los 2 HIIT más recientes (22 y 23 oct), el HIIT del 5 oct y 5 actividades más antiguas. Confirma que la autoevaluación estaba apagada en HIIT/fuerza; las corridas recientes sí traen RPE (4–5).
- Las 5 corridas recientes con RPE traen `feel` = 50; las antiguas, 75 o 100.
- Ojo: el caché solo salta las actividades que ya tienen RPE, así que las que están en `null` se vuelven a pedir en cada corrida (8 peticiones extra, ~9 s totales). Es intencional: Pedro puede poner el RPE después en Garmin Connect.
- `strength_training` no aparece en la ventana; el CrossFit actual se registra solo como `hiit`.

## F2 Supuestos de `dashboard/metrics.py` (2026-10-24)

- `day`, `week_start` son `date`; el semáforo se devuelve como texto: `verde` / `amarillo` / `rojo`. `traffic_light` devuelve un dict `{color, fuera, repetir_semana}`; `prev_light` es el color de ayer (o `None`).
- Las señales se devuelven en un dict con claves `hrv`, `rhr`, `sueno`, `rpe`. La de HRV lleva además `hrv_baja`.
- Zonas: el techo de cada zona es el piso de la siguiente (Z5 llega a la FC máx), así Z2 = 138–151 con 190/60. Los pisos y techos comparten el límite (p. ej. 151 es techo de Z2 y piso de Z3).
- RPE de ayer: si ayer hubo CrossFit pero ninguna sesión tiene RPE, la señal es `sin_dato` (no `ok`). Con CrossFit de varias sesiones se toma el máximo de las que sí tienen RPE.
- `plan_status` recibe las corridas hechas como `[{"fecha", "luz"}]` en orden. Devuelve `estado` = `hecha` | `pendiente` y `ajustada` como booleano aparte (en vez de un tercer estado).
- `today_card`: si hoy es lun/mar/jue, ya hay una corrida registrada hoy y quedan sesiones pendientes, muestra la siguiente sesión. Las ramas de CrossFit tienen prioridad sobre el semáforo; en CrossFit solo se agrega el aviso de "repetir semana".
- `week_load` cuenta en `sin_rpe` las actividades de corrida/CrossFit de la semana sin RPE. Firma: `week_load(activities, details, week_start, config)`.
- `max_hr_progress`: "semanas medidas" = semanas lun–dom distintas con al menos una sesión de CrossFit con `maxHR` desde `strap_in_crossfit_since`. No distingue si esa sesión se grabó con correa.
- `watch_zone_mismatch` acepta la lista de `hr_zones.json` y usa el perfil `DEFAULT` (o el primero). **Hallazgo real**: el reloj usa FC máx **203** y reposo 64 (Z1 desde 134); el dashboard usa 190. Hay que cambiar el reloj a 190, como pide REQUISITOS §3.1, o las barras de zonas por actividad no son comparables con las del plan.
- Eficiencia = velocidad (m/min) ÷ FC prom, solo para `running`; en caminadora es `None`.
- `rhr_7d` considera la ventana [day−7, day−1].

## Correcciones tras R2 (2026-10-24)

- `today_card` ahora devuelve `tipo = "hecha_hoy"` si ya hay corrida hoy (y no es día de CrossFit por actividad registrada). Orden: CrossFit → hecha_hoy → completa → sesion.
- Texto del sueño en h:mm ("Sueño 6 h 29 min, mínimo 6 h 30 min"); `valor` sigue en horas decimales.
- **Repetir semana**: `dashboard/config.json` tiene `"semanas_repetidas": []` (números de semana del plan que se repitieron; una semana puede aparecer más de una vez). `week_index(day, plan_start, repetidas)` empuja el resto del plan una semana por cada repetición. **La revisión semanal (Claude) es quien edita esta lista** cuando el aviso "repetir la semana" se confirma; el dashboard solo avisa, no la modifica.

## F3 Supuestos de `dashboard/build.py` (2026-10-24)

- `semana.dias[].tipo`: días pasados = `crossfit` / `corrida` / `descanso` según lo que se registró (si hay ambos, `crossfit`); hoy = lo registrado o `hoy`; días futuros = `futuro`. No se usa "pendiente" por día; las corridas pendientes salen de `plan.estado_sesiones`.
- Antes del inicio del plan (`semana_actual` = null) la tarjeta de hoy es `sin_plan` ("Hoy no hay semana de plan activa"); lo agregué a `today_card` porque sin sesiones devolvía "Semana completa", que era engañoso.
- Las zonas del plan en lpm usan `max_hr` del config y el reposo promedio de 7 días de hoy (60 si no hay dato). Un paso "Z1-Z2" va del piso de Z1 al techo de Z2.
- Se agregó `datos_al` (hora local de la última descarga, de `pulled_at_utc`), `rhr_promedio_7d` y `umbrales` al JSON; no estaban en la forma del plan pero el frontend los necesita.
- `plan/plan.json` (de Opus) ya existía y se usa; `plan.example.json` solo es el respaldo.
- La prueba de privacidad con datos reales compara contra los `activityName` y los datos del perfil de `data/` (se salta si no hay `data/`).

## F5 (5.1–5.4) Frontend (2026-10-24)

- Colores de zona (orden bajo -> alto, azul · verde · violeta · naranja · ciruela), distintos de los de estado. Claro: `#2a78d6 #1baf7a #6250d6 #eb6834 #a8326e`; oscuro: `#3987e5 #199e70 #9085e9 #e5632f #c0417f`. Ambos pasan `validate_palette.js` (adyacentes). Se descartó azul-verde-amarillo-naranja-rojo porque amarillo/naranja/rojo no se separan (ΔE normal 7–12 < 15). Z3 es violeta ("en medio" entre frío y cálido).
- Avisos del validador: en claro, el verde Z2 queda en 2.74:1 contra la superficie (WARN de contraste): se compensa con leyenda con etiquetas, tooltip y vista de tabla. En oscuro la separación tritan Z4/Z5 es 4.0 (el validador pasa por el ΔE de visión normal 16 y deutan 15.7).
- El sitio está en español, sin librerías ni CDN. Se probó con Chrome headless (400 px dentro de un iframe y 1280 px, claro y oscuro).
- Las pestañas Plan, Tendencias y Más son marcadores de posición hasta 5.5–5.7.

## F5 (5.5–5.8) (2026-10-24)

- Las gráficas son SVG a mano (`site/charts.js`); las vistas Plan, Tendencias y Más están en `site/vistas.js`.
- Las series de las gráficas usan dos colores categóricos (azul = CrossFit y todas las líneas, naranja = corrida), distintos del orden de zonas pero con los mismos tonos que Z1 y Z4. Se distinguen por leyenda y tooltip; no se validaron como pareja aparte.
- Los links a docs apuntan a `https://github.com/pegongorasep/garmin-dashboard/blob/main/docs/` (repo previsto en F6); no resuelven hasta publicar.
- Estados vacíos probados con un `data.json` recortado en una carpeta temporal (arreglos vacíos y nulos): ninguna vista lanza error ni muestra el mensaje de fallo. Cada vista además está envuelta en try/catch y muestra "No se pudo mostrar esta sección" si faltaran claves.
- Se probó con un script en Chrome headless: la cruz y el tooltip de línea, el tooltip por barra, el selector de 4 semanas y el cambio de semana del plan funcionan.
- **F5 colores**: la caminata usa un gris neutro (`--walk` `#8f8d86` claro / `#8a8882` oscuro) frente al azul del trote (`--s1`). `validate_palette.js` pasa separación (ΔE normal 18.5 / 17.0), CVD y contraste ≥ 3:1 en claro y oscuro, pero marca "chroma floor" (lee gris) a propósito: la caminata es lo "no trote" y siempre va con etiqueta directa y leyenda.
- **F5 capturas**: Chrome headless sigue el modo del sistema, así que claro/oscuro se forzaron con `--blink-settings=preferredColorScheme=1/0`.
- **F2/F3**: `run_check` recibe un tercer argumento opcional `config` para leer `ceiling_tolerance_min` (la firma del plan era `(activity, session)`; sin config usa 2).
- **F4**: `ultima_corrida.sesion` y `progreso.corridas[].sesion` emparejan corrida y sesión por `(fecha, minutos)` de la asignación de su semana.

## v3.1

- `proxima_id` en `today_card` solo se llena en `crossfit` y `hecha_hoy`; si no hay `status` (sin plan activo) queda `None`.
- `estado_sesiones[].corrida` va en plano (sin objeto `trote` anidado); si Garmin no dio tramos, los campos de trote/caminata son `null` y la vista dice que no hubo tramos.
- "Última corrida: …" en la tarjeta Esta semana solo sale si además no hay minutos de corrida esta semana (si no, repetía lo que ya muestra la tarjeta, p. ej. antes del plan).
- La tarjeta de "HOY" se resalta con fondo de página y borde azul de acento (no amarillo) para no confundirla con una alerta.
- La barra de progreso es un solo color de acento (`--s1`) sobre la rejilla; el valor siempre va en texto ("38 / 80 min · 48 %") y con `role="progressbar"`.
- La función de `app.js` se llama `tarjetaTusCorridas` porque `vistas.js` ya tenía `tarjetaCorridas` (tabla de Progreso).
- La fecha de la fila hecha usa `fechaCorta` existente ("jueves 12 nov"), no la abreviada del esquema.

## v3.2 (2026-11-14)

Decisiones que se apartan del plan o que el plan dejaba abiertas:

- **Parámetro de captura.** `#hoy?sem=+1` / `#hoy?sem=-2` es un desplazamiento **relativo** a la semana de hoy (`semana_hoy_idx`); solo se lee al arrancar (`leerSemanaInicial`). `mostrarVista` ignora lo que va después de `?`.
- **Captura 3.** Con `--day 2026-11-24` la semana de hoy es la 3, así que la semana 1 se ve con `sem=-2` (no `-1`).
- **Captura 5.** Con `--day 2026-11-04` la semana 2–8 nov no tiene corridas hasta hoy (las de Garmin en caché son del 5 nov en adelante), así que no sale ningún "Extra". Se agregó `esc5b` con `--day 2026-11-08` (corrida del jue 5 nov sin sesión = Extra, y CrossFit con TE). Las dos quedan en las capturas.
- **Claves v3.1.** `semana` y `plan.estado_sesiones` se dejaron en `data.json` (el plan permitía borrarlas, pero los tests de v3.1 las usan y cuestan pocos KB); el JS ya no lee `semana`.
- **`corrida_de_sesion`** ahora devuelve `None` cuando `e["fecha"]` es `None` (pendiente o no hecha) y la lógica común de la corrida quedó en `corrida_plana`, usada también por los extras.
- **`mejora`.** El % trote promedio de la frase y la gráfica incluyen corridas en caminadora (el trote/caminata viene de los tramos de Garmin y no depende del lugar); Progreso sigue excluyéndolas del % trote. La frase cuenta corridas por semana = corridas ÷ 4, y omite "(antes …)" si las 4 semanas anteriores no tienen corridas. Si solo las anteriores tienen: "Últimas 4 semanas: sin corridas (antes … por semana)."
- **`composicion`** se carga desde `plan/inbody.json` vía `load_data()` (clave `inbody` en `data`), para que `build()` siga con la misma firma. `puntuacion` y `grasa_visceral` solo salen si existen.
- **Calendario.** Día con corrida y CrossFit a la vez muestra ambos (círculo + "CF" abajo). Estados del círculo: hecha = acento, incompleta = advertencia, Extra = neutro con borde. El TE se muestra siempre con 1 decimal.
- **Línea InBody** se parte en dos líneas a 400 px: fecha · grasa · músculo, y debajo la visceral con su badge ("por encima" si > 9); así no desborda ni deja separadores colgando. Color bueno = `--bien-ink` (verde de texto, más oscuro que `--ok` para contraste).
- **`lineChart`/`barChart` extendidos** sin romper usos previos: `clase`, `nombre`, `extra` (más series, mismo eje), `verticales`, `fmtX`, `etiquetaFinal` (la etiqueta va abajo del punto si la serie venía bajando). Paleta s1/s2 validada con `validate_palette.js`: claro `#2a78d6,#eb6834` sobre `#fcfcfb` y oscuro `#3987e5,#d95926` sobre `#1a1a19`, todo PASS (CVD ΔE ≥ 24.7). Masa grasa = s2 (naranja), músculo = s1 (azul), en las dos gráficas de composición.
- **Capturas.** Claro/oscuro con `--blink-settings=preferredColorScheme=1|0` (el sistema está en oscuro y `--force-dark-mode` no basta). Un iframe de 5000 px sale en blanco; Progreso se captura a 4300 px. Con `--day` pasados, `progreso` usa también actividades posteriores del caché (solo afecta pruebas visuales).
- **Semanas futuras** muestran "Plan: 3 sesiones · 85 min" (sin barra) en vez de "0 de 3".

## v4

- **Regla de oro / referencia.** `site/data.json` de v3.2 guardada en el scratchpad (`data_ref_v32.json`); se compara con un script que imprime claves nuevas (+), quitadas (−) y valores distintos (~). `generado` cambia con el reloj y se ignora. `build.py` no tiene reloj fijo; la comparación es inmediata (mismo día) y `datos_al` no cambia.
- **F0.** `config.yaml` se parsea con fechas YAML (`2026-11-09` llega como `date`); `cargar_config` las normaliza a texto ISO. `plan_start` debe ser lunes (error claro si no). `fc_max_piso` por defecto = `fc_max`. `dashboard/config.json` borrado. Dependencia: `pyyaml>=6.0` (las demás tampoco están fijas exactas, se mantuvo el estilo `>=`).
- **F0.** `garmin_connect.py` pide detalles (RPE) de corridas + todos los tipos de las categorías (`tipos_con_detalle`), no solo los de CrossFit.
- **F1 diferencias permitidas en `data.json` (Pedro).** `semanas_hoy[].dias[].crossfit` -> `otras` (lista `[{cat, te, rpe, minutos}]`); `planeado: "cf"` -> `"crossfit"` (id de la categoría); `detalles.carga_semanas[].carga_crossfit` -> `cargas: {crossfit: …}`; `hoy.tarjeta.tipo "crossfit"` -> `"otra"` + `categoria`; claves nuevas `ui`, `detalles.fc_max.configurada`, `detalles.umbrales.max_hr_review_above`. Verificado con un normalizador de la referencia: el resto es idéntico.
- **F1 capturas de Pedro.** Pixel-idénticas a las de v3.2 en Hoy, Progreso y Detalles (400 y 1100 px, claro/oscuro), salvo que en una captura la barra inferior fija no salió (glitch de captura). Chrome headless no baja de ~500 px de ancho: a 400 px se usa un iframe y se recorta con `sips`.
- **F1 colores de categoría.** `clase` = nombre de color (`azul`, `aqua`, `violeta`, `amarillo`) y depende de cuántas categorías hay (1: azul; 2: azul/aqua; 3: azul/aqua/violeta; 4: azul/amarillo/violeta/aqua). La corrida siempre es naranja y va al final de la pila; se eligieron esas órdenes para que el validador de `dataviz` pase (CVD y visión normal, adyacentes, claro y oscuro). Amarillo/aqua en claro quedan <3:1 de contraste: se cumple con leyenda visible, tooltip y tabla de datos; las letras del calendario van en tinta, el color es solo una raya.
- **F1 `today_card`.** Una actividad hecha hoy ocupa el día solo si su categoría es `intensa` (como antes con CrossFit); las no intensas solo cuentan si es el día típico y no hubo corrida. Aviso de pierna solo cuando lo sugerido es Larga o calidad; no cambia la sesión sugerida.
- **F1 `acciones_url`** sale de `GITHUB_REPOSITORY`; en local queda `null` y el enlace se oculta (en capturas de Pedro se fijó la variable). El test de privacidad permite esa única URL.
- **F1** `document.title` = `Garmin · {titulo}` (antes "base aeróbica" en minúscula).
- **F2 escalado de la progresión.** Los incrementos de la tabla de Pedro se guardan como deltas sobre base 20'/40' (tres bloques × [carga1, carga2, carga3, descarga]) y se escalan con `base × (1 + delta/ref)`, redondeo a 5' (mitades hacia arriba, mínimo 10'). Con la base de Pedro reproduce `plan/plan.json` exacto (test).
- **F2 versión suave.** Minutos conocidos usan la tabla de v3.2; los demás ~72 % redondeado a 5' (mín. 10'). 45' -> 30' de la tabla de Pedro es irregular y por eso se conserva como tabla.
- **F2 `semanas` != 12.** Se recorta el patrón (p. ej. 8 = dos bloques); más de 12 repite el bloque 3 sin subir más. `week_index` recibe `total` (`plan_semanas`) en lugar del 12 fijo.
- **F2 calidad.** Sesiones de carga: `z2a`, `calidad` (tipo `calidad`, `calidad_tipo`, `objetivo`), `larga`; en descarga: `z2a`, `z2b`, `larga` (la calidad se vuelve Z2). Cada repetición lleva su recuperación (la última se junta con el enfriamiento de 5'); la recuperación es `run` Z1-Z2 con nota "suave". `minutes` de la sesión = suma real (p. ej. tempo 2x10' = 41').
- **F2 caminatas.** Los pasos son `repeat` de [trote t', caminata 1'] con t = 3/5/8 por bloque; el resto se cubre con una repetición final ajustada. La nota "si una semana te sientes bien…" va en `nota` de la sesión (sin picos de Z3 cuando hay caminatas). `convert_session` ahora pasa `nota`, `objetivo` y `calidad_tipo`.
- **F2 `run_check` de calidad.** Agrega `calidad: {zona, min_zona, objetivo_min, ok, min_arriba, mucho_arriba}`; `ok` = min_zona >= done_ratio × objetivo; `mucho_arriba` = minutos sobre la zona > max(2', 25 % del objetivo). Solo aparece en sesiones de calidad (Pedro: sin cambios en `data.json`). Asignación: `week_runs` agrega `zonas` por corrida; la calidad es la primera corrida no-Larga con >= 50 % del objetivo en Z3+.
- **F3 capturas.** Tres escenarios, cada vista a 400 y 1100 px en claro y oscuro, en `scratchpad/v4/`: `pedro_*` (idéntico a v3.2: se comparó byte a byte contra `pedro_old_*`; en 400 px algunas difieren solo en la barra inferior fija, que a veces no sale en la captura), `esc2_*` (corredor con calidad, 3 categorías, día de pierna, sin InBody, sin caminatas -> modo ritmo; datos de Pedro con otra config, más dos Z2 y una calidad sintéticas) y `esc3_*` (usuario nuevo sin datos, plan que empieza el 7 dic). No hay errores de consola en ninguna (se verificó que no aparece "No se pudo mostrar esta sección").
- **F3 "Cómo vas mejorando".** Modo `ritmo` si hay corridas en las últimas 4 semanas calendario y ninguna tuvo caminatas; si no hay corridas recientes se queda en `trote`. Ritmo en Z2 = `ritmo_trote_s` (la fuente de la gráfica de Progreso) o, si Garmin no dio tramos, minutos/km de la corrida; solo aire libre y FC promedio dentro de Z2. La tarjeta de Progreso ("% del tiempo trotando", "Ritmo trotando") no cambia: sin caminatas queda vacía o con el ritmo total.
- **F3 primer día / plan futuro.** `hoy.tarjeta.tipo = "primera_sync"` cuando no hay actividades ni días de salud; con plan futuro agrega ". Tu plan empieza el lun 7 dic". `semana_hoy_idx` apunta a la semana 1 mientras hoy < inicio del plan (vista previa); las semanas pasadas siguen accesibles con ‹. Con datos pero plan futuro, un día típico de actividad sigue diciendo "Hoy es {categoría}".
- **F3 calidad.** La sesión en `plan.semanas[].sessions[]` trae `estructura` ("10' Z2 · 4×5' threshold (2' suave) · 5' suave") y `objetivo.lpm`. Al hacerla, "Minutos en Z4: 17 de 20 ✓" reemplaza la línea de techo de Z2.
- **F3** `build.py --out` nuevo (ruta de salida), usado para construir los escenarios sin tocar `site/data.json`.
- **F4 sin `actionlint`.** No está instalado: los cinco YAML se parsearon con PyYAML (estructura de jobs correcta) y se revisaron a mano. Nada de esto se probó en GitHub real: `uses: ./.github/workflows/motor.yml` con `motor_ref: ${{ github.sha }}`, el `checkout` del motor en `motor/`, `secrets` explícitos, el push de "instrucciones al día" y el reparto de permisos entre `build` (contents/pages/id-token) y `deploy` (pages/id-token) quedan para el primer run real (F6).
- **F4 concurrencia.** El grupo `pages` está solo en el `deploy.yml` de quien llama, no en `motor.yml`: el mismo grupo en el llamador y en el llamado se bloquea a sí mismo.
- **F4 pytest de Pedro.** Es un job `pruebas` antes de `publicar` (`needs`), no un paso dentro de `motor.yml`; si falla, no se publica.
- **F4 sincronización de instrucciones.** Copia `template/CLAUDE.md` y reemplaza `.claude/skills/` completa (para que desaparezcan skills quitadas); no toca el resto de `.claude/` (p. ej. `settings.local.json`) ni `.github/workflows/`. Los cron del template están en UTC (los de Pedro, para Mérida); `/setup` debería ajustarlos a la zona del usuario si importa.
- **F4 prueba local.** "Repo de amigo" en `scratchpad/amigo/` (config de corredor con calidad, `gen_plan.py`, `data/` de Pedro): `GARMIN_USER_DIR=… build.py --out …` y `validar.py` OK. `validar.py` no corre en el job de Pedro más allá del paso común de `motor.yml`.
- **F5 simulación sin GitHub.** En `scratchpad/sim/repo/` se copió `template/`, se hizo `config.yaml` de corredor con calidad (2 tipos), se puso el motor en `.motor/` (copia local en lugar de `git clone`), y `gen_plan.py`, `build.py` y `validar.py` terminaron bien. La sincronización de instrucciones del workflow se probó en un repo git local con remoto bare (copia, commit, push, segundo run sin cambios y sin tocar `.claude/settings.local.json`).
- **F5 no probable sin GitHub real:** `gh auth status` / `gh repo view`, `gh secret set PERSONAL_API_KEY` (la key la teclea la persona), `gh api … /pages` (POST y, si ya existe, PUT), `gh workflow run`, `gh run watch`, "Use this template", y que `uses: …/motor.yml@stable` funcione entre dueños distintos (requiere que `stable` exista y el repo del motor sea público).
- **F5 `/ajustar` con plan ya empezado.** Como `gen_plan.py` siempre genera desde la semana 1, la skill genera el plan nuevo a un temporal y mezcla: semanas `n < k` del viejo y `n >= k` del nuevo (k = semana actual), con advertencia de que los minutos pueden saltar. No se probó con un caso real.
- **F5 memoria de Pedro.** La nota `project_dashboard_live.md` (fuera del repo) aún dice que la revisión semanal edita `dashboard/config.json`; ahora es `config.yaml` (sección `corrida.semanas_repetidas`, `perfil.fc_max`).

## v4.1

- **F1 tema.** El script de `<head>` pone `data-theme` (guardado o `dark`) antes de pintar; sin JS queda el CSS por sistema. Para capturas se agregó `?tema=claro|oscuro` (solo lee y no guarda; va antes del `#`, p. ej. `index.html?tema=claro#hoy`). El botón muestra ☀ en oscuro (pasa a claro) y ☾ en claro. `localStorage` clave `tema`.
- **F1 `perfil.titulo`.** El default del código ahora es "Mi entreno"; `corrida.carreras` se valida (fechas AAAA-MM-DD), se deduplica y ordena.
- **F2 Personal API sin récords.** Se probaron `/personalrecord-service/personalrecord/prs/me`, `/prs`, `/personalrecord`, `/prs/me/all`, `/userstats-service/personalrecord(s)` y `/personalrecord-service/personalrecords`: todos 404. Las mejores marcas se calculan del historial (`fastestSplit_<m>`), que sí trae la lista de actividades. Tampoco existen `/splits`, `/typedsplits`, `/split_summaries`, `/laps` (404).
- **F2 ritmo por km.** `/activity-service/activity/{id}/details` (200) trae la serie `sumDistance`/`sumDuration`; `garmin_connect.py` la reduce a segundos por km completo (`ritmos_km`, solo para carreras, sin GPS) y la guarda en `activity_details.json`. El resto de la serie se descarta. Km parcial final (p. ej. los últimos 50 m) no se muestra.
- **F2 `historial_corridas.json`.** Solo corridas (`run_types`), con los campos del plan. Sin él (amigos antes de su primer pull largo) `build.py` usa las actividades ya bajadas. Las carreras viejas del historial (sin nombre) se detectan por `eventType` o por fecha en la config, y salen con distancia, tiempo y ritmo (sin FC ni zonas).
- **F2 `es_carrera`.** Solo corridas (`run_types`). Nombre: `carrera`, `race` (inicio de palabra), `5k/10k/21k/42k` (no `15k`), `maraton`, `marathon`, tras quitar acentos y mayúsculas. "Medio maratón" ya queda cubierto por `maraton`.
- **F2 `mejores_marcas`.** Incluye `nuevo` (récord de los últimos 30 días). Corridas en caminadora cuentan (Garmin también las usa). La milla usa su propio `fastestSplit_1609` y el ritmo se da por km. 10K, medio y maratón solo salen si existe su `fastestSplit` (Pedro aún no ha corrido 10 km).
- **F2 carreras.** Claves extra `hace_dias` y `reciente` (≤ 7 días) para que la vista Hoy no calcule nada; `comparacion` = diferencias esta − anterior (negativo = más rápido).
- **F2 `carrera: true/false`** también en `ultima_corrida`, `estado_sesiones[].corrida`, `semanas_hoy[].sesiones[].corrida`, `extras`, `dias[].corrida` y `progreso.corridas[]`.
- **F3 forma del resultado.** Lo nuevo de `composicion`: `historial`, `puntuacion`, `visceral` y `hoja` (barras ya con `pos`, `normal_pos`, `zona`; más `control_peso`, `investigacion`, `composicion_corporal` y `segmental_*` tal cual). `hoja` sale de la última medición que traiga `musculo_grasa`. Se agregó `composicion_corporal` (agua, proteínas, minerales con su rango) porque F5 lo pide en "Ver hoja completa". No se publican altura ni edad de la hoja.
- **F3 `pos` y zona.** Se calcula sobre el % de la hoja (peso, MME, grasa) con la escala por tramos; IMC y PGC sobre su valor. `zona` compara contra el rango normal de la hoja (MME 117 % con normal 90–110 sale "alto"; su % es estimado).
- **F4 frase de periodo.** La frase `progreso.resumen[periodo]` ("Trotas 98 % del tiempo…") ya no se pinta: el plan lista Progreso sin ella y la fila de números (`progreso.numeros`, calculada en Python con cambio contra el periodo anterior) la sustituye. El dato sigue en `data.json`.
- **F4 números.** Ritmo en Z2 si no hubo caminatas en las últimas 4 semanas (mismo `modo` de "Cómo vas mejorando"); si no, % trote. `progreso.numeros.caminatas[periodo]` decide si aparece la vista "% trote" de Corridas.
- **F4 Recuperación en Cuerpo** usa siempre las últimas 12 semanas (84 días); ya no depende del toggle de periodo, que es de Progreso.
- **F4 Detalles** ya no trae "FC máxima y zonas" (se movió a Cuerpo) y solo se llega por el enlace al final de Progreso y Cuerpo.
- **F4 tarjeta de carrera en Hoy** va después de "Tus corridas" (orden del plan); si existe, "Tus corridas" y ella se reparten las 2 columnas en ≥ 900 px. El enlace abre y lleva a la carrera más nueva en Progreso.
- **F4 "Ver como tabla".** Corridas tiene la tabla de todas las corridas debajo y, solo en Volumen, otra "Ver semanas como tabla" (el volumen es por semana y no sale de la tabla de corridas).
- **F4 grilla.** Con `grid-auto-flow: row dense` en ≥ 900 px el orden visual puede diferir un poco del del DOM para rellenar huecos.
- **F5 `hoja.rangos`.** Para "Ver hoja completa" Python entrega los parámetros de investigación y la composición (agua, proteínas, minerales, masa grasa, peso) ya con `min`, `max` y `zona`, para que el JS no compare rangos.
- **F5 barras.** Franja Bajo·Normal·Alto y zona Normal sombreada con la misma geometría que la barra (`normal_pos`); los números de la escala van en su posición real (ticks igual de separados). Valor al final de la barra; si `pos` > 0.8 va dentro de la barra en tinta de página. La zona sale también como texto con ícono (▼ ✓ ▲) y en el `aria-label`.
- **F5 historial.** Puntos igual de separados (como la hoja) en 3 mini gráficas alineadas; Peso en gris neutro, MME en azul (`--s1`) y PGC en naranja (`--s2`), los mismos colores de las gráficas anteriores. Fechas solo bajo la última. La "puntuación" con un solo punto muestra el punto y la nota.
- **F5 tablas alternativas** dentro de "Ver hoja completa": barras (valor, % estándar, normal, zona), control de peso, rangos, segmental y mediciones.
- **F6 capturas.** En `scratchpad/v41/`: Pedro (hoy, progreso, cuerpo, detalles) a 400 y 1100 px, oscuro y claro; además `hoy` con `?sem=-1`, `progreso` con la carrera abierta, `cuerpo` con "Ver hoja completa" abierta, y `esc3_*` (usuario nuevo sin datos) en Hoy, Progreso y Cuerpo (400 y 1100, oscuro). Para abrir esos estados sin clics se agregaron `#progreso?carrera` y `#cuerpo?hoja` (solo se leen al cargar; son para capturas). Sin errores de consola en Pedro ni en esc3.
- **F6 correcciones tras revisar.** La etiqueta "prime" chocaba con las fechas del eje en la mini gráfica de PGC (más espacio inferior); la zona Normal sombreada era casi invisible en oscuro (ahora 13 % de la tinta); las tablas de "Ver hoja completa" se cortaban a 400 px (texto más chico y con salto de línea).
- **F6 no verificado.** Contraste medido a ojo (no se corrió `validate_palette.js` de nuevo: no hay colores nuevos de serie; Peso usa `--ink-2`). Cuerpo en 1100 px con `grid-auto-flow: dense` coloca FC y zonas junto a Recuperación.


## v4.2

- **F1 banner.** Sin actividad intensa hoy, el banner dice "Próxima corrida: <sesión>" (antes no decía nada con la sesión de hoy). Con una actividad intensa registrada: "Hoy: CrossFit ✓ · próxima corrida: …". `today_card.categoria` y `tipo: "otra"` se conservan; ya no hay `semana_tipica` en la config plana.
- **F1 `actividades.semana`.** Ya no se valida (ni siquiera una categoría inexistente truena); se ignora. El fixture de pruebas la conserva a propósito para vigilar la tolerancia.
- **F2 id y tipo de la variada.** La sesión variada conserva `id: "z2b"` (así lo asignan las corridas y `proxima_id`) pero con `tipo: "variada"` y `variada_tipo: "<id del catálogo>"` (solo en planes con `variada: true`, así el plan de Pedro sigue byte a byte).
- **F2 sesiones muy cortas.** Calentar/enfriar son 5' con sesión ≥ 20'; con 14–19' son 3' y con menos, 2' (si no, el cuerpo quedaba vacío con bases chicas de novato). La pirámide pide ≥ 13' de cuerpo (4 pausas + 1-2-3-2-1); si toca y no cabe, se usa el siguiente tipo de la rotación que no repita al de la semana vecina (ocurre con z2b ≤ 25').
- **F2 forma de cada tipo en la sesión.** Con solo Z1/Z2 la "escalera" solo tiene dos escalones (Z1 → Z2); con z2_poca_z3 son tres (Z1 → Z2 → Z3 corto). La densidad usa picos de 1' (Z3) con descansos de 1', 1', 2', 2' en Z1 (con solo Z2: picos de Z2) y el sobrante de minutos va al inicio.
- **F2 Z3 de la variada.** `tope = min(6', 20 % de la sesión)`; sale de la fórmula `int(min * 0.2)`. Z4/Z5 nunca. La tolerancia de "minutos sobre el techo" de esa corrida sube lo que el plan pide en Z3 (`run_check`).
- **F2 calidad.** `progresivo` = 10' Z2 · 6' Z2 · (8/10/12)' Z3 · 5' suave; `fartlek` = 5 o 6 tramos Z3 irregulares con pausas de 2' (objetivo = minutos en Z3). Con `variada: true` y calidad sin `calidad_tipos`, rotan los 5 (se llena en `ajustes.cargar_config`).
- **F2 `tipos` en data.json.** `{catalogo, grupos, en_plan}`; `en_plan` sale de las formas derivadas de todas las sesiones del plan (también las de semanas pasadas).
- **F3 "Intensidad de la semana" (barra 80/20 completa de Detalles).** Quedó en Plan, debajo de las reglas (es la regla 80/20 con la semana actual); en Progreso › Corridas irá la gráfica por semana (F6) y en Hoy la barra compacta.
- **F3 Carga semanal** pasó a Progreso › Corridas (al final) y "FC máxima y zonas" a Plan. Alias vivos: `#cuerpo`, `#detalles`, `#cuerpo?hoja`, `#progreso?carrera`.
- **F4 colores de la silueta (`--g1..--g5`).** Claro: `#7d7b75 #2a78d6 #139c82 #d9780f #c42f34`. Oscuro: `#96948e #4590e8 #2bb89b #ee9a2c #ee5a54`. Validador (`validate_palette.js`, pares adyacentes, superficies `#fcfcfb` y `#1a1a19`): claro = contraste pasa (todos ≥ 3:1), CVD pasa (peor par verde↔naranja ΔE 11.3 protan), piso de visión normal pasa (peor rojo↔naranja 16.3); oscuro = contraste pasa, CVD pasa (peor rojo↔naranja ΔE 10.5), piso normal pasa (15.5). Marcas que el validador señala y se aceptaron: (1) "chroma floor" del gris Z1 (es gris por diseño de Garmin; se distingue por su altura y la leyenda con texto); (2) en oscuro la banda de luminosidad (verde L 0.70 y naranja L 0.75, banda 0.48–0.67): subirlos fue necesario para separar naranja de rojo ≥ 15. Un verde "puro" quedaba a ΔE 4 del naranja con protanopía, por eso el verde es azulado (teal).
- **F4 chips de zona vs silueta.** Dentro de una sesión la silueta usa los colores Garmin (Z1 gris, Z2 azul…) y la lista de pasos de abajo conserva los colores de zona del resto del sitio (Z1 azul, Z2 verde…). Se respetó "no cambies los colores del resto"; puede confundir al estar juntos: decisión para Opus (recolorear `pasoLi` con `--g*` es una línea de CSS/JS).
- **F4 silueta con ancho virtual.** SVG con `viewBox` 300 y `preserveAspectRatio="none"` (trazo `non-scaling-stroke`), para que funcione dentro de un `<details>` cerrado sin conocer el ancho. Un tramo de 1' en una sesión de 60' mide ~5 px a 400 px de ancho (se ve como una muesca; el tooltip lo nombra).
- **F4 captura.** `#plan?abrir` / `#hoy?abrir` despliega todas las sesiones y "Ver todos los tipos" (solo para capturas, como `?carrera`).
- **F5 íconos.** `ajustes.ICONOS` / `ICONO_TIPO` mapean cada typeKey; `ui.categorias[].icono` (config `icono:` o el del primer tipo; CrossFit de Pedro → `rayo`), `dias[].corrida.icono`, `dias[].otras[].icono`, `progreso.corridas[].icono`, `carreras[].icono` y `mejores_marcas[].icono` (medalla solo si esa marca salió de una carrera). `validar.py` revisa que todo `icono` sea uno conocido. La letra "CF" ya no sale en el calendario (el nombre va en `title`/aria); la leyenda solo explica el número del TE. Mejores marcas: la medalla aparece según `es_carrera` de la corrida del historial (si el historial no trae el nombre, no se marca).
- **F6 frase de mejora.** Las sesiones por semana se cuentan sobre las mismas ventanas de 4 semanas completas que el resto de la frase; si no hubo sesiones ni ahora ni antes, la categoría no sale; máx. 2 categorías (las de más sesiones ahora). `mejora.otras` trae las últimas 8 semanas (la actual parcial, como la gráfica de minutos).
- **F6 80/20.** `semanas_hoy[].intensidad` y `progreso.intensidad_semanas` (12 semanas) usan `week_distribution` (misma cuenta que Detalles: corridas + actividades, Z0 fuera). La gráfica "Intensidad por semana" usa los colores de zona del sitio por grupo (bajo = Z1, limbo = Z3, alto = Z4) y la meta se dibuja como raya punteada sin texto sobre las barras (la leyenda la nombra). Semanas sin minutos en zonas quedan vacías.
- **F6 bug previo.** `filaHoy` hacía `append(null)` cuando la sesión no era de calidad y pintaba el texto "null" bajo los pasos; ya se filtra.
- **F7 capturas y correcciones.** Capturas en `scratchpad/v42/` (Pedro hoy/plan/progreso/progreso-cuerpo a 400 y 1100, claro y oscuro; sesión abierta; Plan con "Ver todos los tipos"; íconos; usuarios nuevos novato/intermedio/corredor con `variada: true`, semana 2 de carga). Sin errores de consola en ninguna ruta (incluidos los alias `#cuerpo`, `#detalles`). Arreglado al revisar: "null" suelto en Hoy (`replaceChildren`/`append` con null), la tarjeta Recuperación quedaba a media pantalla en Cuerpo (1100 px; ahora ancha), la etiqueta "En tu plan" se encimaba con el nombre en tarjetas angostas, el aro de la carrera tapaba el ícono de medalla en el calendario. Para estados sin clics: `?abrir` y `?tema=claro`.
- **F7 no verificado.** No se probó en un celular real ni con lector de pantalla; el tooltip de la silueta (hover/tap) solo se revisó por código, no se pudo disparar desde Chrome headless. Los usuarios nuevos usan los `data/` de Pedro copiados (con su CrossFit), solo para ver el sitio.


## v4.3

- **F1 serie cada 5 s.** `/details` sin parámetros entrega ~250 puntos sin importar la duración (una muestra cada 10 s en 41'), así que se pide con `maxChartSize=5000` y `maxPolylineSize=0` (1 muestra por segundo, sin polilínea) y luego se muestrea cada 5 s. El mismo detalle sirve para `ritmos_km` de las carreras (ahora con la serie fina). `activity_details.json` se escribe compacto (la serie lo vuelve largo).
- **F1 pesos de `minutos_zona_serie`.** Cada muestra pesa lo que falta para la siguiente (tope 10 s, para que una pausa no cuente como esfuerzo); muestras sin FC no cuentan. Zona = la mayor cuyo piso es ≤ FC (bajo el piso de Z1, Z0; sobre el piso de Z5, Z5).
- **F1 fuente de zonas.** Las no-corridas no llevan serie (solo corridas, como pide el plan): su esfuerzo sale de `hrTimeInZone_*` del reloj, o sea con las zonas de Garmin, no con las del dashboard. Hoy coinciden porque Pedro usa Karvonen con los mismos porcentajes.
- **F1 429.** Al final de F1 Garmin respondió 429 (demasiadas peticiones) al repetir `garmin_connect.py` seguido; las series ya estaban guardadas. Los demás JSON de `data/` son de la corrida anterior del mismo día.
- **F2 `m.zonas_de(config)` y `config["zonas"]`.** Para no pasar las zonas por todas las funciones, `build.build` las deja en `config["zonas"]` (derivadas con la FC en reposo del día) y `esfuerzo_de`/`session_load`/`week_load` las leen de ahí; sin ellas (pruebas sueltas) usan Karvonen con reposo 60. No se publican (`umbrales` es lista explícita).
- **F2 "después de un día duro".** Con varias señales fuera se agrega una sola vez al final ("HRV baja · Dormiste poco después de un día duro"). Sin esfuerzo de ayer (sin zonas del reloj) no se agrega.
- **F2 `hoy.ayer` sin esfuerzo.** Si todas las actividades de ayer no traen zonas, `esfuerzo` es `null` y el sitio dice solo "Ayer: CrossFit".
- **F2 número del calendario.** Ahora es el esfuerzo (1 decimal) siempre; el RPE queda en el título/aria del día y en "Esfuerzo 8.7 · RPE 7" de las corridas hechas.
- **F2 esfuerzo vs RPE manual (datos reales de Pedro, FC máx 189, Z2 138–151).** Solo hay RPE en corridas (ninguna sesión de CrossFit lo tiene), así que no se puede contrastar el esfuerzo del CrossFit con su RPE. Corridas: fecha · min · esfuerzo · RPE
  04 ago 20' 7.1 · 4 (reloj con otra FC máx de entonces) | 05 ago 46' 4.8 · 4 | 10 ago 32' 4.3 · 2 | 01 oct 30' 4.9 · 4 | 09 oct 28' 4.1 · 5 | 14 oct 20' 2.5 · 4 | 21 oct 28' 4.9 · 5 | 27 oct 29' 4.8 · 4 | 31 oct 29' 3.9 · 3 | 01 nov 19' 2.8 · 2 | 05 nov 44' 4.5 · 3 | 12 nov 38' 3.2 · 2 | 15 nov 43' 3.9 · 2 | 20 nov 28' 3.0 · 2 | 21 nov 41' 4.1 · 4. Se mueven juntos (esfuerzo ≈ RPE + 1 a 2 en Z2); el esfuerzo de una Z2 pura es 3.0 y Pedro la califica 2–3. CrossFit de las últimas semanas: 8.0, 8.7 y 7.5 (sin RPE para compararlos).
- **F3 datos reales (FC ref 144 lpm = mitad de Z2 138–151).** Ritmo a FC ref por corrida (aire libre, sin carreras, trote en Z2): 01 oct 7:12 · 09 oct 6:54 · 21 oct 7:07 · 27 oct 7:06 · 31 oct 7:19 · 05 nov 7:44 · 12 nov 7:42 · 15 nov 7:52. Las demás no califican (FC del trote fuera de Z2, caminadora, carrera o corta). La frase de 4 semanas sale "a 144 lpm: 7:04 → 7:33 /km": el ritmo a FC ref *empeoró* ~30 s/km; coincide con el aumento del % trote (de 60 a 73 %) y con el calor, así que es una lectura real, no un error. Las de 8 y 12 semanas dicen "sin corridas en Z2 en las N semanas anteriores para comparar el ritmo" (no hubo corridas con el trote en Z2 antes de 8 semanas).
- **F3 deriva en datos reales.** De 15 corridas solo la carrera del 21 nov (41', 99 % trote, ritmo parejo) califica: deriva −5.8 % (la eficiencia *mejoró* en la 2ª mitad; se muestra con signo y ✓). Las demás son de < 40 min o con < 90 % trote.
- **F3 deriva: simplificaciones.** (1) velocidad por tramo de 5 s con la mediana de esos tramos como "ritmo mediano" para descartar caminata (< 70 %); (2) la "mitad" es la mitad del tiempo entre el minuto 10 y el final; (3) el parejo se evalúa con la mediana de los km completos de después del minuto 10 (mínimo 2 km); (4) un tramo con hueco > 15 s entre muestras se descarta como pausa.
- **F3 pct_trote en la frase del periodo.** Se promedia sobre las mismas corridas que los recuadros (todas las del periodo con tramos RWD; la caminadora casi nunca trae tramos). Antes la frase excluía la caminadora y los recuadros no.
- **F3 `progress_summary` no se pinta** (desde v4.1); se actualizó igual y sigue en `progreso.resumen`.
- **F3 promedio móvil de 4.** Se calcula en Python solo entre las corridas con ritmo a FC ref (mínimo 2 puntos) y va en `progreso.corridas[].ritmo_ref_prom_s`.
- **F4 plan vs real (datos reales de Pedro).** Z2 #1 del 12 nov: Z2 o más 21 de 20 min (107 %) ✓ · Larga del 15 nov: 31 de 40 (76 %) ✓ y 7.7' sobre el techo ⚠ · Z2 #1 del 20 nov: 13 de 20 (66 %) ⚠ (el trote corrió casi todo en Z1) · Larga (suave) del 21 nov: 35 de 30 (117 %) ✓. Pedro no tiene sesiones de Z3+ en su plan, así que todas son de una sola zona ("Z2 · 21 de 20 min ✓").
- **F4 pasos opcionales.** Los picos de Z3 opcionales no se exigen (no suman al plan); si se hacen, cuentan como lo hecho.
- **F4 versión suave.** Si el día de la corrida fue amarillo/rojo se compara contra la versión suave de la sesión (si no, una sesión de calidad suave saldría siempre ⚠).
- **F4 `calidad_check`** y la clave `calidad` de `run_check` se quitaron; la señal "mucho_arriba" (pasarse de la zona objetivo) ya no se avisa porque lo cubre la regla del techo solo en Z2. Para sesiones de calidad pasarse de la zona simplemente cuenta como cumplido.
- **F4 Z5 y "o más".** La fila de Z5 dice "Z5" a secas (no hay más arriba); las demás "Z3 o más" salvo que sea la única zona planeada ("Z2 · 19 de 20 min ✓").
- **F5 semana pasada (Pedro, hoy 24 nov → 16–22 nov).** 2 de 3 sesiones · 69 / 85 min · 3 de 7 días verdes (2 rojos, 1 sin datos) · carga 732 vs 319 (más del doble) · sugerencia "Considera repetir la semana (con /ajustar)" (por los 2 días rojos y por 2 de 3 sesiones: la regla de rojos va primero; "semana pesada" quedó en segundo lugar). La Z2 #2 no se hizo (la Larga fue la carrera del sábado).
- **F5 orden de reglas.** `repetir` se evalúa antes que `pesada` aunque ambas apliquen (como pide el plan). Sin plan esa semana no se exige el mínimo de sesiones. "2 de 3 y un día rojo" no da sugerencia.
- **F5 dónde se pinta.** Debajo del banner de Hoy y arriba del selector de semana, siempre la semana pasada real (no cambia con el selector). El 80/20 del resumen es solo texto ("bajo 55 % · limbo 16 % · alto 29 %"): la barra de Hoy no se tocó.
- **F5 ritmo a FC ref de la semana.** Promedio de `ritmo_ref_s` de las corridas de la semana; "null" si ninguna calificó (esta semana no hubo, porque su trote casi todo estuvo en Z1 o fue carrera).
- **F6 trote continuo.** Se mide el % de trote de la corrida (no "minutos de trote continuo" de §11.6): con la serie no se sabe bien cuándo caminó la persona, y Garmin ya da los tramos de trote/caminata. **Opus: confirmar con Pedro** si prefiere minutos continuos.
- **F6 elección del tipo.** `calidad` → 5k; si no, con caminatas → trote continuo; si no, fc_fija. (`solo_z2` y `z2_poca_z3` sin caminatas → fc_fija.) 5k: pasos de 35' en Z4 solo para la silueta; la sesión no exige techo ni plan vs real (pasarse de Z2 es la idea).
- **F6 silueta de la prueba.** Usa el tipo "continuo" del catálogo (título "Continuo en Z2" / "Continuo en Z4"); no se agregó un tipo nuevo al catálogo.
- **F6 `fc_fija`.** El valor es el ritmo de los primeros 30' (1800 s ÷ km), comparable con el ritmo a FC ref de las semanas 1–2 porque la prueba va a la mitad de Z2. No se verifica que la FC haya estado realmente fija.
- **F6 plan de Pedro.** `git diff plan/plan.json`: solo cambia la semana 12 (foco "Descarga · prueba" y la Larga de 45' pasa a "Prueba · 30 min a FC fija", `prueba: fc_fija`). Su plan viejo regenerado con el código anterior era idéntico al archivo, así que el resto no cambió.
- **F6 semana de la prueba.** Se busca en la última semana del plan (cuenta repetidas); la corrida elegida es la asignada a la sesión `prueba` (la más larga que cumpla ≥ 70 % de los minutos, cualquier día). Si el plan termina con una semana repetida de la 12, la prueba se busca en esa última.
- **F6 `plan_terminado`.** Aparece desde el lunes siguiente a la última semana y reemplaza la tarjeta de Hoy (la sesión pendiente ya no aplica). 5k sin serie usa el `ritmos_km` de carreras (suma de los 5 primeros).
- **F6 /ajustar.** Pide agregar el resultado a `corrida.pruebas` antes de regenerar; `config.example.yaml` documenta `pruebas` (tipo y valor).
- **F7 capturas** en `scratchpad/v43/` (Hoy y Progreso de Pedro a 420 y 1280 px, claro y oscuro; pestañas Ritmo y Deriva `tab1_*`/`tab2_*`; "Plan terminado" `site_fin_hoy_*` y `plan_terminado_con_prueba_420.png`, este último con un resultado inventado en el JSON solo para ver el diseño). Los usuarios de `scratchpad/esc42` (novato, intermedio, corredor) construyen y pasan `validar.py`; sus `data/` son copias viejas sin serie de FC (usan las zonas del reloj, sin ritmo a FC ref ni deriva).
- **F7 no convence / pendiente.** (1) Las capturas "claro" salieron oscuras: `shot.sh` fuerza el esquema por `prefers-color-scheme` y el sitio guarda su tema; no se verificó el tema claro de lo nuevo (usa los mismos tokens que el resto). (2) Un servidor `http.server` colgado de corridas anteriores devolvía 404 en las primeras capturas; se limpió con `pkill`. (3) En la gráfica de Deriva con un solo punto la línea de 5 % domina; mejora sola con más corridas largas. (4) "Plan terminado" y "Semana pasada" no se probaron con lector de pantalla. (5) `garmin_connect.py` recibió 429 al repetirlo; no se pudo refrescar el resto de `data/` al final de F1 (las series de FC sí están).

## v4.4

- **F2 pasos `repeat`.** El plan trae grupos `repeat` (caminatas, calidad) aunque el plan de F2 no los menciona: se suben como grupo de repetición de Garmin (`RepeatGroupDTO`, hijos con `childStepId` = número de grupo). Los pasos `optional` (picos de Z3) se suben como pasos normales con su nota "opcional".
- **F2 zona en rango.** Si un paso trae `Z1-Z2`, el objetivo es la primera zona (la más baja). Pedro hoy no tiene pasos así.
- **F2 JSON a mano.** El entrenamiento se arma como dict (mismo formato que `RunningWorkout.to_dict()`, IDs verificados en `garminconnect/workout.py` 0.3.20) para que `reloj_plan.py` no importe la librería. Va en `dashboard/reloj_plan.py`.
- **F3 simulación sin red.** Sin `--si`, `semana` no inicia sesión en Garmin (solo corre `garmin_connect.py` y lee archivos), así que no sabe si un enviado ya no existe allá; eso solo se resuelve con `--si` (un 404 al borrar cuenta como borrado).
- **F3 `data/reloj.json`** guarda además `lunes` (lunes de la semana en que se mandó, para saber qué estaba hecho aunque la semana del plan se repita) y `semana_n` en cada enviado (para no subir de nuevo una sesión pendiente que se conserva). Estado `incompleta` cuenta como pendiente.
- **F3 dispositivo.** `get_primary_training_device()` trae `deviceId: null` en la cuenta de Pedro, así que se usa `get_device_last_used()["userDeviceId"]` (el que sincronizó último).
- **F3 no se probó `--si`** (escribe en Garmin): lo prueba Opus con Pedro. La salida real de la simulación (semana 3, 24 nov): sube `S3 · Z2 #1 · 20'` (20' Z2), `S3 · Z2 #2 · 25'` (25' Z2) y `S3 · Larga · 50'` (50' Z2); nada que borrar.

## v4.5

- **F1 Km.** `progreso.semanas[].km` ya existía (lo usa el globito de Volumen): la pestaña Km solo es JS, sin cambio en `build.py`.
- **F2 claves nuevas.** `progreso.mejora` ahora es `{modo, ritmo, deriva, prueba}` con los textos ya armados (valor, cambio, motivo). Se quitaron `frase`, `semanas`, `corridas`, `otras` y la lista `ritmo` de `mejora` (nadie más las leía). `m.mejora_frase`, `m.conteos_otras` y `m.frase_otras` quedaron sin uso en el sitio pero se dejaron en `metrics.py` con sus pruebas (borrarlas es opcional). El ritmo "de inicio" es el promedio de corridas válidas de las semanas 1–2 del plan (mismo criterio que la base de la prueba); sin ellas el cuadrito muestra el ritmo actual sin comparación y lo dice.
- **F2 ámbar.** Se agregó el token `--mal-ink` (ámbar oscuro en claro, ámbar claro en oscuro) para el texto de "empeora"; el ▲/▼ y las palabras "más lento"/"pasó de 5 %" siempre acompañan al color.
- **F2 deriva.** El cuadrito muestra la última corrida con deriva calculada (ya cumple las reglas de validez); ✓ si < 5 %, ⚠ si no.
- **F3.** La tarjeta "Marcas y carreras" es `ancha`; el ancla `#prog-carreras` (para "Ver todo en Progreso › Carreras" desde Hoy) quedó en el bloque de carreras.
- **F4 ayuda.** Vive en `dashboard/ayuda.py` (lógica pura) y sale como `ayuda: [{titulo, parrafos, lista: [{t, x}]}]`. `ayuda` es clave de primer nivel y está en la lista blanca de `validar.py`; si falta en un data.json viejo, el botón **?** no aparece. «← Volver» regresa a la pestaña desde donde se abrió. Se asumió: con `variada: true` el generador no pone picos de Z3, así que la ayuda no los menciona.
- **F4 pendiente.** La nota fija de la tarjeta de 12 semanas en Plan ("Las semanas de descarga son todo continuo en Z2") no es cierta con caminatas; no es parte de la ayuda y no se tocó.

## v5

- **F0 `modo`.** `normalizar_config` acepta `modo` (`pages` por defecto, `web`) y lo valida; no está en `config.example.yaml`. Con `web`: "Corre /ajustar…" → "Ve a Ajustes…" (tarjeta Plan terminado, ayuda de la prueba), "(con /ajustar)" → "(desde Ajustes)" y el texto de `fcmax_vacia` dice Ajustes en vez de config.yaml. `app.js` ya usaba `t.siguiente`, no cambió.
- **F0 `ui.menu` y `ui.acciones_url`.** `build_ui` lee `config["menu"]` (default `[]`, `[{texto, url}]` relativas) y `config["acciones_url"]` (en modo web la liga la pone quien llama; ya no se lee `GITHUB_REPOSITORY` del entorno). Única diferencia en el `data.json` de Pedro: `ui.menu: []`.
- **F0 `garmin_connect.py` sin config.** Si no existe `config.yaml` usa `ajustes.config_por_defecto()` (tipos de actividad de `defaults.yaml`); si existe pero está mal sigue tronando. `main(argv, cliente)` recibe el cliente para pruebas. Nuevos: `--dias-actividades N` (el 2.º posicional sigue valiendo) y `--historial-desde AAAA-MM-DD` (filtra las corridas del historial y deja de paginar al pasar de esa fecha; sin la bandera baja todo, como hoy). `historial_corridas.json` no lleva `es_carrera` (no cambia lo que ya calculaba el motor).
- **F0 `paquete.py`.** Importa `metrics`, `ajustes` y `validar` con el mismo estilo plano que el resto (`dashboard/` en `sys.path`). `splits` también se permite dentro de `activity_details` (es la lista de tramos trote/caminata, sin GPS) además de `serie`; en cualquier otro lado siguen prohibidos. `daily` solo sube `daily_summaries` (`calendarDate`, `heartRate.restingValue`), `sleep` y `hrv`; `body_battery` y `stress` no los lee el motor y no suben. `feel` del detalle tampoco se usa y no sube. `motor` = `MOTOR_SHA`, o el commit de git del motor, o `local`.
- **F0 `es_carrera`.** Si la actividad trae la clave `es_carrera` (paquete), manda sobre el nombre; el evento `race` de Garmin y las fechas de `corrida.carreras` de la config siguen aplicando en la web.
- **F0 regla de oro.** `build()` del `data/` crudo == `build()` del paquete armado de `data/` (prueba con 4 fechas, JSON normalizado). `build.py --day 2026-11-25` de Pedro solo difiere en `generado` y en `ui.menu: []` (nueva clave con default).
- **F1 entorno.** El `.venv` es Python 3.14 (el Dockerfile usa 3.12); `web/requirements.txt` fija versiones y se instaló en `.venv`. Starlette avisa que `TestClient` con `httpx` está obsoleto (solo un warning).
- **F1 liga de entrada en dos pasos.** `GET /entrar/liga/<token>` solo muestra un botón "Entrar" y es el `POST` (con CSRF) el que gasta la liga: los escáneres de correo abren las ligas y, si el GET las gastara, la persona vería "liga vencida".
- **F1 CSRF.** Cookie aleatoria `csrf` (HttpOnly) y campo oculto = HMAC-SHA256 de esa cookie con `SECRET_KEY`; se compara con `compare_digest`. Aplica a todo POST de formulario; el tubo (Bearer) no lo usa.
- **F1 cookies `Secure`.** Siempre, salvo cuando `BASE_URL` es `http://localhost` o `127.0.0.1` (Safari no manda cookies Secure por http en local). Las pruebas usan `https://`.
- **F1 sesiones.** La tabla guarda el SHA-256 del valor de la cookie (no el valor). La renovación (60 días desde el último uso) se anota a lo más cada hora para no escribir en cada clic.
- **F1 `puede_ver`/`puede_editar`.** Ya miran la tabla `coaches` (dueño o coach); la UI de coach llega en F5. `/a/<id>/data.json` ya existe (404 si no hay acceso) para poder probar el aislamiento. El admin no ve a otros salvo que sea su coach.
- **F1 orden de actividades.** El motor depende del orden de `activities` (empates y "la última"); `datos.leer_archivos` las entrega por `startTimeLocal` descendente (como Garmin) y la prueba de regla de oro con filas barajadas lo vigila.
- **F1 InBody.** `inbody` guarda una fila por medición; `prime` y `nota` del archivo viajan dentro de los ajustes crudos como `inbody_prime`/`inbody_nota` (`normalizar_config` los ignora) para que `composicion()` dé lo mismo que con `plan/inbody.json`.
- **F1 menú.** `calculo.MENU` (Salir en F1; crece con cada fase) llega a `ui.menu`; `vistas.js` lo pinta en un `<nav id="menu-web">` bajo el título (oculto si viene vacío, como en Pages). `ui.menu`, `ui.acciones_url` y `modo` se pasan por `normalizar_config` (claves `menu`, `acciones_url`) con default vacío.
- **F1 `/` sin ajustes.** Muestra "Tu cuenta está lista" hasta que F2 ponga el onboarding.
- **F1 `uvicorn web.app:app`.** `app` se crea perezosamente (`__getattr__` del módulo) para poder importar `web.app` sin variables de entorno.
- **F1 migraciones.** `web/alembic.ini` + `web/alembic/`; la URL sale de `DATABASE_URL` o `-x url=…`. Local: `.venv/bin/alembic -c web/alembic.ini upgrade head` y luego `.venv/bin/python -m uvicorn web.app:app`. Una prueba verifica que la migración crea todas las tablas de los modelos.
- **F1 `importar`.** `--repo-id` es la sal de los ids de actividad: para Pedro en producción debe ser el `GITHUB_REPOSITORY_ID` de su repo, así las subidas del Action no duplican lo importado.
- **F1 historial.** `datos_garmin` guarda las corridas del historial una por una (clave = `startTimeLocal`) y las mezcla (upsert) en vez de reemplazarlas: así `--historial-desde` (parcial) no borra lo anterior.
- **F1 no se hizo:** pantalla de admin (F7), nada de Resend real, nada de Docker/Cloud Run (F2).
- **F2 `instrucciones` sin vincular.** Para que `subir.py` lo trate igual que `subida`, ambos endpoints responden 403 "repo no vinculado" cuando no hay usuario; `vinculado` en la respuesta 200 siempre es `true`. Primera corrida (sin subida ok) = `dias_actividades: 365` y `historial_desde` de hace 365 días; después `120` y `historial_desde` solo si la web lo pidió (`usuarios.historial_desde`, se limpia al llegar una subida ok).
- **F2 OIDC.** Rechaza `alg` distinto de RS256 (incluido `none`), `kid` desconocido, `aud` ≠ `OIDC_AUDIENCE`, `iss` ≠ GitHub, vencido y cualquier `job_workflow_ref` que no sea `motor.yml` de `pegongorasep/garmin-dashboard` en `refs/tags/stable` o `refs/heads/main` (así lo dicen las pruebas). Pedro publica con `motor_ref: github.sha` pero el claim sale con el ref del workflow llamador (`refs/heads/main`); **Opus: confirmar el claim real** en la primera corrida de Pedro. El JWKS se cachea 1 h en memoria (se pierde al dormir Cloud Run, no hay problema).
- **F2 gzip.** El cuerpo va con `Content-Encoding: gzip`; se limita a 10 MB comprimido y 12 MB descomprimido (descompresión con tope, contra bombas). Sin `Content-Encoding` también se acepta JSON plano.
- **F2.1 vinculación con código (reemplaza a "F2 vinculación").** El owner solo no basta. Repo no privado (o token sin `repository_visibility`) → nunca se vincula solo; `web.cli vincular <correo> <owner/repo> <repo_id>`. Repo privado con un único usuario con consentimiento y owner igual → pendiente en la tabla `vinculos_pendientes` (migración 0002) con hash del código, repo/repo_id/owner_id candidatos, 1 h y contador de intentos; el 403 trae `codigo`. El código **no se guarda**: se deriva con HMAC(`SECRET_KEY`, nonce) para poder mostrarlo otra vez mientras viva el pendiente (si se rota `SECRET_KEY` los pendientes dejan de coincidir; basta otra corrida). Un pendiente de otro repo del mismo usuario se reemplaza. 5 intentos y se borra; comparación con `hmac.compare_digest`. La subida que genera el código no se guarda. Un usuario ya vinculado sigue sin aceptar otro repo.
- **F2 `subir.py`.** Siempre sale con código 0. El resultado de `instrucciones` pasa por una regex antes de ir al shell. `motor.yml` decide `publicar` = hay `config.yaml` **y** la web no dijo `false`; si no, se salta construir, validar, configurar Pages, subir el artefacto y copiar CLAUDE.md, y el job `deploy` no corre. La web caída o sin vincular da el mismo resultado que antes de v5 para repos con `config.yaml`. No se probó en GitHub (sin push).
- **F2 historial.** `scripts/subir.py` pasa `--historial-desde` solo si la web lo manda; sin él `garmin_connect.py` baja todo el historial como siempre.
- **F2 onboarding.** La liga "Crear mi copia" lleva `&name=ahilallevas-datos` (`nombre_repo_sugerido` en `web/config.py`); las ligas de los pasos 4–6 usan `<owner>/ahilallevas-datos` hasta que haya un repo real (pendiente o vinculado) y entonces ese. Nota visible: "Si le pusiste otro nombre, abre tu repo en GitHub y sigue igual". Pasos 3–5 son páginas de lectura (`?paso=N`); el 6 pide el código y, ya vinculado, ofrece "Run workflow" y consulta `/api/estado` cada 10 s. El paso 7 y la creación del plan exigen consentimiento + usuario de GitHub + primera subida guardada. `sensor` va en `usuarios.sensor`; zona horaria: lista corta más UTC.
- **F2 consentimiento.** Se pide la versión vigente (`2026-12`); `/` manda a `/bienvenida` si falta consentimiento o plan. `/data.json` no exige consentimiento (no hay datos sin él: no se vincula nada).
- **F2 aviso de privacidad.** Falta el **nombre completo y domicilio del responsable** (la LFPDPPP los pide) y el correo ARCO: el correo sale de `ADMIN_CORREO` (variable de entorno; no se escribió ninguno en el repo). **Opus/Pedro: completar antes de invitar a nadie** y revisar con un abogado si se quiere.
- **F2 banner de repo atrasado.** `ui.repo_estado` = `{texto, ligas: [{texto, url}]}` o `null`; lo calcula `calculo.estado_repo` fuera de la caché (depende de la hora). `validar.py` permite URLs solo bajo `ui.repo_estado` y solo de `https://github.com/` y `https://connect.garmin.com/app/settings/`. En GitHub Pages la clave no existe y el JS no pinta nada. Regla de oro: `ui.menu`, `ui.repo_estado` y los textos de modo web son las únicas diferencias con Pages.
- **F2 pie.** El pie de privacidad se inyecta en `index.html` desde Python al servirlo (el archivo de `site/` no cambia para Pages).
- **F2 Docker.** El daemon de Docker no estaba corriendo en esta máquina: la imagen **no se construyó**. Hay `Dockerfile`, `.dockerignore` y pruebas que leen ambos (`.dockerignore` excluye `.env`, `data/`, `config.yaml`, `plan/plan.json`, `plan/inbody.json`, `site/data.json`, `tests/`…; el Dockerfile solo copia `dashboard/`, `plan/gen_plan.py`, `plan/plan.example.json`, `site/`, `web/`, `scripts/`). Hay además una prueba que, si Docker corre, construye la imagen y lista `/app`. **Opus: construir y revisar la imagen.**
- **F2 `web.yml` / `respaldo.yml`.** Sin probar (necesitan Google Cloud). `web.yml` también crea el Cloud Run Job `ahi-cli` con la misma imagen para `web.cli`. El respaldo instala `postgresql-client-17` de PGDG para igualar la versión de Neon; **Opus: ajustar a la versión real de Neon**. Variables del repo que faltan: `GCP_PROYECTO`, `GCP_PROVEEDOR_WIF`, `GCP_CUENTA_SERVICIO`, `GCP_BUCKET_RESPALDOS`, `ADMIN_CORREO`.
- **F2 `importar` en producción.** Un Job no ve las carpetas de Pedro: lo más simple es que los archivos personales (config, plan, InBody) entren por el tubo como archivo opcional del paquete (ya planeado en F8.3, también para Pedro) y el Job solo haga `crear-admin` e `invitar`. Para eso `--repo-id` de `importar` debe ser el `GITHUB_REPOSITORY_ID` de su repo si se usara.
- **F2 la key.** Ningún formulario de la web tiene un campo para la key de Garmin (prueba que revisa todas las plantillas); el único JS nuevo copia el texto `PERSONAL_API_KEY` y consulta `/api/estado`.
- **F2.1 `subir.py`.** El código se escribe en `$GITHUB_STEP_SUMMARY` solo si tiene exactamente 6 dígitos; el log común solo dice que está en el resumen.
- **F3 `aplicar_cambio` (`web/cambios.py`).** `aplicar_cambio(db, atleta, autor, via, descripcion, nuevo)` con `nuevo = {"ajustes"?, "plan"?, "inbody"?}`; guarda `antes`/`despues` solo de esas claves (InBody = lista completa de mediciones por fecha) y exige `puede_editar(autor, atleta)` (`SinPermiso`). Pasan por ahí ajustes, plan, InBody, el onboarding (vía `sistema`) y `web.cli importar` (vía `sistema`, sin autor). No hay migración nueva: `cambios` y `inbody` ya existían.
- **F3 deshacer.** Aplica el `antes` como un cambio nuevo (`via` = `web` o `coach` según quién deshace) y marca `deshecho_por`. No se puede deshacer un cambio que **creó** algo (`antes` con `None`: p. ej. el plan del onboarding), uno ya deshecho ni un "Deshacer". Deshacer vuelve el **estado completo anterior** de esas claves: si hubo cambios posteriores sobre lo mismo, también se pierden (el historial lo deja a la vista).
- **F3 avisos.** `avisos: [{id, texto, fecha, url}]` en `data.json` (clave de primer nivel en la lista blanca de `validar.py`), solo si hay; se calcula fuera de la caché. Salen los cambios `via` `coach` o `ia` que no están vistos ni deshechos. El banner trae "Ver y deshacer" → `/historial` (el JS no hace POST: el deshacer lleva CSRF y vive en esa página); "Marcar todo como visto" también está ahí. Un cambio propio por la web nace visto; uno de la IA del propio atleta sí avisa ("Tu IA cambió: …").
- **F3 `/ajustes`.** Un formulario con todo lo de `/ajustar` (más escalón y sensor). Conserva lo que el formulario no maneja (`umbrales`, `pruebas`, `fc_max_piso`, categorías personalizadas…). Se regenera el plan **solo si cambia algo que lo afecta** (`plan_vivo.CLAVES_PLAN`: nivel, intensidad, calidad, caminatas, variada, semanas, base, inicio, escalón), nunca por un título o un sensor; así el plan de Pedro (editado a mano) no se rehace por tocar otra cosa. Antes de guardar sale una página de confirmación con "esto rehace tu plan desde la semana N; las semanas ya pasadas no cambian". Las semanas ya pasadas del plan anterior se conservan si el inicio no cambió; si cambió el inicio se rehace todo. **Las ediciones manuales de sesiones de semanas futuras se pierden al regenerar** (la confirmación lo dice). Los errores de `normalizar_config` salen junto al campo cuando el mensaje lo permite (si no, arriba).
- **F3 sensor.** Vive en `perfil.sensor` de los ajustes (default `banda`); `usuarios.sensor` queda como copia/valor inicial del onboarding. Una corrida de la web cuenta `perfil.sensor` si existe, si no `usuarios.sensor`.
- **F3 rutas de coach.** Todas las páginas valen también bajo `/a/<id>/…` (para F5): `resolver` responde 404 sin `puede_editar`. Probado con otro usuario y con un coach.
- **F3 InBody.** `/cuerpo` (lista), `/cuerpo/nuevo`, `/cuerpo/<fecha>/editar` y `/borrar`. La clave de una medición es su **fecha** (una por día; los ids de fila cambian con cada `aplicar_cambio`). Obligatorios: fecha y peso (como pide el plan), pero el motor necesita también `pgc` y `mme_kg`: una medición sin ellos se guarda y se lista con el aviso "Falta % de grasa o músculo", y `calculo.inbody_de` no la pasa al motor (para no romper `composicion`). Editar conserva lo que el formulario no maneja (la hoja completa).
- **F3 reloj de las páginas.** `crear_app(..., reloj=)` (por defecto UTC ahora) fija "hoy" en pruebas; `/data.json` y las páginas lo usan.
- **F4 dónde vive el plan vivo.** `corrida.metas`, `corrida.eventos`, `corrida.escalon` en los ajustes crudos (defaults vacíos; `normalizar_config` los valida y los pone en `metas`, `eventos`, `escalon`, `escalera`). El plan guardado (`planes`) es el generado; las carreras y los viajes con correr se **aplican al calcular** (`plan_vivo.plan_efectivo`), así quitar un evento o deshacerlo no deja restos. Sin metas ni viajes con correr `plan_efectivo` devuelve el mismo plan (idéntico).
- **F4 pausas en vez de "pausar sesiones".** Viaje sin correr, enfermedad y lesión **no gastan semana del plan**: esa semana del calendario queda en pausa (`config.pausas`, lunes AAAA-MM-DD; `metrics.week_index(..., pausas)` devuelve `None` y el plan se reanuda donde iba). Equivale a "repetir la semana" que pide el plan, sin necesidad de ofrecerlo al volver (la tarjeta de hoy dice "el plan está en pausa"; no se agregó botón "repetir" al cerrar el evento). Una semana que el evento toca aunque sea un día queda entera en pausa. Un evento abierto (sin `hasta`) llega hasta hoy y crece cada día; **"Ya estoy bien"** lo cierra con la fecha de hoy. `config.pausas` solo la pone la web (calculada de `eventos` y de la fecha); en Pages es `[]`.
- **F4 semana de carrera/descarga/viaje ligero.** Carrera dentro del plan: su semana = 2 Z2 al 60 % de la Z2 de esa semana (mín. 10', redondeo a 5'), la anterior = cada sesión en su versión suave (`easy`; calidad, variada y prueba pasan a Z2/Larga) y `kind: descarga`; si ya era descarga solo se marca. Viaje con correr = 2 Z2 con la versión suave de los minutos de la Z2. La semana lleva `evento` (`carrera`, `descarga_carrera`, `viaje`) y su `focus` lo dice. Si la carrera cae en la semana de la prueba, la prueba desaparece de ese plan. **Choque conocido:** el plan se indexa por número de semana, así que si una semana está repetida (`semanas_repetidas`) el cambio de carrera/viaje se aplica a todas sus copias. La fecha de la carrera entra en `carreras` de la config (el dashboard la reconoce) y `plan.eventos` (solo si hay) la lista con los viajes y enfermedades.
- **F4 `plan.eventos`.** Se arma en `build.eventos_plan` desde la config y **solo existe si hay eventos o metas** (así el `data.json` de quien no los usa queda idéntico). Es lista blanca por estar dentro de `plan`.
- **F4 repeticiones en sesiones.** Se reutiliza el formato que ya existía en el plan: `{"kind": "repeat", "times": n, "steps": [...]}` (no `{"repetir", "pasos"}`), así `convert_steps`, `rampas_de`, `rachas_de`, las siluetas del sitio y `reloj_plan.pasos_garmin` ya lo entienden sin cambios (probado con la Larga 8'/1' × 6 + 10', 64'). El editor (`/plan/sesion/<n>/<id>`) tiene una fila por paso (trote/caminata, minutos, zona, nota) y hasta 4 grupos con sus repeticiones; sin repeticiones dentro de repeticiones. Solo se editan Z2, Larga y variadas (calidad y prueba tienen estructura propia); al editar una variada se quita `variada_tipo` (su forma pasa a trote/caminata o continuo). La versión suave no cambia. Para agregar más de las 4 filas vacías hay que guardar y reabrir.
- **F4 escalera.** `corrida.escalon` ∈ `3/1, 5/1, 8/1, 12/1, continuo`; sin escalón manda el bloque como hoy (3 → 5 → 8): los planes de quien hace caminatas **no cambian**. Con escalón fijo todas las sesiones de caminata usan ese trote; `continuo` las vuelve continuas (`caminatas` pasa a `false`). Un escalón explícito manda sobre `caminatas`. "Subir escalón" rehace el plan desde la semana de hoy. El semáforo **solo sugiere** (texto en `/plan`): las dos últimas semanas pasadas con todas las sesiones hechas y sin días rojos.
- **F4 siguiente bloque.** Solo cuando `plan_terminado`. Misma config, `inicio` = lunes siguiente al final (cuenta repetidas y pausas), `semanas_repetidas = []`; el resultado de la prueba se agrega a `corrida.pruebas` para que la próxima se compare contra él ("base = lo que logró en la prueba"); `base_min` **no sube** ("misma config"). El plan viejo queda en el historial (`antes` del cambio). La tarjeta `plan_terminado` trae `siguiente_url: "/plan#siguiente"` (solo en la web) y el JS la pinta como liga.
- **F4 sensor muñeca.** Con `perfil.sensor: muñeca` no se calcula la **deriva** (`run_rows` la deja en `None`) y el cuadro de deriva de Progreso dice por qué ("necesita banda de pecho"). Es lo único que `metrics` calcula con la serie de FC que depende de la banda; `fc_max_correa_desde` es una fecha que pone la persona, no se tocó. Default `banda`: Pedro y los amigos no cambian.
- **F4 JS.** `listaEventos` (Plan, tarjeta de 12 semanas), banner `#avisos-web` (misma clase que el aviso de repo atrasado), `t.tipo === "pausa"` en el banner de hoy y la liga "Armar siguiente bloque" en la tarjeta de plan terminado. Nada se pinta si las claves no vienen (Pages).
- **F4 `/reloj`.** `reloj_plan.semana_actual` usa `metrics.semana_del_plan` (cuenta pausas; en la config de Pedro son `[]`); `pasos_garmin` ya expandía `repeat` como grupo de Garmin. Prueba nueva con la Larga 8'/1'.
- **F4 regla de oro.** `plan_efectivo(plan_de_Pedro, cfg)` es el mismo objeto, `gen_plan.generar(cfg)` == `plan/plan.json`, y `build.py --day 2026-11-25` da el mismo `data.json` (salvo `generado`) antes y después de F3/F4. Con modo web, `calculo.calcular` == `build()` de Pages salvo las diferencias ya nombradas (`ui.menu`, `ui.repo_estado`, textos de Ajustes).

- F5a: `/coach` usa un único mensaje neutro ("Si esa persona tiene cuenta, ya tiene acceso") para correo inexistente, propio o ya con acceso; al quitar, se borra la fila de `Coach`. Ícono del menú: `medalla` (no hay uno de personas en `site/iconos.js`).

- **F6 base confirmada (Opus).** Claude (conectores personalizados) y ChatGPT (modo desarrollador / apps) se conectan a un servidor MCP remoto por **HTTP streamable** en una URL pública (`BASE_URL/mcp`). Ambos descubren OAuth con `/.well-known/oauth-protected-resource` (RFC 9728; ante un 401 el servidor manda `WWW-Authenticate: Bearer resource_metadata="…"`) y `/.well-known/oauth-authorization-server` (RFC 8414). Se registran con **registro dinámico** (RFC 7591, cliente público, `token_endpoint_auth_method=none`), usan código de autorización con **PKCE S256** y mandan `resource` (RFC 8707), que se acepta y se revisa si viene. No se fijan URLs de regreso: se aceptan las `redirect_uris` del registro si son https (o `http://localhost` / `127.0.0.1` para pruebas).
- **F6a implementación.** Sin Authlib: los endpoints se escribieron directo (`web/oauth.py`) con lo que ya hay; tokens opacos aleatorios guardados solo como SHA-256. `mcp==2.3.0` queda en `web/requirements.txt` (y en `.venv`) para F6b. Tablas `oauth_clientes`, `oauth_codigos`, `oauth_tokens` (migración 0003). Acceso 1 h; refresh 30 días (decisión mía) que **rota reescribiendo la misma fila**, así el refresh anterior deja de servir; un solo par por conexión. Código de 10 min y un solo uso (se gasta aun si PKCE falla); si un código ya usado se presenta otra vez, se borran los tokens que dio. Cada cliente registrado ve solo sus propios códigos/tokens.
- **F6a decisiones simples.** `redirect_uri` debe coincidir exacto con una registrada; con cliente o URI inválidos no se redirige (página de error). El registro es público y sin límite (máx. 10 URIs, nombre ≤ 100 caracteres); los clientes sin tokens quedan huérfanos y se pueden limpiar en F7. Sin sesión, `/oauth/autorizar` muestra "Entra primero" y guarda la liga en la cookie `oauth_volver` (30 min); al entrar con la liga del correo, `/entrar/liga` redirige de vuelta al consentimiento. El consentimiento amplía `form-action` del CSP con el origen de la IA (si no, Chrome bloquea la redirección final). Un solo permiso (`scope` `plan`): ver y cambiar; no hay lectura sola. `oauth.usuario_de_token` y `oauth.revocar` quedan listos para F6b/F6c.

### v5 F6b (servidor MCP de lectura)
- `mcp` 2.x: `MCPServer` (ya no FastMCP). `/mcp` es una sub-app ASGI con transporte HTTP streamable **sin estado** (cada petición lleva su token; sin sesiones que guardar), montada con un envoltorio que valida el token (401 + `WWW-Authenticate`) y deja el usuario en un `ContextVar`. El ciclo de vida del SDK se une al de la app (`lifespan_context`), así que las pruebas usan `with cliente:`.
- Protección de Host/Origin del SDK activa: solo el host de `BASE_URL`, localhost, claude.ai y chatgpt.com.
- Los errores de acceso son `ToolError` (si no, el SDK esconde el mensaje); mismo mensaje exista o no la persona.
- Cookie `oauth_volver`: `oauth.volver_seguro` solo acepta una ruta que empiece con `/oauth/autorizar?` (sin `\`, CR ni LF); lo demás va a `/`. Ya era así, ahora tiene función propia y prueba.

### v5 F6c (herramientas de escritura, /conexiones, guía)
- `agregar_evento`: viaje sin `modo` usa "igual" (la persona dice que sigue entrenando); enfermedad/lesión siempre pausan. Un viaje sin `hasta` se rechaza.
- `cambiar_ajustes` solo toca: nivel, intensidad, caminatas, variada, semanas, z2_min, larga_min, calidad_tipos (lo más simple y seguro; reutiliza la validación del formulario). Si cambia el plan, lo rehace desde la semana en curso sin pedir confirmación (queda deshacible en el historial).
- `/conexiones` es solo de la cuenta propia (sin versión `/a/<id>`); revocar borra la fila del token, así que el acceso y el refresh dejan de servir.
- Los cambios hechos por una IA quedan con `via="ia"` y `visto=False`, así aparecen como aviso nuevo en el historial.

### v5 F7a (mis datos y borrar cuenta)
- Registro anónimo: tabla nueva `cuentas_borradas` (id, fecha), migración 0004. La fila de `usuarios` se borra por completo (el correo queda libre para una invitación nueva); la columna `borrado` (borrado suave) no se usa aquí.
- Al borrar: las invitaciones que creó se borran; en las que usó, `usada_por` queda en NULL; los cambios que hizo en datos de otras personas siguen, con `autor_id` NULL. No existen "tokens del tubo" en la base (usa OIDC), así que no hay nada más que borrar.
- El ZIP no incluye correos ni datos de otras personas: los accesos de coach solo llevan dirección y fecha. La descarga es un GET con sesión (sin CSRF, no cambia nada).
- Mis datos tiene botón en el menú (_nav) además del enlace desde /privacidad.

### v5 F7b (panel de admin)
- Admin = `es_admin` o correo igual a `ADMIN_CORREO`; cualquier otra persona (o sin sesión) recibe 404, también en los POST. El botón "Admin" del menú sale solo para el admin.
- El token de una invitación solo se guarda como hash: la liga se ve únicamente en la respuesta que la crea (sin redirigir). Revocar borra la fila (solo pendientes).
- Versión "vigente" del motor = la de la subida correcta más reciente de todas las personas. "Atrasado" = última subida con más de 2 días o versión distinta; quien aún no ha subido sale como "sin subidas" y no cuenta como atrasado.
- La tabla solo lleva correo, apodo, repo, última subida y motor; la liga a `/a/<id>/ajustes` solo aparece si `puede_ver` lo permite (el admin que no es coach no ve ninguna).

### v5 F7c (PWA)
- Sin Pillow: los PNG se dibujan con `scripts/iconos_pwa.py` (zlib puro) y se commitean en `site/`.
- El service worker solo guarda estáticos y `data.json` (red primero). Las páginas HTML no se guardan (llevan sesión). Riesgo menor: en un equipo compartido, sin red podría verse el último `data.json` guardado; aceptado.
- En `site/index.html` los enlaces al manifest/ícono son relativos (sirve también en Pages); el SW solo se registra en las páginas de la web (`base.html`). La vista con sesión (`/`) lo registra por `PIE_SITIO` en `web/app.py`.

- v5 F8b: la primera subida lleva `personales` ({config, plan, inbody}) en el paquete; la web los importa solo si no hay fila en `ajustes` y un config inválido se salta (log) sin tumbar la subida. Se guarda el config crudo como `importar_carpeta`; el data.json público sigue saliendo de la lista blanca. `motor.yml` ya saltaba el paso de CLAUDE.md/skills con `decidir.publicar=false` (migrados), solo se anotó.

### v5 F8c
- `plantilla_v5/` lista en este repo. El repo `pegongorasep/ahi-la-llevas-plantilla` aún NO existe (Opus lo crea con permiso de Pedro). Mientras tanto la web sigue usando `garmin-prueba` (setting `plantilla_repo`, env `PLANTILLA_REPO`); al crear el repo, poner `PLANTILLA_REPO=ahi-la-llevas-plantilla` o cambiar el default a `PLANTILLA_V5_REPO`.

## v5 login (docs/historial/PLAN_LOGIN.md)

- **L1 Google.** Sin `GOOGLE_CLIENT_ID`/`GOOGLE_CLIENT_SECRET` el botón no aparece. Para activarlo, Pedro:
  1. Entra a Google Cloud Console, proyecto de Ahí la Llevas, APIs y servicios, Pantalla de consentimiento OAuth (externa, scopes `openid` y `email`; publicarla en producción para que no quede en modo prueba).
  2. Credenciales, Crear credenciales, ID de cliente OAuth, tipo «Aplicación web».
  3. URI de redireccionamiento autorizado: `https://<BASE_URL>/entrar/google/vuelta` (y `http://localhost:8000/entrar/google/vuelta` para pruebas).
  4. Guarda el ID y el secreto en Google Secret Manager como `GOOGLE_CLIENT_ID` y `GOOGLE_CLIENT_SECRET` y exponlos al servicio de Cloud Run (nunca en el chat ni en el repo).
- Decisión simple: la identificación por correo exige `email_verified=true`; una cuenta ya ligada a un `google_sub` distinto no se re-liga. El estado/nonce/PKCE viaja en una cookie HttpOnly de 10 min limitada a `/entrar/google`.
- Tras entrar con Google va a `/` (o al conector si hay cookie); `/` manda a `/bienvenida` si falta el onboarding. L3 cambiará el destino.
- «Ligar mi cuenta de Google» quedó en `/privacidad/mis-datos` (lo más simple; ya hay sesión y página de cuenta).

## v5 login L2 (código de 6 dígitos)
- Tabla nueva `codigos_login` (migración 0006), no se reutilizó LigaLogin: necesita contador de intentos. Se guarda HMAC(SECRET_KEY, usuario:código), nunca el código.
- Un código vale 10 min, un uso, 5 intentos fallidos (luego se bloquea y hay que pedir otro); tope de 5 pedidos por hora por persona.
- La liga `/entrar/liga/<token>` se dejó funcionando (lo más simple, no se borra código) pero ya no se manda por correo; se puede quitar cuando se quiera.
- Respuesta neutra: código malo, vencido o correo inexistente dan el mismo mensaje.

### v5 login: L3 (/instalar)
- Tras entrar (Google o código) sin cookie del conector y con onboarding completo (consentimiento y plan) se va a `/instalar?siguiente=/`; si falta onboarding, a `/` (que ya manda a `/bienvenida`).
- `siguiente` solo acepta rutas relativas del sitio (`oauth.ruta_relativa`); si no, `/`. El ícono `compartir` no existe en iconos.js: las instrucciones de iPhone van solo con texto.
- «Ahora no» se recuerda en localStorage (`instalar_ahora_no`); la app ya instalada (standalone) se salta la página.

## v5 idiomas
- I1: el selector de idioma vive en `/ajustes` (solo para uno mismo, no en `/a/<id>/ajustes`); `POST /idioma` guarda en la cuenta y en la cookie.
- I1: `auth.MENSAJE_LIGA` se queda en español (lo usan pruebas); la web usa `entrar.mensaje_liga` en el idioma de la petición.
- I1: `pie()` en `componentes.html` recibe `t` opcional; sin él cae al español (el catálogo `/diseno` aún lo llama sin `t`).
- **I3 (sitio):** `idioma` en data.json solo sale si está en `config.yaml` (sin él, el sitio usa `navigator.language`); la web siempre lo manda (idioma de quien ve). Textos del JS en `sitio.*` de `i18n/*.yaml`, copiados a `site/i18n/*.json` por el build (y la web los sirve desde el catálogo en `/i18n/<idioma>.json`). `/diseno` solo carga el catálogo en español: sus textos de ejemplo siguen en español (es doc del admin). Los textos que arma Python en data.json (ayuda, avisos, nombres de zona/categoría, notas) quedan para I4.
- **I4 (textos del motor):** el idioma del cálculo viaja en `config["idioma"]` (Pages: `config.yaml`, por defecto es; web: el de la petición > cuenta > es) y `build.build()` lo fija en un `ContextVar` (`i18n.usar`) para que las funciones puras de `metrics`/`tipos`/`ayuda` pidan sus textos con `i18n.tt("motor.*")` sin cambiar firmas. La caché de `web/calculo` lleva el idioma en su huella. Las claves `motor.*` no van al JS (solo `sitio.*`).
- **I4 (plan):** el plan guardado sigue en español; `dashboard/plan_i18n.py` reconoce nombres, notas y `focus` conocidos por el catálogo `es` y los traduce al armar data.json (lo que escribió la persona queda tal cual). No se añadieron `nombre_id`/`nota_id` a `gen_plan` (los planes ya guardados no los traen); `build` emite `nota_id` en cada paso con nota conocida y el JS compara con él (ya no `p.note === "opcional"`). `etiqueta` de semana sigue siendo un id; el JS la traduce (`sitio.plan.et_*`).
- **I4 (pendiente a propósito):** los `ConfigError` de `ajustes.py` (mensajes para quien edita config.yaml) y los textos de `reloj_plan` siguen en español; menús/`plan_acciones` de la web (`web/calculo.MENU`) y el aviso `estado_repo` siguen en español.

## v5 idiomas (I5)
- Vocabulario del inglés: "Run/walk" (no "Jog and walk"), "Easy run #1/#2", "Long run", "Zone 2" (Z2 en textos cortos), "Deload week", "Race week". Se conserva "jog/jogging" como verbo dentro de las frases.
- Menú, acciones del plan y aviso de repo de `web/calculo.py` ahora salen de `web.*` del catálogo; `MENU` y `PLAN_ACCIONES` quedan como la versión en español (las pruebas los comparan).
- Prueba anti-español (`test_sin_texto_en_espanol_fuera_del_catalogo`): heurística de tildes/ñ/¿¡ en cadenas de plantillas y JS; lista `PERMITIDAS_ESPANOL`. No cubre `catalogo.html` (admin, en español).
- Siguen en español a propósito: ConfigError, reloj_plan, MCP.

## v5 solo cuerpo
- C1: `Usuario.uso` (None = completo, "cuerpo"). La pregunta «¿Qué quieres usar?» sale tras el aviso mientras `uso` sea None y no haya usuario de GitHub, repo ni pendiente (cuentas viejas no la ven). Elegir completo guarda `uso="completo"` (equivale a None) para no repetirla.
- C1: cuerpo no crea fila de `Ajustes` (zona horaria y título quedan en los valores por defecto); así «Activar entrenamiento» solo cambia `uso` y el onboarding retoma desde GitHub. Pendiente C2: `/` de un cuerpo hoy sirve el sitio completo.

### v5 solo cuerpo (C2)
- data.json de quien usa solo cuerpo: se corre el motor con ajustes de fábrica y datos vacíos y `calculo.solo_cuerpo` lo recorta (claves obligatorias vacías, `composicion`, `ui.solo_cuerpo`, `ui.cuerpo_nuevo`). Menú sin Historial ni Coach. El sitio oculta las pestañas y muestra solo Cuerpo; sin mediciones, estado vacío con «Agregar medición». /admin muestra la columna Modo.

## v5 grupos (G2)
- «Pausar lo que comparto» es una marca en la membresía (`MiembroGrupo.pausado`), por grupo; se cambia en la página del grupo. G3 la respeta en las tarjetas.
- La liga de invitación vale 7 días y varias veces (se manda por chat); hash en la base. Máximo 6 personas por grupo (desde 2026-12-21; los grupos que ya tenían más siguen igual) y 5 grupos por persona.
- Unirse exige cuenta (solo por invitación a la web): sin sesión se pide entrar y abrir la liga otra vez. «Solo cuerpo» no puede unirse.
- Al salir la admin, la miembro más antigua pasa a admin; si no queda nadie, el grupo se borra. Solo la admin quita gente.

## v5 grupos (G4)
- Reacciones 👏 🔥 💪 por semana ISO (`Reaccion`, única por grupo/de/para/semana/emoji); POST con CSRF que alterna (poner/quitar). No a una misma, ni a quien está en pausa. Se borran al salir del grupo (las que dio y las que recibió ahí), al borrar el grupo y al borrar la cuenta.
- Límite: no había limitador general; se cuentan las reacciones creadas por la persona en la última hora (máx. 60, 429). Quitar y poner de nuevo no suma al contar quitadas, aceptable.
- El aviso en Hoy («Ana y Luis te aplaudieron») se omitió: requiere llave nueva en el data.json público (lista blanca) y JS en el sitio. Sí se ve en la tarjeta propia dentro del grupo.

## v5 sin plan (L1)
- La bandera vive en `Usuario.sin_plan` (no en Ajustes): una cuenta sin plan no tiene fila de Ajustes. Por defecto `false` (las cuentas existentes y las de tests con ajustes no cambian); solo la fija «¿Quieres un plan de running?» del onboarding (sin respuesta = No = `true`). Crear ajustes (`cambios._escribir`) la pone en `false`.
- «Quitar mi plan» solo cambia la bandera: el plan y los ajustes se quedan guardados (sin confirmación).
- Sin plan y sin ajustes, el motor usa la config de fábrica (zona America/Merida, FC máx 190) hasta que haya Ajustes; la zona real se pide si luego quiere plan. Anotado por simple.
- Con sin_plan el onboarding termina al vincular el repo (no espera la primera subida); el sitio quita la pestaña Plan (L2 pone la tarjeta).

## v5 aprende
- Los artículos viven en `aprende/es/<slug>.yaml` (`titulo`, `resumen`, `minutos`, `secciones: [{titulo, parrafos, lista}]`, `fuentes`), no en el catálogo `i18n/`: son textos largos y no caben en el catálogo plano. Solo los textos de la interfaz (menú, títulos, avisos) están en `i18n/es.yaml` y `en.yaml`.
- En inglés se muestra el artículo en español con el aviso «solo en español por ahora»; la traducción se hace cuando Pedro apruebe el español.
- El aviso «Esto no es consejo médico» sale en el artículo con `pie.consejo` (además del pie de la página).
- Menú: «Aprende» en el menú de la web (`web/calculo.menu_de`, antes de Privacidad) y en `_nav.html`. No está en el menú de `solo cuerpo` (lista fija `MENU_CUERPO`) ni bajo `/a/<id>` (los artículos no son del atleta).
- Íconos: la liga del menú ☰ usa el ícono por defecto del sitio; no se tocó `site/vistas.js` para no mover la versión del service worker.
- Los slugs aceptan solo `[a-z0-9-]`; los 11 se ordenan con `ORDEN` en `web/aprende.py`.
- Los enlaces contextuales («¿Por qué zona 2?») se agregan después de que Pedro revise.

## v5 FC máx
- La FC máx de las zonas sale siempre de Garmin (`maxHeartRateUsed`). Respaldo si Garmin no manda nada: `perfil.fc_max` de la config (los repos viejos de Pages siguen funcionando) y luego `220 - edad`.
- La web ya no deja editar FC máx ni edad en Ajustes (lo guardado queda intacto, solo respaldo). El onboarding aún las pide como respaldo.
- Aviso (`aviso_zonas`): sin valor de Garmin explica cómo sacarla; con valor y estimación (pico + 3) mayor, dice que la cambie en Garmin Connect. Nunca manda a editarla en la app.

## v5 ajustar plan

- Ajustes queda solo con lo general (perfil, actividades, cuerpo, idioma); Guardar nunca rehace el plan ni pide confirmación.
  Los días de pierna siguen ahí, así que cambiarlos no rehace el plan hasta usar «Rehacer mi plan».
- «Ajustar mi plan» = la página de antes (`/plan/acciones`, mismas rutas `/plan/*`) con dos partes: «Cambios en el camino»
  (viaje, enfermedad, carrera, repetir, escalón, siguiente bloque) y «Rehacer mi plan» (`POST /plan/rehacer`, reusa la pantalla de
  confirmación). Escalón, repetidas y carreras ya no están en ese formulario: conservan lo guardado.
- Ruta vieja: `POST /ajustes` con campos de la corrida (`nivel`) responde 307 a `/plan/rehacer`.
- «Quitar mi plan» / «Quiero un plan» viven en esa página (siguen usando `POST /ajustes/plan`); la tarjeta del sitio sin plan apunta a ella.
- Sitio: `ui.liga_ajustar_plan` (default null = sin botón; la web lo pone `/plan/acciones` si hay ajustes y plan). sw v10.

## v5 día y actividad

- **Día: lo que hiciste.** Cada día del calendario de Hoy es un botón (`aria-pressed`); la tarjeta de abajo lista las
  actividades del día (tipo del catálogo, minutos, km, FC prom., y la sesión del plan con su estado). Día elegido: hoy; en otra
  semana, el último con actividad. Sin actividad: «Día de descanso» (o «corrida planeada» / «todavía no llega»).
  Python arma `dias[].actividades` (`build.actividades_del_dia`), también en `semana_libre`, donde el calendario reemplaza la lista de texto.
- **Actividad: detalle.** Al tocar una actividad del día se abre su detalle (DS.desplegable, sin página nueva): duración, km,
  ritmo (corridas) o velocidad, FC prom./máx., calorías, desnivel, cadencia (corridas), tiempo por zona (`hrTimeInZone_*`, barra Z1–Z5),
  efecto de entrenamiento (números + etiqueta del catálogo `motor.te.*`; nunca los mensajes de Garmin) y la curva de FC
  (`curva_fc`, ≤120 puntos promediados en Python; la clave `serie` sigue prohibida). Ritmo por km solo si hay `ritmos_km`
  (hoy solo carreras, 1 actividad); los tramos trote/caminata (`splits`) no se publican. Solo entran las semanas que ya van en data.json:
  data.json de Pedro 158.5 → 172.6 KB (8 actividades en esas semanas, 5 con curva; 16 de 38 tienen serie en total).
- **Web:** el paquete ahora sube también `calories`, `movingDuration`, TE (números y `trainingEffectLabel`) de cada actividad, y
  la web ya recibía `activity_details` (con `serie`), así que calcula las mismas claves, curva incluida. Paquetes viejos sin esos
  campos solo dejan huecos (cada dato falta como `null` y no se pinta).

- **v5 sensor (pulso por actividad).** `garmin_connect.pull_activity_details` guarda en cada detalle solo `pulso: "banda"|"muñeca"` (banda si `metadataDTO.sensors` trae un sensor `HEART_RATE`; nunca serie, sku ni fabricante). Detalle sin `pulso` (viejo) se vuelve a pedir una vez; actividad sin detalle usa `config.sensor` (default banda). La deriva solo se calcula con banda; el pico de FC máx prefiere sesiones con banda (aviso seguro con banda, cauto si solo hay muñeca). Web: el paquete sube `pulso` (`paquete._detalles`); paquetes viejos caen a `usuarios.sensor`/`perfil.sensor`. Se quitó el campo «Sensor de pulso» de `/ajustes` (el valor guardado queda de respaldo; el onboarding lo sigue pidiendo). Hueco: actividades que no son corrida/CrossFit no tienen detalle, así que usan el respaldo.

- **Pages retirado 2026-11-26.** `motor.yml` quedó solo como tubo de datos (sin build, Pages ni sincronía de instrucciones); `subir.py subir` sale con 1 si la subida falla (solo "repo no vinculado" es no fatal). Se borraron `template/` y `scripts/sync_template.sh`. Se dejó a propósito, por duda: `modo` "pages"/"web" en `ajustes.normalizar_config` (y las pruebas que comparan ambos modos), el nombre `publicar_pages` y la columna `Usuario.migrado` en `web/tubo.py`/`modelos.py` (compat con motores viejos), y los tokens "pages" en `ui` de `build.py`. Quitarlos requiere tocar la regla de oro de paridad plan/data.json.
- **L5 (2026-11-27).** Se quitó `modo` (`normalizar_config` lo ignora sin error, también "pages"), todas las ramas `!= "web"` de `build.py`/`metrics.py`/`ayuda.py`, el `GITHUB_REPOSITORY` de `acciones_url`, `publicar_pages` de `/api/tubo` (ahora `{"ok": true}`; `stable` no lo lee) y los textos «/ajustar» (ahora en i18n). `Usuario.migrado` ya se quitó en la migración 0023. Los tokens de `ui` que quedaban eran de la web y se conservan.

## Planes fijos (2026-11-27)

- Retomar desde la semana X con N semanas hechas: se repiten k = N−X semanas (x = N no cambia nada; la UI ofrece 1..N−1).
- El taper de una carrera objetivo se detecta por el evento `descarga_carrera`/`carrera`.
- Las `semanas_repetidas` viejas no se aplican en la cola de un salto.
- Carrera de paso: minutos = min(larga, km×5), tipo larga, una por semana, sin versión «suave».
- `/plan/nuevo` no usa el nombre de la carrera (solo fecha y km).
- Las metas viejas con `en_plan` siguen usando `motor_v6.con_carrera` al quitarlas.
- El coach ve la vista previa desde el sitio del atleta (`/a/<id>/plan/propuesta.json`).

## Notificaciones (2026-11-28)

- `VERSION_AVISO` no cambia: el párrafo nuevo del aviso de privacidad no obliga a todos a aceptar de nuevo.
- FastAPI cierra `get_db` después de responder, así que el aviso de cambios del coach sale tras la respuesta (no antes ni dentro de ella).
- N3 («ya llegó tu corrida») solo avisa en sincronizaciones programadas: si la persona pidió la sincronización desde la web, no se manda.
- Los tipos de aviso son fijos: social, coach, corrida y semana. Cada uno tiene su interruptor, prendido de inicio.
- N4 corre los jueves 10:00 de Mérida desde `notificar.yml` (Job `ahi-cli`; solo necesita SECRET_KEY, DATABASE_URL y BASE_URL). Idempotente por semana; el ensayo (`--ensayo`) cuenta sin mandar. Los logs son públicos: solo cuentas.

## Mejoras R1–R7 (2026-11-29)

- Publicadas con SW v111. El coach que puede editar recibe `data-csrf` en `/a/<id>/` solo para «Repetir o retomar» y «Marcar/Quitar como carrera» (rutas bajo `/a/<id>/`, con `puede_editar`); avisos «Entendido», historial visto, notificaciones, grupos y sincronizar siguen fuera para él.
- Pendiente: probar las notificaciones en un teléfono real (activar, recibir la de prueba, re-suscribir al abrir la app).
