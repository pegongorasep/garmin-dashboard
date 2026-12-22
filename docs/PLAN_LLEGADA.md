# Plan: festejo de llegada (viaje personal y de grupo, igual en los dos)

Estado: **acordado con Pedro (2026-12-21); L1, L2 y L3 hechas (commits locales), falta L4 (revisión y deploy).**

## Qué ve la persona

1. **Minimapa**: al llegar, el monito corre hasta la meta (como hoy en grupo). En tu viaje personal, mientras haya una
   llegada sin festejar, el minimapa va **arriba** del monito grande en Viajes, para verlo sin bajar.
2. **Tarjeta «¡Llegaste a <ruta>!»** arriba de todo en Viajes (la misma tarjeta de «¡Ganaste!» de los objetos nuevos,
   `site/celebra_hoy.js` + `celebraciones.js`): el monito festeja, se ve **el sello** ganado y, si con esa llegada ganaste algo
   (baile, cosa, mascota), sale en la misma tarjeta. Se queda hasta cerrarla.
3. **Repetir también festeja**: si ya tenías el sello, dice «¡Ganaste otra vez el sello de <ruta>! ×N» (N = veces; el
   número ya lo calcula `web/viaje._veces`). Mismo festejo.
4. **Cada cosa ganada tiene su botón «Ver»** que lleva a donde está: sello → pasaporte (`#viaje/mio/pasaporte`, o el del
   grupo), objeto/baile/mascota → Mi monito de su zona (`#monito/<zona>`). Con varias cosas, un botón por fila.
5. Igual en personal y grupo; en grupo cada quien ve la suya (también quien entró a medio viaje).

## Reglas

- **Python decide** qué llegada es nueva; el JS solo pinta y recuerda lo visto en el teléfono.
- La identidad de una llegada es **por llegada, no por ruta**: id estable = `<p|g<grupo_id>>-<ruta_id>-<sentido>-<veces>`
  (veces = idas o regresos de ese sello tras esa llegada). Así repetir genera un id nuevo; ver una no tapa la otra.
- Llegada «nueva» = sello cuya última llegada fue en los últimos 7 días (igual que `paso.nuevo`). Lo visto se guarda en
  `celebrado-<llave>.viajes` (como las cosas). Teléfono nuevo: sale solo lo de los últimos 7 días.
- Nada nuevo en la base si se puede: la fecha de la última llegada ya está en `Sello` (verificar; si no está, migración
  nullable `ultima_llegada`).
- Altura fija: la tarjeta entra y sale como la de «¡Ganaste!»; la ranura del minimapa mide lo mismo arriba o abajo.
- Nunca dos tarjetas de festejo a la vez: llegada + cosas nuevas del mismo día van en **una** tarjeta (llegada primero).
- Bug viejo que se arregla de paso: `site/viaje_hoy.js` y `llegadaPendiente` (`site/viaje_pasaporte.js`) recuerdan lo visto
  **por ruta**; con el id por llegada, repetir una ruta vuelve a animar el minimapa y la escena del pasaporte.

## Fases (un commit por fase; Sonnet ejecuta, Opus revisa; prueba que falle primero; código en inglés)

**L1. Python: llegadas nuevas.** ✅ En `ui.viaje` y en cada `ui.viajes_grupo[i]`: `llegada = {id, ruta, ruta_id, sentido,
veces, fecha, sello: <lo mismo que pinta VIAJE.sello>, href_pasaporte, premios: [{clave, titulo, href}]}` o ausente.
Premios = los `Premio` de esa zona con fecha = día de la llegada. Pruebas: primera llegada, repetida (veces 2, id distinto),
de grupo con alguien que entró a medias, sin llegada en 7 días → ausente, privacidad (`dashboard/validar.py`).

**L2. Minimapa con id por llegada.** ✅ `viaje_hoy.js`: la llave de lo visto incluye el id de la llegada cuando la hay, así
repetir anima de nuevo; en Viajes, tu viaje personal con `llegada` sin ver pone el minimapa arriba del monito. Pasaporte:
`llegadaPendiente` usa el mismo id. Pruebas en `tests/test_pantallas_node.py`.

**L3. Tarjeta «¡Llegaste!».** ✅ `celebra_hoy.contenidoViajes` recibe también las llegadas: título «¡Llegaste a <ruta>!» o
«¡Ganaste otra vez el sello de <ruta>! ×N», el sello dibujado, filas de premios; cada fila con su botón «Ver» (sello →
pasaporte, cosa/baile/mascota → Mi monito). Las filas de cosas que ya existen ganan también su botón. i18n es/en,
`site/i18n` regenerado, `VERSION` de `site/sw.js`, muestra en `/diseno` (`site/catalogo.js`). Pruebas node.

**L4. Revisión y deploy.** Suite completa con `set -o pipefail`, push, `web.yml`, y anotar en `docs/DETALLE_MODULOS.md`.

## Cómo quedó (L1–L3)

- La fecha de la llegada no estaba (`Sello.fecha` es la primera): migración 0073 con `sellos.ultima` y `sellos.ultimo_sentido` (nullable; filas viejas usan `fecha` e «ida»).
- `llegada` no lleva `fecha` (el `data.json` no lleva fechas): Python ya decidió que es de los últimos 7 días.
- Premios de la llegada: los del día de la llegada o el siguiente (la revisión puede correr al sincronizar).
- Sin `liga` general en la tarjeta de Viajes: cada fila trae su botón «Ver».
