# Tu viaje de grupo en Hoy (GH1–GH2)

Estado: aprobado por Pedro el 2026-11-30.

## Qué se ve

- En Hoy, debajo de la tarjeta de tu viaje personal (si la hay), **una tarjeta por cada grupo** con viaje en curso o recién llegado.
  Es la misma tarjeta (`VIAJE_HOY`): camino en línea, dibujos de las ciudades, «Faltan N km para X», «N de M km», corre y festeja con km
  nuevos desde lo último visto en este teléfono. Los km son los del grupo (suma de todos).
- Título: «{grupo}: viaje a {ruta}» (regreso: «{grupo}: regreso a {ruta}»; al llegar: «{grupo}: ¡llegaron a {ruta}!»).
- **Cabecitas: máximo 3**: la tuya al frente (aunque lleves 0 km) y las dos personas que más km han aportado en esta vuelta (≥ 1 km;
  si no hay, salen menos). Sin «+N». Foto o color con aro del color de su tramo, como en el mapa del grupo. Corren juntas (pelotón).
- Tocarla abre `#juntos/<id>/viaje`.
- No sale: sin viaje, sin ruta (abandonado), grupo en pausa para ti, en el sitio del coach. «¡Llegaron!» se quita solo 3 días después
  de la fecha de la última llegada del grupo (`viajes.llegada`, migración 0035; aunque la persona administradora no haya elegido otra ruta).
- **Arreglo de paso:** armar la tarjeta revisa la llegada del grupo (`_revisar`, idempotente), así los sellos salen al abrir Hoy y no
  hasta que alguien abre el mapa del grupo.

## Datos (`data.json` › `ui.viajes_grupo`)

Lista (solo en el `/data.json` propio, fuera de la caché, junto a `ui.viaje`; nunca tumba el data.json: un grupo que truena se omite y
se registra). Cada elemento, lista blanca exacta y sin fechas:

- `en_camino`: {estado, grupo_id, grupo, ruta_id, ruta, sentido, km, total, lugares[{nombre, km, dibujo}], corredores[{foto, color}],
  pct, falta {lugar, km}}
- `llego`: lo mismo sin `pct` ni `falta`, con km = total.

`grupo` = nombre del grupo (ya lo ven los miembros). `foto` = `/perfil/foto/<id>` o null, solo de quien sigue en el grupo sin pausar.
`color` 1–12 (el de `_personas`). En el regreso, `ruta` = a dónde se regresa y `lugares` en ese orden (igual que `ui.viaje`).

## Fases

- **GH1. Python.** `viaje_grupo.para_hoy(db, usuario, hoy, idioma) -> list` (reusa `_Datos`, `_revisar`, `_lugares`, `_de_la_ruta`,
  `_personas`/`v.peloton` con máximo 3 y en_mapa 3, `_lado`/`v.al_reves`); `calculo.calcular(..., viaje=True)` la agrega como
  `ui.viajes_grupo` (solo si no está vacía); `validar.py` la revisa; pruebas (en camino, regreso, llegó hace ≤3 / >3 días, pausa,
  abandonado, sin viaje, ≤3 corredores con la propia al frente, la llegada se detecta desde Hoy, privacidad).
- **GH2. Sitio.** `viaje_hoy.js` acepta `v.corredores` (pelotón con `CORREDOR.peloton`, ORILLA/CHOCA según cuántos) y la llave
  `viaje-hoy-<cuenta>-g<id>-<ruta>[-regreso]`; `app.js` `tarjetasViajeGrupo()` tras `tarjetaViajeHoy()` en las dos versiones de Hoy;
  textos es/en; `sw.js` VERSION +1; AGENTS.md.
