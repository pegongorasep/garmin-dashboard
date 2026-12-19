# Plan: kilómetros o millas (PLAN_UNIDADES)

Objetivo: que una persona de EE. UU. vea todo en millas sin que nada cambie para quien usa km.
Solo **distancia y ritmo** (mi, min/mi). Peso, InBody, FC, minutos y metros de natación se quedan igual.

## 1. Decisiones ya tomadas (Pedro)

- Ajuste por cuenta «Unidades: km / millas» en Ajustes, junto al idioma; se pone solo al crear la cuenta y se puede cambiar.
- Python decide; el JS solo pinta. Las apps nativas siguen a la web igual que con el idioma (función nueva del puente).
- Alcance: salida (pantalla y notificación), Hoy, sesiones del plan, semanas, gráficas de Progreso, grupos/feed/chat,
  Tu viaje, avisos push, salidas del coach (MCP) y correos.

## 2. Dónde se convierte (recomendación)

- **Todo se guarda en métrico**: base (`distancia_m`, `km`), paquete del tubo, rutas de `viaje/*.yaml` y los **números** de `data.json`
  (`km`, `ritmo_s` = s/km). Nunca se guarda nada en millas; cambiar de unidad no toca datos.
- `data.json` lleva `ui.distancia = "km" | "mi"` (no `ui.unidad`: ese nombre ya lo usa el selector min/km de las gráficas en `vista_comun.js`).
- **Python** convierte y pone la unidad en todo texto que arma (motor, avisos, viaje, grupos). Un solo módulo puro:
  `dashboard/unidades.py` con `MI_M = 1609.344`, `label(u)` («km»/«mi»), `distance(km, u, dec)`, `pace(s_per_km, u)`,
  `to_meters(valor, u)` (formularios) y `unit_from_locale(accept_language)`.
- **JS**: un solo ayudante en `site/base.js` (`U.dist(km, dec)`, `U.pace(s_per_km)`, `U.label()`, `U.paceLabel()`) que lee
  `ui.distancia`; ninguna otra línea de `site/*.js` escribe «km» ni divide entre 1.609.
- i18n: los textos con «{km} km» pasan a «{d} {u}» (o «{r} /{u}» para ritmo), con `u` = `u.km`/`u.mi` del catálogo.
- **Nombres de carrera se quedan**: «5 km», «10K», «21K», «Medio maratón», «Prueba · 5 km», «mejor 1 km/5 km» son nombres,
  no medidas (el ritmo dentro de ellos sí sale en la unidad de la persona). Las lecturas de `aprende/` no se tocan (citan estudios).

## 3. Lista de lugares (encuesta del código)

- **Motor (`dashboard/`)**: `semanal.py`, `construir/semanas.py` (Tu semana, `sitio.km.txt`), `construir/actividades.py`
  (detalle: `km`, `ritmo_s`, `ritmo_unidad`, `ritmos_km`), `construir/progreso.py`, `metricas/carreras.py` (`km_mas_rapido_s`,
  ritmos por km), `metricas/corridas.py` (`ritmos_por_km`), `celebraciones.py`, `cuenta_regresiva.py`, `plan_i18n.py`, `viaje.py`, `vestuario.py`.
- **Web**: `avisos.py` (`notif.corrida_km_x`, `notif.domingo_km_x`, `notif.grupo_*_x`), `grupos_resumen.py`, `grupos.py` (`grupos.cada.km`),
  `feed.py`, `persona.py`, `chat.py`, `viaje*.py` (`viaje.resumen`, `fila`, `sobrante`, `sello_*`), `manual.py` (formulario),
  `plan_web.py`/`plan_nuevo.py` (distancia de carrera y km estimados), `actividad_web.py` + `plantillas/actividad_form.html`,
  `caminata.html`, `plan.html`, `plan_nuevo.html`, `mcp_servidor.py`.
- **Sitio**: `app.js` (récord, Tu semana, tiles `unidad: "km"`, `sitio.viaje.hoy_km`), `vista_progreso.js` (`/km` fijo en carreras,
  gráficas de km y ritmo), `vista_semanas.js` (tiles, `/km`, «por km»), `vista_feed.js`, `vista_grupo.js` (`sitio.km_n`),
  `vista_comun.js` (selector min/km: el botón dice «mi»), `componentes.js`, `viaje*.js`, `escenas.js`, `celebra_hoy.js`.
  `catalogo.js` (/diseno) queda fuera: son datos de muestra.
- **i18n**: ~117 claves con «km» en `es.yaml`/`en.yaml`; cada una se clasifica en medida (cambia) o nombre (se queda).
- **Android**: `SalidaEnVivo.kt` (ya tiene `DistanceUnit`), `SalidaActivity.kt` (hoy `DistanceUnit.KM` fijo), `FranjaSalida.km()`,
  notificación, resumen y parciales. **iOS**: `AhiCore` (`LiveOuting`, `Splits`, formateador) aún por hacer.
- **Correos**: hoy ningún correo lleva distancias (solo códigos y avisos de formato); queda la regla para los que vengan.

## 4. Puntos finos

- **Cómo se elige al crear la cuenta**: columna `usuarios.unidades` (nula = km). Se fija en el primer paso del onboarding con la
  región de `Accept-Language` (el WebView de la app manda la del teléfono, así que no hace falta cambiar el login nativo).
  Millas: `US`, `LR`, `MM` (y `GB`, ver decisión 2). Sin región («en» a secas) = km. Cuentas existentes: km.
