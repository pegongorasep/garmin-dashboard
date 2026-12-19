# Plan: el GPS de la salida, idéntico en Android e iOS (G1–G8)

Borrador para Pedro (2026-12-18). Meta: una sola regla del GPS, escrita una vez, con el mismo código en Kotlin y en Swift
(y el servidor de acuerdo); lo único distinto por plataforma es quién da las coordenadas (FusedLocation / CoreLocation).
Código, nombres y comentarios en inglés. Encaja con `PLAN_IOS.md` (I5 = G7) y con `REQUISITOS_NATIVA.md` §5 y §8.

## 1. Lo que hace Android hoy (y el servidor)

Archivos: `SalidaEnVivo.kt` (filtro, distancia, ritmo reciente), `RitmoYMonito.kt` (parciales `MarcadorKm`, `Ritmos`,
`Marchas`, y además la pose del monito), `SalidaCurso.kt` (`SalidaActiva`: mezcla reglas con `StateFlow`, disco y reloj),
`CarpetaSalida.kt` (`EstadoSalida`: pausas y tiempo, junto con su JSON), `MapaSalida.kt` (semáforo, y además escala y
colores), `Caminito.kt` (suavizado y encuadre), `ServicioSalida.kt` y `EscuchaListo.kt` (FusedLocation, 1 punto/s, alta
precisión; los dos convierten `Location` → `PuntoGps` por separado), `ContratoSalida.kt` (JSON del envío).
Servidor: `dashboard/metricas/salida.py` (`analizar`), llamado por `web/salidas.py` desde `POST /api/app/salida`.

Cómo decide hoy, en orden, cada punto que llega (`SalidaEnVivo.agregar`):
1. Precisión > 20 m (o sin precisión: se guarda como 999) → fuera. El servidor tolera hasta **30 m**: no coinciden.
2. Tiempo que no avanza → fuera.
3. Tiempo en movimiento: se suma el tramo contra el punto anterior de buena precisión si dura ≤ 15 s y va entre 0.5 y 12 m/s.
4. Distancia, contra el último punto que contó: fuera si va a > 12 m/s (salto), si está a < 5 m, o si contra el punto
   anterior va a < 0.5 m/s (parado). Si pasa, suma la línea recta (haversine, R = 6 371 000 m; el servidor usa 6 371 008.8).
5. Parciales: cada km se interpola entre los dos puntos que lo cruzan, con tiempo en movimiento. Vibra al cumplirlo.
6. Ritmo «ahora»: últimos 30 s de puntos que contaron (mínimo 10 s y 5 m); se oculta si no hubo punto en 10 s o si es más
   lento que 30:00/km. Promedio = distancia / tiempo en movimiento (mínimo 50 m y 10 s). Monito: corre bajo 9:00/km;
   quieto si no hubo punto en **6 s** (otro número distinto para lo mismo).
7. Pausa: el GPS se apaga, los puntos no se guardan y al seguir se corta el tramo (ni distancia ni tiempo cruzan la pausa).
   Recuperación (la app murió): del último punto a ahora cuenta como pausa; todo se reconstruye leyendo `puntos.csv`.
8. Semáforo: bueno ≤ 10 m y punto hace ≤ 3 s; débil ≤ 20 m y ≤ 10 s; si no, sin señal. En vivo la edad se mide con la hora
   de llegada; en «Listo» con la hora del punto.
9. Caminito: promedio móvil de 5 puntos (solo dibujo, cruza huecos y pausas); tramo punteado si entre dos puntos que
   contaron pasaron > 10 s; colores por ritmo relativos a la salida (percentiles 10–90, 12 niveles).
10. Servidor: recalcula todo con los puntos crudos y **sus** reglas (30 m, salto 12 m/s contra el último bueno, sin mínimo
    de 5 m, parado = < 0.5 m/s y solo se descuenta si dura > 10 s, tramo que cruza una pausa se prorratea). Ignora el
    bloque `celular` del envío. Sus números son los oficiales; sin red el resumen usa los del celular.

Lo que se ve raro o arbitrario:
- **Hueco de señal** (túnel 2 min): la app suma la distancia en línea recta pero **no** el tiempo (> 15 s) → ritmo
  promedio y ese parcial salen demasiado rápidos. El servidor suma las dos. Hoy app y servidor dan números distintos.
- **Parado con el GPS bailando**: el «parado» se mide punto contra punto (1 s); un baile de 3 m/s pasa como movimiento y
  suma metros y tiempo, en la app y en el servidor.
