# Plan: los monitos del mapa grande no tapan ciudades ni camino (2026-12-01)

Muestra aprobada: `docs/muestras/monitos_sin_tapar.html` (6 casos; su `elige`/`candidatos` es la referencia).

## Requisitos acordados
- Solo el mapa grande de Tu viaje (`site/viaje.js`, `ponerCorredor`), personal y de grupo (1 a 3 monitos, con o sin «+N»).
- Mientras corren: igual que hoy (encima del km, siguiendo el camino).
- Quietos (al terminar de correr o al abrir sin km nuevos): buscan el primer lugar libre alrededor del punto, en este orden:
  arriba (como hoy) → der, izq, abajo, arriba-der, arriba-izq, abajo-der, abajo-izq a 8 unidades → los mismos a 22 → arriba a 22.
  «Libre» = dentro del mapa (4 de margen), sin tocar dibujo, punto ni nombre de ninguna ciudad, ni el camino (los puntos del
  camino a menos de 16 del punto propio no cuentan). Arriba se recorre de lado para no salirse (como hoy, `ancla`).
- Al terminar de correr se deslizan (~450 ms, suave) de arriba al lugar elegido. Sin movimiento (`sinMovimiento`), directo.
- Arriba: el piquito de hoy. En otro lugar: un palito del punto al lugar más cercano de los pies.
- Sin lugar libre: arriba como hoy y se esconde el dibujo que tapan (`v-tapado`, ya existe).
- Los botones de repetir (`esquina`) se eligen con la caja final de los corredores. Escenas, celebraciones y Hoy no cambian.
