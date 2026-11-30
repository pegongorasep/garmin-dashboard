# Plan: repetir semanas (cuenta correcta, bloques por semana real y un solo lenguaje)

Fecha: 2026-11-30. **Aprobado por Pedro el 2026-11-30; R1 a R4 publicadas el 2026-11-30.** Un commit local por fase (Sonnet, agente nuevo por commit); Opus revisa, hace push y despliega por fase.
Reglas: AGENTS.md (Python decide, i18n es/en, altura fija, VERSION del SW). Nada de `stable`. Sin migración ni cambio en los datos guardados.
Marcas: **[P]** decidido por Pedro, **[S]** propuesta de Claude.

## Qué se quiere

- [P] Al repetir, la semana que ya se vivió se queda a la vista con su avance, sale un bloque nuevo y se ve que el plan termina después (opción A).
- [P] Poder repetir la semana pasada; hoy el botón principal solo repite la actual.
- [P] «Repetir» y «retomar» parecen dos cosas. Son una: elegir desde qué semana se sigue.

## Hallazgos (código del 2026-11-30, reproducidos sin tocar el repo)

1. **Falla: se saltan semanas.** Repetir la 5 y, esa misma semana, retomar la 2 deja `1 2 3 4 2 5 6…`: se pierden la 3 y la 4. El salto del
   próximo lunes queda encima del de esta semana.
2. **Falla: plan de carrera más corto.** Repetir dos veces la misma semana quita dos semanas aunque solo se alargue una (14 → 13): el taper y
   la carrera se adelantan. Igual al volver antes de una semana ya quitada.
3. **Falla: un viaje o una carrera de paso se copia a la vuelta nueva.** `plan_efectivo` los aplica por número de semana: si la 4 fue de viaje
   y se repite, la vuelta nueva también sale ligera (o con «Carrera: X» en lugar de la larga).
4. **No se ve la primera vuelta**: `plan.semanas` trae un cuadro por número y se queda con la última vuelta.
5. `retomar_opciones` da las fechas de la primera vuelta de cada semana, no las de la última.
6. «Dos días en rojo: repite la semana **anterior**» (`sitio.rep.d`), pero el botón repite la **actual**; `motor.sugerencia.repetir` dice
   «desde Ajustes», y ya no está ahí.

## R1. La cuenta (arregla 1 y 2)

`web/plan_vivo.py` › `_saltar`:
- Se descartan los saltos con `lunes >= desde`, junto con su `quita`: el cambio nuevo los reemplaza. Los anteriores no se tocan.
- Se arma la secuencia con el salto nuevo y `quita` vacío. En plan de carrera se quitan `largo nuevo − largo que debe tener`, donde el que debe
  tener es el mayor entre la secuencia sin el salto y la semana de la carrera (así un plan ya recortado por la falla se recupera al repetir).
  Se quitan las últimas de carga > n, fuera de taper y de las ya quitadas; si no alcanzan, `err.sin_carga_antes_taper`.
- `x` debe haber tocado ya (estar en la secuencia hasta esta semana); si no, `err.retomar_rango`.
- `k` de la respuesta = lo que de verdad se alarga el plan.
- No se reescribe lo guardado: un plan recortado sigue igual hasta que la persona repita o deshaga.

Pruebas: los casos 1 y 2; repetir dos veces = una; retomar dos veces = una; repetir+retomar y retomar+repetir; con pausa; plan ya recortado; taper;
deshacer regresa lo de antes. Y una al azar con semilla fija (≈200 casos): historial intacto, ninguna semana saltada, carrera y taper en su
fecha, aplicar dos veces = una. Prototipo: unas 10 000 operaciones al azar, 0 fallas. Las pruebas actuales pasan sin editarlas, salvo las que
fijen la falla (se justifican en el commit).

## R2. Viajes y carreras de paso en su vuelta (arregla 3)

- `plan_efectivo` decide por semana real. `weeks` lleva la vuelta que toca hoy (en curso o la última ya empezada); si otra vuelta es distinta, va en
  `plan["por_lunes"] = {lunes ISO: semana}`. Sin semanas repetidas, el resultado es idéntico a hoy (y sin la clave).
- Un solo lector, `semana_en(plan, n, lunes)`, en `dashboard/construir/comun.py`; lo usan los que hoy buscan por `n` sabiendo la fecha:
  `construir/comun.py:27`, `construir/semanas.py` (`build_semana` ~132 y ~290). El resto queda por `n`.
- `por_lunes` no se guarda en la base ni sale en `data.json`.

Pruebas: viaje y carrera de paso en la primera, en la segunda y en las dos vueltas; la semana pasada conserva sesiones, cumplimiento, racha y
logros al repetirla (antes = después); plan sin repetidas idéntico byte por byte.

## R3. Bloques por semana real (opción A)