- Tolerancia 20 m (app) vs 30 m (servidor); 6 s vs 10 s para «ya no se mueve»; 10 s vs 15 s para «hueco»; dos radios de
  la Tierra; el punteado del caminito sale también tras detenerse en un semáforo (no hubo falla de señal).

## 2. Reglas del GPS (la propuesta)

Una salida es una función pura de: puntos crudos `{t, lat, lon, accuracy}` + pausas `[inicio, fin]`. En vivo, al
recuperar y en el servidor se corre **la misma** función sobre los mismos datos, así que dan lo mismo.

1. **Punto válido**: precisión conocida y ≤ `MAX_ACCURACY_M`; tiempo mayor que el del último válido; no está en pausa.
2. **Salto**: si contra el último punto que contó va a > `MAX_SPEED_MPS`, se ignora ese punto (el siguiente se compara
   otra vez contra el último que contó).
3. **¿Se mueve?** Se mide en una ventana, no punto contra punto: se mueve si en los últimos `MOVING_WINDOW_MS` se desplazó
   en línea recta al menos `MIN_MOVING_SPEED_MPS × ventana`. Esto quita el baile de parado y da un respiro natural de
   unos segundos en un alto (reemplaza el «> 10 s» del servidor).
4. **Distancia**: moviéndose, cuenta el punto que está a ≥ `MIN_STEP_M` del último que contó; suma la línea recta (haversine,
   `EARTH_RADIUS_M`). Tiempo en movimiento = la suma de los mismos tramos que sumaron distancia. Nunca uno sin el otro.
5. **Hueco de señal** (sin punto válido > `SIGNAL_GAP_MS`): al volver, el tramo cuenta (distancia recta **y** tiempo) si su
   velocidad está entre `MIN_MOVING_SPEED_MPS` y `MAX_SPEED_MPS`; si no, no cuenta nada. Se dibuja punteado. *Recomendado.*
6. **Pausa**: corta el tramo; nada cruza una pausa (ni en la app ni en el servidor, que deja de prorratear).
7. **Tiempo** (el reloj grande) = fin − inicio − pausas, con el reloj del celular. Recuperar = pausa del último punto a ahora.
8. **Parciales** cada `SPLIT_M` (o cada milla, plan de millas), interpolados con tiempo en movimiento.
9. **Ritmo ahora** = ventana de `PACE_WINDOW_MS` (mínimo `PACE_MIN_SPAN_MS` y `PACE_MIN_DIST_M`); se oculta si no se mueve
   (regla 3), sin punto en `STALE_MS` o más lento que `SLOWEST_PACE_S_KM`. Promedio = distancia / movimiento (mínimos abajo).
10. **Monito**: corre si el ritmo ahora < `RUN_PACE_S_KM`; quieto si no se mueve o sin punto en `STALE_MS` (el mismo número).
11. **Semáforo**: con el último punto (aunque no sea válido) y su edad = ahora − su `t`: bueno ≤ `GOOD_ACCURACY_M` y
    ≤ `GOOD_FIX_AGE_MS`; débil ≤ `MAX_ACCURACY_M` y ≤ `WEAK_FIX_AGE_MS`; si no, sin señal.
12. **Caminito**: tramos `moving` / `gap` (solo hueco de señal o pausa, no un alto); suavizado de `TRAIL_SMOOTH_POINTS` que
    no cruza tramos `gap`. Los colores por ritmo se quedan como están.
13. **Caminata o corrida** (solo servidor): corrida si ≥ `RUN_FRACTION` del movimiento, en ventanas de `RUN_WINDOW_S`, va
    más rápido que `RUN_PACE_S_KM`.

