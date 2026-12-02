# Plan: reloj en la muñeca del monito (2026-12-01)

Muestra aprobada: `docs/muestras/corredor_reloj.html`, opción **D «Checa su reloj»** (el reloj de la opción A).

## Requisitos acordados

- Quien tiene Garmin conectado lleva un reloj en la muñeca del brazo de enfrente de su monito (`site/corredor.js`).
  «Garmin conectado» = la persona ya tuvo al menos una subida buena del tubo (`tubo.tuvo_subida_ok`); quien solo registra a mano, no.
- Reloj de la opción A: la correa negra cruza el antebrazo (le da la vuelta a la muñeca) y encima va una carátula
  redonda blanca con aro negro y dos manecillas; no gira con el brazo. Va con el brazo en todas las poses.
- Con reloj, la pose «quieto» se vuelve «mira»: levanta el brazo de enfrente para ver el reloj (piernas como en quieto).
  Las demás poses (corre, festeja, gana) quedan igual, con el reloj puesto.
- Sale en todos lados donde sale el monito: mapa y escenas de Tu viaje (personal y grupo), tarjeta de Hoy (personal y
  grupo), «Corren juntos» del grupo (`monitos`) y el catálogo `/diseno`. Las celebraciones dibujan su propio monito: no cambian.
- Privacidad: la web manda solo un booleano `reloj` por corredor; nada más. Sin la clave, sin reloj (datos viejos).
- Altura fija: nada cambia de tamaño.

## Fases (un commit cada una)

### R1 · Python: el booleano `reloj`
- `web/tubo.py`: `con_reloj(db, ids) -> set[int]` (una consulta: ids con alguna `Subida.ok`).
- Agregar `"reloj": bool` junto a cada `foto` de un corredor: `viaje_estado.para_hoy` (`ui.viaje`), `viaje.py` (respuesta de
  `/api/viaje`), `viaje_grupo.py` (`peloton` corredores, `monitos`, cabecitas de `ui.viajes_grupo`). No en `grupos.py`
  (`cabezas` y `miembros` son caras, no monitos).
- Sin consultas de más en lo que ya cuenta consultas (`ui.viaje`: «1 consulta sin viaje, 4 con él»; ajusta la prueba si
  sube una, y AGENTS.md).
- Pruebas: con y sin subida buena; la clave existe y es booleana.

### R2 · Sitio: el dibujo
- Tokens nuevos en `diseno/tokens.json` (`viaje-mono-reloj` #10131c, `viaje-mono-reloj-cara` #f4f6f8) y `scripts/tokens.py`.
- `site/corredor.js`: `quien.reloj` dibuja el reloj (código de la muestra) y convierte «quieto» en «mira».
- Pasar `reloj` donde el JS arma `quien` a mano (`viaje_hoy.js`, `vista_grupo.js`, `viaje.js`/`escenas.js` si aplica).
- Catálogo: una muestra con y sin reloj donde ya está el corredor.
- `sw.js` v175 -> v176 y sus pruebas; AGENTS.md (corredor.js, la regla del reloj).
