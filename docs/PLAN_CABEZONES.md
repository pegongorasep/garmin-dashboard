# Cabezones: quiénes, cuántos y dónde van (2026-12-01)

Acordado con Pedro. Sin capturas ni navegador; pruebas con pytest. Dos etapas, cada una se publica sola.

## CB1. La marquita en el mapa grande (`site/viaje.js`)
Hoy los pies pisan el camino y `ancla` los recorre en las orillas sin avisar. Igual que la tarjeta de Hoy (`viaje_hoy.js`: `PIES`, `piquito`, `marca`):
- Los cabezones se suben (unas 14 unidades × escala del mapa) sobre el punto; `cuerpo` (lo que ocupan) se calcula ya subido, para que las etiquetas,
  los dibujos tapados y la esquina de los botones lo respeten. Nada se sale del mapa por arriba.
- Un punto (`var(--accent)` con borde `var(--surface)`) en el km exacto, y un piquito que baja hasta él y se inclina en las orillas. El punto y el
  piquito van encima del camino y debajo de los cabezones; tampoco una etiqueta encima del punto.
- También corriendo, en el regreso, al llegar y en el viaje personal. `ponerCorredor` es el único lugar.

## CB2. Quiénes y cuántos
**Regla única** (`dashboard/viaje.py: peloton`, la usan el mapa, las escenas, Hoy y «Corren juntos»; `_corredores_hoy` deja de tener la suya):
tú siempre; luego más km (redondeados a 1 decimal; menos de 1 km cuenta como 0); en empate, quien tiene foto; luego alfabético. Los lugares se llenan
siempre. Sale en orden alfabético.

**Cuántos** (constantes en `web/viaje_grupo.py`): mapa y escenas hasta 6 con «+N». «Corren juntos» y Hoy mandan a todos (máximo 6 por grupo nuevo; los grupos de antes con más siguen igual), cada uno con
`turno` (0 = tú; su lugar en la regla), y el JS pinta los de menor `turno` que quepan, en el orden en que vienen:
- «Corren juntos»: una fila, mínimo 46 px por persona (más el hueco), máximo 120; se recalcula al cambiar el ancho (ResizeObserver) sin cambiar de
  altura por tocar; quien ya bailaba no se rompe.
- Hoy: cabecitas achocadas; caben las que ocupen hasta un tercio de la línea, mínimo 6 (menos solo si son menos), y en celular 6.
- JS tolera `turno` ausente (datos viejos: toma el orden de la lista).

**Achocados** (`site/corredor.js: peloton`): `sep` más chica cuando son más de 3 (unas 22 unidades en mapa y escenas; unas 13 px en Hoy); con 3 o menos,
como hoy. Quien mira va pintado al final (encima de todos) en mapa, escenas y Hoy, sin cambiar de lugar en la fila salvo en Hoy, donde va al frente como
hoy. `caja` usa la misma `sep`.