| Constante | Hoy Android | Hoy servidor | Propuesta |
|---|---|---|---|
| `MAX_ACCURACY_M` | 20 | 30 | **20** |
| `GOOD_ACCURACY_M` | 10 | – | 10 |
| `MAX_SPEED_MPS` | 12 | 12 | 12 |
| `MIN_MOVING_SPEED_MPS` | 0.5 (punto a punto) | 0.5 | 0.5 (en ventana) |
| `MOVING_WINDOW_MS` | – | (racha > 10 s) | **15 000** (aprobado 10 s; con 10 s el baile de `standstill_jitter` aún sumaba ~32 m, con 15 s ~0) |
| `MIN_STEP_M` | 5 | – | 5 |
| `SIGNAL_GAP_MS` | 15 000 tiempo / 10 000 dibujo | – | **10 000** |
| `STALE_MS` | 10 000 ritmo / 6 000 monito | – | **6 000** |
| `GOOD_FIX_AGE_MS` / `WEAK_FIX_AGE_MS` | 3 000 / 10 000 | – | igual |
| `PACE_WINDOW_MS` / `PACE_MIN_SPAN_MS` / `PACE_MIN_DIST_M` | 30 000 / 10 000 / 5 | – | igual |
| `SLOWEST_PACE_S_KM` | 1 800 | – | 1 800 |
| `RUN_PACE_S_KM` | 540 | 540 | 540 |
| `AVG_MIN_DIST_M` / `AVG_MIN_MOVING_MS` | 50 / 10 000 | – | igual |
| `SPLIT_M` | 1 000 | – | 1 000 (1 609.344 en millas) |
| `EARTH_RADIUS_M` | 6 371 000 | 6 371 008.8 | **6 371 008.8** |
| `TRAIL_SMOOTH_POINTS` | 5 | – | 5 |
| `RUN_FRACTION` / `RUN_WINDOW_S` | – | 0.20 / 30 | igual |

## 3. Arquitectura

- Núcleo puro **`OutingEngine`**, sin imports de plataforma (ni `android.*`, ni `org.json`, ni `java.io`; en Swift solo
  `Foundation`), con los mismos archivos, tipos y funciones en los dos lados:
  - Kotlin: `apps/android/app/src/main/java/com/ahilallevas/app/outing/`; Swift: `apps/ios/AhiCore/Sources/AhiCore/Outing/`.
  - `OutingRules` (las constantes de la tabla), `Geo` (`distanceM`), `Fix(tMs, lat, lon, accuracyM, altM?)`,
    `OutingEngine`: `add(fix)`, `pause(tMs)`, `resume(tMs)`, `snapshot(nowMs) -> OutingSnapshot`, y
    `OutingEngine.replay(fixes, pauses)` (recuperar y resumen sin red).
  - `OutingSnapshot`: `distanceM`, `movingMs`, `elapsedMs`, `isMoving`, `currentPaceSKm?`, `avgPaceSKm?`, `splits`,
    `lastSplit?`, `gait` (still/walk/run), `gpsStatus` (good/weak/none), `trail: [TrailSegment(kind: moving|gap, fixes)]`.
- Adaptadores delgados por plataforma (lo único distinto):
  - Android: `FixSource` (FusedLocation → `Fix`, una sola conversión para el servicio y «Listo»), `SalidaActiva` solo
    guarda en disco, llama al motor y publica el `StateFlow`; Compose solo pinta el `OutingSnapshot`.
  - iOS: `CLLocationManager` (`activityType = .fitness`, sin `distanceFilter`, fondo) → `Fix`; `horizontalAccuracy < 0`
    = sin precisión.
- Se quedan fuera del motor (son dibujo, no GPS): pose del monito, escala, encuadre y zoom del caminito, formatos de texto.
- Servidor: `dashboard/metricas/salida.py` aplica las mismas reglas 1–8 y 13 con las mismas constantes (ver decisión 1).

## 4. Paridad: mismos datos de prueba en los dos lados

- `apps/shared/gps_rules.json`: la tabla de constantes (fuente única). `scripts/gps_rules.py` genera `OutingRules.kt`,
  `OutingRules.swift` y `dashboard/metricas/salida_reglas.py` (como `scripts/tokens.py`); no se editan a mano.
- `apps/shared/gps_fixtures/*.json`: `{description, events: [{fix}|{pause}|{resume}], now_ms, expected: {distance_m,
  moving_ms, elapsed_ms, splits_ms, avg_pace_s_km, current_pace_s_km, gps_status, trail_kinds}}` con tolerancia (±1 m, ±1 s).
  Casos: `walk_city` (1.3 km, real-ish), `run_splits` (3 km), `standstill_jitter`, `tunnel_gap` (90 s sin señal),
  `bad_accuracy_burst`, `jump_outlier`, `pause_resume`, `recovery` (proceso muerto), `traffic_light_stop` (alto de 40 s).
  Se generan con `scripts/gps_fixtures.py` (determinista, ruido con semilla fija).
- Corredores: `OutingFixturesTest.kt` (JVM, lee `../../shared/gps_fixtures`), `OutingFixturesTests.swift` (`swift test`,
  ruta desde `#filePath`) y `tests/test_gps_fixtures.py` (servidor).