Datos (`construir/semanas.py`, `build.py`): `plan.calendario`, **solo si la secuencia no es 1..N**. Un elemento por semana real: `n`, `inicio`,
`repetida`, `actual`, `pasada`, bloque y etiqueta, y avance, marcas y km **de sus fechas** (mismas funciones que `semanas_hoy`). En plan de carrera, las quitadas van en
su lugar con `quitada: true`, sin avance. Las semanas en pausa no llevan cuadro. `plan.semanas` no cambia: avisos, MCP, coach, grupos y porqués la siguen usando.

Dibujo (`site/vista_plan.js` › `tarjetaPlan`): si hay `calendario`, pinta eso; si no, como hoy.
- Orden por fecha: `1 2 3 4✓ ‖ 4↻ 5 …`. El número sigue siendo 4 (Hoy dice «Semana 4 de 12»); el ↻ dice que es otra vuelta. El bloque se
  corta donde cambia, aunque «Bloque 1» salga dos veces.
- Título: «13 semanas · 1 repetida» (con quitadas: «12 semanas · 1 repetida · 1 quitada»). Sustituye a la nota «Semanas repetidas».
- Se elige por semana real (`inicio`), no por número: `planSel`, `alElegir` y la vista previa.
- La vuelta pasada muestra su avance, sin «Editar» y sin `faltan`/`estado_sesiones` (son de la actual).
- Quitada: en gris, «Se quita para que la carrera siga en su fecha», sin editar.
- Ranuras del ↻ reservadas, sin negritas al elegir, aria-label («Semana 4, repetida») y línea en la ayuda «?».
- [P] La 4 y la 4↻ comparten sesiones editadas a mano: editar cambia la 4↻ y las cifras de plan de la 4 pasada. Igual que hoy; se acepta.

Privacidad (`semanal.plan_visible`): lista blanca propia de `calendario`, sin fechas (la llave es el orden); sin `por_lunes`; sin avance si la
persona no comparte actividades; sin marcas de viaje o enfermedad; una pausa no deja hueco.

Pruebas: `tests/test_build.py` (secuencia, avance de cada vuelta por separado, clave ausente sin saltos), privacidad, `test_sitio_arte.py` (node),
perfil y grupo; `len(plan.semanas)` sigue en 12/14. La vista previa sale del mismo cálculo.

## R4. Un solo lenguaje y la semana pasada

- [S] La palabra «retomar» sale de lo que ve la gente; queda «repetir». Las rutas, claves internas y herramientas (MCP) no cambian de nombre.
- Botón y título del diálogo: **«Repetir semanas»**. Pregunta: **«¿Desde qué semana quieres seguir?»**
  - **La semana pasada (3)** · «Esta semana haces otra vez la 3 y luego sigue la 4.»
  - **Esta semana (4)** · «La próxima semana haces otra vez la 4 y luego sigue la 5.»
  - **Una semana anterior** (colapsado): «Semana 2 · la hiciste del … al …».
  Así la diferencia real (empieza ya o el próximo lunes) se lee en cada opción.
- Vista previa: «El plan termina el … (1 semana más)» o «La carrera sigue en su fecha; se quita la semana 9». Botones: «Sí, repetir» / «No».
- «La semana pasada» = `retomar` a la semana que tocó el lunes anterior. Se esconde si no la hubo, fue pausa, o es ≥ la actual (ya se regresó).
  Python la manda en `ui.repetir_pasada`; `retomar_opciones` ya no la repite y lleva las fechas de la última vuelta (arregla 5).
- Hoy: tras 14 días sin correr, «Repetir desde la semana X» (antes «Retomar…»). El rojo doble abre el diálogo con las opciones en vez de elegir
  por la persona, y su texto dice «repite una semana»; se quita «desde Ajustes» (arregla 6).
- `/plan`: tarjeta «Repetir semanas». Historial: «Repitió desde la semana X» en ambos casos (lo ya guardado no cambia).
  Error: «Repetir ya no se puede deshacer…».
- Claves es/en: `sitio.plan.rr_*`, `sitio.hoy.retomar*`, `sitio.hoy.repetir`, `sitio.rep.*`, `motor.sugerencia*.repetir`, `motor.aviso.repetir`,
  `motor.ayuda.sem.rojo`, `plan.repetir_t`, `plan.rep_*`, `err.salto_fijo`, `err.sin_semana`. Revisar Aprende (`semaforo`, `dolor`) en los dos idiomas.

Pruebas: `retomar_opciones` con repetidas, cuándo sale o no «la semana pasada», modo coach, i18n, `test_planes_*`.

## Orden y publicación

R1 → R2 → R3 → R4, cada una publicada y verificada antes de la siguiente. R1 y R2 son cuentas y no cambian nada visible salvo corregir.
Antes de cada push: `git pull --rebase`, pruebas completas con `pipefail`, una sola cabeza de alembic, VERSION al momento (R3 y R4).
**Para regresar:** cada fase se revierte con un commit; no deja datos que limpiar.

## Qué no se toca

Formato de `corrida.saltos`, `secuencia_semanas`, `plan.semanas`, reglas de deshacer, motor v6, reloj, archivos de `stable`.