- **Caché del `data.json`**: la unidad entra en la llave, igual que el idioma; quien mira es quien decide (como el idioma hoy).
- **Parciales por milla**: Python los calcula de la `serie` con `ritmos_por(puntos, tramo_m)` (generaliza `ritmos_por_km`). Sin `serie` (manuales, viejas): se muestran los parciales por km de Garmin, tal cual (decisión de Pedro, 2026-12-18).
  Si solo hay `ritmos_km` de Garmin sin serie, en millas no se muestran (mejor nada que mezclar).
- **Formularios**: actividad a mano pide distancia en la unidad de la persona («mi») y guarda metros (`to_meters`); al editar
  muestra el valor convertido. Natación sigue en metros. Crear plan: la carrera se elige por nombre (5K/10K/21K/42K), sin cambio;
  «agregar carrera» con distancia libre la pide en su unidad. El MCP sigue recibiendo `distancia_km` (contrato estable).
- **Coach (MCP)**: los números siguen en km (los nombres de campo lo dicen); `resumen_hoy` y `ver_ajustes` agregan
  `unidades_persona: "mi"` y las instrucciones del servidor piden hablarle en esa unidad.
- **Tu viaje**: ver decisión 1.
- **Pedro local**: `config.yaml` acepta `unidades: km|mi` con default `km` en `dashboard/defaults.yaml` (receta de clave nueva).

## 5. Fases (un commit por fase; Sonnet ejecuta, Opus revisa y publica)

| Fase | Qué | Pruebas |
|---|---|---|
| U1 Núcleo | `dashboard/unidades.py`; `unidades` en `defaults.yaml`/`normalizar_config`; `ui.distancia` en `data.json` | `tests/test_unidades.py` (conversiones, redondeo, `unit_from_locale`), `test_ajustes.py` sin la clave |
| U2 Cuenta y Ajustes | migración `0055_unidades` (nullable); se fija en el onboarding por región; selector en Ajustes (`POST /unidades`, CSRF); `calculo.config_de` la pasa; llave de caché; descarga de cuenta | `tests/test_unidades_web.py` (en-US → mi, es-MX → km, «en» → km, cambiar en Ajustes, caché distinta) |
| U3 Ayudante JS | `U.*` en `base.js`; Hoy, semanas, progreso, plan, selector min/mi, tiles y gráficas; cuenta `.test` en millas en `cuentas_prueba`; sube `VERSION` | `tests/test_unidades_js.py` (**guardia**: grep de `site/*.js` sin «km», «/km» ni `1.609` en cadenas fuera de `base.js`; lista corta de excepciones con comentario `// unidades: ok`), `test_pantallas_node.py` con la cuenta en millas |
| U4 Textos del motor | claves i18n `{d} {u}`; motor, Tu semana, celebraciones, cuenta regresiva, carreras (milla más rápida), parciales por milla | `tests/test_unidades_textos.py` (**guardia i18n**: valor con «km» solo si está en la lista de nombres de carrera), `data.json` de la cuenta en millas sin «km» en textos |
| U5 Tu viaje | totales, filas, sobrante, sellos, pasaporte, grupo y escenas por el ayudante; rutas siguen en km en YAML | `tests/test_unidades_viaje.py` (misma ruta: 800 km ↔ 497 mi, avance igual en %) |
| U6 Social, avisos y coach | grupos, feed, perfil, tarjetas del chat (cada quien ve su unidad); push por destinatario; MCP `unidades_persona` | `tests/test_unidades_avisos.py` (mismo evento: un aviso en km y otro en mi), prueba MCP |
| U7 Formularios | actividad a mano, editar, agregar carrera: entra en su unidad, se guarda en metros | `tests/test_unidades_formularios.py` (3.1 mi → 4989 m; ida y vuelta sin perder) |
| U8 Android | `AhiApp.unidad("km"\|"mi")` en `PuenteJs.kt`, guardada en preferencias; `SalidaActivity`, franja, notificación, resumen y parciales la usan; el JS la manda tras cargar `data.json` como el idioma; fila nueva en CONTRATO_APP §2 | `SalidaEnVivoTest`/`FranjaSalidaTest` en mi; guardia Kotlin (sin «km» fuera del formateador) |
| U9 iOS | agregar a PLAN_IOS: `unidad` como 5.ª función del puente (I2/I4) y `DistanceUnit` en `AhiCore` (I5), con los mismos casos que los `*Test.kt` | `swift test` con los casos de Android |

Orden: U1 → U2 → U3 dan ya un sitio usable en millas; U4–U7 completan; U8 cuando la salida esté estable; U9 se suma a las fases de iOS.

## 6. Decisiones para Pedro (con recomendación)

1. **Tu viaje en millas: sí** (recomendado). Lo que corres hace avanzar el viaje; si Hoy dice «3.1 mi» y el viaje «5 km»,
   confunde. La ruta sigue medida en km de geografía real; solo se muestra convertida y redondeada a millas enteras en los totales.
2. **Reino Unido**: recomiendo **km** por defecto (muchos corredores ingleses entrenan en km; las carreras son 5K/10K) y
   millas solo para `US`, `LR`, `MM`. Se cambia en Ajustes si alguien prefiere.
3. **Parciales sin serie**: decidido: se muestran por km (Pedro, 2026-12-18). Tu viaje en millas y Reino Unido en km: aprobados.