- Guardia `tests/test_gps_paridad.py` (corre en CI): las tres copias de las reglas están al día con el JSON; los dos
  corredores (Kotlin y Swift) nombran cada fixture; ningún archivo de `outing/` importa algo de plataforma; los nombres
  públicos de `OutingEngine.kt` y `OutingEngine.swift` coinciden (se leen los dos archivos).

## 5. Decisiones (Pedro aprobó las cinco recomendaciones el 2026-12-18; también: punteado solo cuando faltó señal, no tras una parada)

1. **¿El servidor sigue exactamente las mismas reglas?** Recomiendo **sí**: lo que ves en el celular es lo que se guarda.
   Lo ya guardado no se recalcula; solo cambian las salidas nuevas.
2. **Hueco de señal**: recomiendo regla 5 (cuenta distancia recta y tiempo si la velocidad es creíble; punteado en el dibujo).
3. **Tolerancia de precisión**: recomiendo 20 m en todos lados (30 m deja entrar puntos que se ven como zigzag en la ciudad).
4. **«¿Se mueve?» en ventana de 10 s** (regla 3) en vez de punto contra punto y de la racha de 10 s del servidor. Recomiendo sí.
5. **Un solo `STALE_MS` = 6 s** para ritmo y monito. Recomiendo sí.

## 6. Fases (un commit cada una, con pruebas; las de Android no cambian nada visible hasta G5)

| Fase | Qué | Revisión |
|---|---|---|
| G1 Fixtures | `gps_fixtures.py`, los 9 fixtures; `expected` grabado del Android **de hoy** (corredor sobre `SalidaActiva`) | Kotlin tests verdes; los `expected` se leen y tienen sentido |
| G2 Motor Android | `outing/` con `OutingRules`, `Geo`, `Fix`, `OutingEngine`, `OutingSnapshot`; `SalidaActiva`, servicio, recuperación y resumen lo usan; borra `SalidaEnVivo`/`MarcadorKm`/`Ritmos`/`Marchas`/`senal` viejos (pruebas pasan a `OutingEngineTest`) | mismos fixtures sin tocar `expected`; `assembleDebug` |
| G3 Adaptador Android | `FixSource` único (servicio + «Listo»); semáforo con la hora del punto; pose, escala y formatos fuera del motor | Kotlin tests; emulador: km y tiempo crecen con GPS falso |
| G4 Reglas generadas y del servidor | `gps_rules.json` (con `version`), `scripts/gps_rules.py`, `OutingRules.kt` generado (defaults), `test_gps_paridad.py`; `GET /api/app/gps` sirve los números (ver §7) | pytest + Kotlin |
| G5 Reglas nuevas | lo que Pedro apruebe de §5 (2–5), una regla por commit; cada uno cambia los `expected` que toca y nada más | Kotlin tests; diff de `expected` revisado |
| G6 Servidor | `salida.py` con las reglas y `salida_reglas.py` generado; `test_gps_fixtures.py`; el `celular` del envío ≈ el del servidor | pytest completo; deploy |
| G7 Swift (= I5) | `AhiCore/Outing/` línea por línea, `OutingRules.swift` generado, `OutingFixturesTests.swift` | `swift test`, `test_gps_paridad.py` |
| G8 Adaptador iOS (en I7) | CoreLocation → `Fix`, fondo, pausa apaga el GPS | XCUITest + `simctl location` (km y tiempo crecen; pausa los congela) |

## 7. Números desde el servidor (idea de Pedro, aprobada 2026-12-18)

Las **reglas** (la lógica) van compiladas en las apps; los **números** de la tabla de §2 los sirve el servidor, así se
afinan sin publicar app nueva.
- Fuente única: `gps_rules.json` del repo (cambiar = commit + deploy; las pruebas de fixtures lo validan). Lleva `version`.
- `GET /api/app/gps` -> `{version, rules: {...}}`. La app lo pide al abrir, lo guarda y, sin red o con error, usa lo
  guardado o los defaults compilados (el mismo json). Una salida congela los números al empezar (no cambian a medias).
- Rangos: cada número trae `min`/`max` en el json; servidor y apps ignoran un valor fuera de rango y usan el default.
- La salida que se sube lleva `rules_version`; el servidor recalcula con esa versión (guarda las viejas) para dar lo
  mismo que vio el celular.
- Fijos (no se sirven): `EARTH_RADIUS_M` y `SPLIT_M` (definición de km/milla). Todo lo demás de la tabla se sirve.
- Entra a CONTRATO_APP §3 y a iOS igual.
