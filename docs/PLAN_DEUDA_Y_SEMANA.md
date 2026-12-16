# Plan: deuda técnica, resultado de carrera y «Tu semana» (2026-12-15)

Acordado con Pedro el 2026-12-15. Las pruebas pendientes en el teléfono no entran aquí: siguen pendientes.

## Deuda técnica

**D1 · Errores de los teléfonos al log.** `site/errores.js` (cargado justo después de `pronto.js`) escucha `error` y
`unhandledrejection`, solo de nuestros scripts (`location.origin`), una vez por error y por carga de página, máximo 5 por
página, y los manda con `navigator.sendBeacon` a `POST /api/error`. La web escribe UN renglón en Cloud Logging con
`registro.py` (evento `js`): `usuario` (id interno, o nada sin sesión), `version` (sw), `archivo` (nombre de un archivo de
`ESTATICOS_SITE`, si no «otro»), `linea`, `columna`, `pantalla` (primer tramo del hash: hoy, plan, progreso, juntos,
monito…, lista blanca) y `mensaje` (recortado a 160, dígitos vueltos N, solo caracteres seguros). Lista blanca con `fullmatch`,
como el tubo; sin CSRF (es un beacon) pero con tope por remitente (30 por minuto) y cuerpo máximo 2 KB; nunca lanza.
Consulta: `gcloud logging read 'jsonPayload.tubo.evento="js"'`.

**D2 · Los `except Exception` dejan rastro.** Los ~65 que hoy se tragan el error dejan un renglón de log con el lugar y
el tipo de error (nunca el mensaje ni datos). Sin cambiar comportamiento.

**D3 · AGENTS.md a dieta y docs archivados.** AGENTS.md (74 KB) baja a ≈ 20 KB: queda el mapa (una línea por módulo),
recetas, invariantes y cómo probar. El detalle pasa a `docs/DETALLE_MODULOS.md` (se lee solo cuando hace falta). Los
`PLAN_*`/`REQUISITOS_*` ya publicados se mueven a `docs/historial/`; `docs/README.md` dice qué está vigente.

**D4 · Pruebas que pintan cada pantalla.** Con el `data.json` de varias cuentas de prueba (con plan, sin plan, con viaje,
en grupo, modo sencillo, con carrera reciente) se pinta en node cada vista (Hoy, Plan, Progreso, Viaje, Grupo, sencillo)
y se exige que no truene. Generaliza la prueba de bfd44d5.

**D5 · Un solo motor de viaje.** `viaje_estado.py` (personal) y `viaje_grupo.py` repiten km por ruta y sentido, llegada,
regreso y sellos. Primero un análisis corto de lo repetido; luego se extrae a un módulo común en pasos chicos, sin
cambiar lo que se ve (las pruebas actuales pasan sin tocarlas).

## Lo nuevo

**F1 · Resultado de la carrera en Hoy (3 días).** Python arma `hoy.resultado_carrera` si hubo carrera hoy, ayer o
anteayer (la más nueva): km, tiempo, ritmo, km más rápido, FC promedio, `mejor` (si es su mejor tiempo en esa distancia,
±10 %) y la comparación con la anterior parecida (la de `comparar_carrera`). Tarjeta en Hoy debajo de la celebración, con
«Ver detalle ›» a `#progreso?carrera`. Sin «¿y ahora?»: el foco es el plan, no la carrera.

**F2 · «Tu semana».** Python arma `hoy.tu_semana` el domingo (la semana en curso) y el lunes (la que acaba de terminar):
sesiones hechas de cuántas, km, minutos, lo mejor de la semana (un récord, la más larga o la racha) y los km que avanzó en
Tu viaje (personal). La tarjeta sale el domingo desde las 18:00 de la persona y todo el lunes, y ese lunes reemplaza a
la de «semana pasada» (que sigue igual los demás días). Push el domingo a las 19:00 hora de la persona (tipo `domingo`,
con interruptor en `/notificaciones`, clave `domingo:<lunes>`): «Tu semana: 3 de 4 sesiones · 21 km · 18 km más rumbo a
Lugo». Siempre en positivo; sin regañar. Cron cada hora el domingo y lunes UTC; solo manda a quien tiene las 19 h o más
del domingo local y no lo ha recibido.

## Orden

D1 → D2 → (publicar) → D3 → D4 → F1 → F2a (tarjeta) → F2b (push) → (publicar) → D5 análisis → D5 pasos → (publicar).
