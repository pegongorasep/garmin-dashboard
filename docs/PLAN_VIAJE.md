# Plan: Tu viaje (mapa personal y de grupo)

Estado: aprobado por Pedro el 2026-11-29. Boceto: artifact `EbDpb4ksGEJqsVgi6x9B4n` (sus sellos de viajero y su página «En grupo» ya NO aplican).
Regla de fondo: módulos aislados; se puede quitar sin tocar lo demás. Un commit por fase.

## Decisiones
- **Personal.** No empieza solo: tarjeta «Empieza tu viaje» en Hoy (se puede cerrar; sigue en Progreso), se elige Yucatán u Holanda y una ruta corta para empezar. Desde cero: cuentan las actividades del día en que empieza en adelante. Es privado (ni coach ni grupo).
- **Qué suma:** correr (calle, pista, sendero, caminadora, correr y caminar) y caminar (caminata y senderismo), de Garmin o a mano. Nunca los pasos del día. Solo distancia; nunca GPS.
- Lo que sobra al llegar pasa a la siguiente ruta. Cambiar de ruta guarda el avance de la anterior. Borrar una corrida baja los km, nunca quita un sello.
- **Grupo.** Suman los km de todos los que comparten (no pausados) desde que empieza o desde que entran. La misma corrida cuenta en el viaje personal y en el del grupo. Cada quien es un tramo de color, en orden alfabético, con sus km y su %, sin ranking.
- Solo quien tiene rol `admin` del grupo inicia o cambia la ruta. Al llegar no empieza otra: hasta que inicie la siguiente, los km no suman.
- Quien sale o pausa: sus km se quedan en gris y sin nombre; si vuelve, recupera su color y suma desde ese día.
- **Sellos:** al llegar, uno a cada quien que aportó 1 km o más, incluido quien ya salió. Se conservan para siempre (aunque salga, se borre el grupo o la corrida). Los de grupo van en las mismas páginas del pasaporte, con un distintivo y el nombre del grupo. Una ruta repetida no duplica el sello. Sin sellos de viajero.
- **Dónde:** tercer segmento de Progreso (Corridas · Cuerpo · Tu viaje, `#progreso/viaje`), línea delgada en Hoy y tarjeta en la página del grupo (`#juntos/<id>/viaje`). Sin pestaña nueva abajo. El JS del mapa y sus datos se piden solo al abrirlo.
- Rutas como datos por país (`viaje/<pais>.yaml`): lugares, coordenadas, km acumulados, dibujo, dato. Agregar una ruta = editar ese archivo. Se verifican las distancias antes de publicar.

| | Personales | De grupo |
|---|---|---|
| Yucatán (desde Mérida) | Progreso 35, Izamal 70, Chichén Itzá 120, Campeche 250, Cancún 310 | Cancún 310, Bacalar 390, Vuelta a la península 1300 |
| Holanda (desde La Haya) | Keukenhof 32, Kinderdijk 47, Ámsterdam 67, Giethoorn 165, Maastricht 225 | Maastricht 225, Groninga 240, Vuelta a Holanda 825 |

La ruta recomendada sale del ritmo semanal (de la persona o del grupo): la que tomaría cerca de 6 semanas. El grupo puede elegir también una ruta personal.

## Datos
- `viajes`: id, `usuario_id` o `grupo_id` (uno de los dos, único), `pais`, `ruta` actual (vacía al llegar), `desde`, `creado`.
- `viaje_tramos`: viaje, ruta, `usuario_id` (nulo si borró su cuenta), `desde` (fecha), `descuento_km`, `km_fijo` (nulo mientras sigue sumando), `cerrado`. Km de un tramo = `km_fijo`, o la suma de actividades con fecha ≥ `desde` menos `descuento_km`, nunca menos de 0.
  - Cambiar de ruta, llegar, salir o pausar cierra el tramo (fija sus km); volver abre otro.
  - Personal: el tramo siguiente usa el mismo `desde` y `descuento_km` = lo ya gastado; así pasa lo que sobra y no se pierde una corrida que Garmin mandó tarde.
  - Grupo tras llegar, o al volver de una pausa: `desde` = ese día y `descuento_km` = lo ya hecho ese día.
- `sellos`: usuario, ruta, `clave` (`p` o `g<id>`), `grupo_nombre`, `fecha`; único por (usuario, ruta, clave). Sin llave foránea al grupo.
- La llegada se detecta al abrir: se recorren las actividades por fecha y cuenta la que cruza la meta; esa es la fecha del sello y ahí se fijan los km de todos. Idempotente aunque dos personas abran a la vez.
- Km por SQL sobre `datos_garmin` (tipo `actividad`, campos JSON) y `actividades_manuales`; nunca calcula el `data.json` de nadie. Nunca salen fechas ni actividades de otra persona: solo km por persona.
- Descarga de datos, borrado de cuenta, borrado de grupo y cuentas de prueba incluidos.

## Fases
- **V1. Base.** `viaje/yucatan.yaml` y lector; `dashboard/viaje.py` (puro: avance, llegada, reparto, recomendada); tablas y migración; `web/viaje_km.py` (km por SQL). Pruebas.
- **V2. Mapa personal.** `web/viaje.py`: `GET /api/viaje`, `POST /api/viaje/elegir`, `POST /api/viaje/ocultar`. `site/viaje.js` y `viaje.css` (cargados al abrir), tercer segmento. Respeta altura fija, tema oscuro y movimiento reducido.
- **V3. Pasaporte** en la misma vista (portada, una hoja por país) y celebración al llegar (una vez por teléfono).
- **V4. Hoy.** `ui.viaje` (fuera de la caché, solo para la propia persona): invitar, en camino o llegaste. La invitación solo sale cuando no hay otra (primeros pasos, notificaciones).
- **V5. Grupo.** `web/viaje_grupo.py`: ver, iniciar y cambiar (solo admin); ganchos en salir, pausar, quitar, borrar grupo y borrar cuenta; tarjeta en el grupo, mapa por tramos, sellos con distintivo.
- **V6. Holanda.** `viaje/holanda.yaml` y sus dibujos, textos en inglés repasados. Distancias verificadas por carretera desde La Haya (2026-11-29): Kinderdijk 45 -> 47 (fuentes 47-52) y Groninga 270 -> 240 (fuentes 230-236, con paradas por Utrecht y Zwolle); las demás cuadran (Keukenhof 29-35, Ámsterdam 60-65, Giethoorn 168, Maastricht 225-235); la vuelta (825) suma tramos verificados. Id de la vuelta: `vuelta_holanda` (para no chocar con `vuelta` de Yucatán).
