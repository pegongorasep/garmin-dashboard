# Plan: bailes, mascotas y sello de oro por zona

Muestra aprobada por Pedro el 2026-12-19: `docs/muestras/bailes_y_companeros.html` (versión 3).
Es la referencia de cómo se ven y se mueven los bailes y las mascotas: el código de dibujo sale de ahí.

## Reglas acordadas

- **Premios por zona.** Cada zona tiene 4 metas de km. Los umbrales se calculan con el yaml de la zona, no se escriben a mano.
  - Baile 1: km de la ruta personal más corta.
  - Baile 2: 1/3 de la suma de las rutas personales.
  - Baile 3: 2/3 de esa suma.
  - Mascota: la suma completa.
  - Una ruta que es el principio de otra más larga cuenta una sola vez (el Camino: todas salen de Grado; su camino son los 400 km a Fisterra). Cambio de Pedro, 2026-12-19: antes daba 399/798/1197.

  | Zona | Baile 1 | Baile 2 | Baile 3 | Mascota |
  |---|---|---|---|---|
  | Yucatán | 35 | 262 | 523 | 785 |
  | Holanda | 32 | 179 | 357 | 536 |
  | Camino | 47 | 133 | 267 | 400 |

- **Km en una zona.** Son tus km del viaje personal en esa zona más todos los km de cada viaje de grupo en esa zona del que eres miembro.
  - Del grupo cuentan los km de cualquier miembro, pero solo los que se corrieron desde que entraste (`MiembroGrupo.unido`).
  - Tres grupos en la misma zona cuentan tres veces.
- **Al estrenar** cuentan los km que la gente ya tiene. Lo que se gane así no manda avisos (ni globito ni chat); solo aparece ganado.
- **Lo ganado se queda para siempre.** Si sales de un grupo y tus km bajan, no pierdes nada.
- **Sello de oro de la zona** es aparte de los km: se gana al llegar a todos los destinos de la zona, personales o de grupo.
- **Bailes.** Hay 3 niveles por zona: jarana, klompendans y muiñeira.
  - El baile básico que existe hoy es para todos.
  - No usan objetos; la única excepción es la charola de la jarana 3, que toma el lugar del sombrero mientras dura el baile.
  - El baile se elige en Mi monito. Los bloqueados dicen «Te faltan N km en <zona>».
- **Mascotas.** Cada zona ofrece dos y se elige una al ganarla. La elección es definitiva: no se cambia nunca, ni en Mi monito.
  - Yucatán: flamenco o iguana.
  - Holanda: vaca o bici.
  - Camino: perrito peregrino o burro.
- **Grupos.**
  - Al tocar el monito de alguien, baila su baile elegido.
  - Al expandir los monitos, todos bailan una vez su baile al mismo tiempo, en cuanto llegan. Tocarlo lo repite.
  - Con «reducir movimiento» no hay baile automático; al tocar, sale una pose quieta.
- **Avisos.**
  - Al ganar un premio sale un globito propio.
  - Además, un automático en el chat de cada grupo de la persona por: cada nivel de baile, la mascota y el sello de oro. Usa `chat.auto` con id estable, así que nunca se repite.
  - Si la persona no comparte (`compartir_actividades`) o tiene el grupo en pausa, no se avisa en ese grupo.

## Fases (un commit por fase; pruebas completas antes de cada push)

### B1. Motor puro: `dashboard/premios.py`
- `umbrales(zona) -> {"baile1", "baile2", "baile3", "mascota"}`: se calcula con `viaje.cargar(zona)["rutas"]` (solo las personales) y se redondea a km enteros.
- `ganados(zona, km) -> list[str]`: lo que corresponde a esos km.
- `siguiente(zona, km) -> {"clave", "falta_km"} | None`.
- `sello_oro(zona, destinos_alcanzados) -> bool`: compara contra los destinos de todas las rutas, personales y de grupo.
- `MASCOTAS = {"yucatan": ("flamenco", "iguana"), "holanda": ("vaca", "bici"), "camino_primitivo": ("perrito", "burro")}`. Verifica los ids reales de las zonas en `viaje/`.
- Prueba en `tests/test_premios.py`. Debe dar exactamente la tabla de arriba.

### B2. Km por zona y premios guardados (web)
- Tabla `premios`: `usuario_id`, `zona`, `clave` (`baile1|baile2|baile3|mascota|oro`), `fecha`, `eleccion` (solo la mascota: nula hasta que elige), `avisado` (bool) y `creado`.
  - Lleva UNIQUE(usuario_id, zona, clave) y una migración Alembic.
  - Agrégala a descarga y borrado de cuenta (`web/cuenta.py`).
- `web/premios.py` (sin rutas al principio):
  - `km_por_zona(db, uid) -> {zona: km}`: personal más grupos desde `unido`.
    - Con pocas consultas fijas: usa `viaje_km.de_personas`, no una consulta por persona.
    - Revisa qué pasa con los tramos de un viaje personal al cambiar de país (`viaje_estado.cambiar_pais`): los km de cada zona deben contar en su zona.
  - `revisar(db, uid, avisar)`: inserta lo nuevo que corresponda (nunca borra) y regresa lo nuevo.
    - Se llama donde hoy se revisa el viaje: `viaje_estado.revisar` y `viaje_grupo.revisar` para cada miembro.
    - Debe costar poco: solo se calcula si hubo actividad nueva.
- Al estrenar: lo que se gane en la primera revisión de cada persona se guarda con `avisado=True` (sin avisos). Usa una marca por persona o compara contra la fecha de despliegue; tú eliges, pero no debe avisar en masa.
- CLI de admin `web.cli premios-reporte`: cuántas personas quedarían en cada nivel por zona. Es anónimo, solo conteos, y sirve para revisar los umbrales con km reales. Pedro lo corre como Cloud Run Job.
- Pruebas: km de grupo desde que entraste, tres grupos cuentan tres veces, nada se pierde al salir y sin avisos al estrenar.

### B3. Los bailes en el corredor
- Pasa los 9 bailes de la muestra a `site/bailes.js` (nuevo): `BAILES[zona](t, nivel)`, con `dur` por nivel, el `skel` y `armTo`.
- El gancho `poseH` en `site/corredor.js`, como en la muestra.
- La charola como pieza del vestuario: va en el marco de la cabeza y quita el sombrero durante la jarana 3.
- Sigue la receta «Archivo nuevo de `site/`»: `ESTATICOS_SITE`, `index.html`, sube `VERSION` en `sw.js` y las aserciones.
- `corredor.js` debe seguir funcionando igual si no se pide ningún baile (el baile básico de hoy).
- Prueba en node: cada baile, nivel y cuadro sin NaN y dentro de la caja.

### B4. Mi monito: elegir baile y mascota
- `/api/monito` agrega:
  - `bailes`: [{id, nombre, nivel, estado: candado|elegido|libre, falta?}] de la zona.
  - `baile` (el elegido).
  - `mascota`: {opciones, elegida} si ya la ganó.
- Baile elegido: guárdalo en `premios`, o en `VestuarioPuesto` con ranura `baile`; elige lo más simple. Se valida en el servidor (solo lo ganado); si no hay elección, se usa el más alto ganado.
- `POST` elegir mascota: solo si la ganó y `eleccion` es nula; después, 409.
  - La pantalla dice «Es para siempre: escoge bien» y pide confirmar.
  - Usa la tarjeta de altura fija de la muestra.
- En Mi monito, un renglón «Baile» con los 3 niveles; tocar uno lo baila una vez. La mascota, si la tiene, se pinta junto al monito.
- Textos es/en por i18n, como en `sitio.monito.*`.

### B5. La mascota en los mapas
- Pasa las 6 mascotas de la muestra a `site/mascotas.js`.
- La mascota de la zona corre junto a tu monito en Tu viaje (mapa chico y mapa grande) y en la tarjeta de Hoy.
  - En los mapas de grupo, junto al monito de cada quien que la tenga.
  - El dato sale en las listas de monitos que ya arma Python (`viste`, `monitos`).
- Altura fija: la mascota no cambia el tamaño de nada.

### B6. Grupos: cada quien su baile
- En `g.monitos[]` agrega `baile: {zona, nivel}` (el elegido en la zona del viaje del grupo; sin baile, nada).
- Tocar un monito baila su baile; sin baile, el baile básico de hoy.
- Al expandir: en cuanto llegan corriendo, todos bailan una vez al mismo tiempo (no escalonados).
- Con «reducir movimiento»: no baila solo; al tocar, pose quieta.

### B7. Avisos y sello de oro
- Globito propio al ganar un premio: «¡Nuevo baile: Jarana 2!» o «¡Ganaste tu mascota: elige!». Va donde hoy sale el globito de cosa nueva.
- Automático en el chat de cada grupo: «Ana ganó la Jarana 2» (y lo mismo para la mascota y el sello de oro de Yucatán), con id estable `u<id>:premio:<zona>:<clave>`.
- El sello de oro de la zona va en el pasaporte, con el estilo dorado que ya existe.
- Pruebas: sin repetir avisos, nada al estrenar, nada en grupos pausados y nada si no comparte.

### B8. Contador de km con recibos (acordado 2026-12-19)
Problema: los km por zona se recontaban con los grupos en los que estás *ahorita*; al salir de un grupo (o si se borra) se perdían sus km para el siguiente premio.
- Tabla `premios_km` (recibos): `usuario_id`, `tramo_id` (el `ViajeTramo` que dio los km; sin FK, el tramo puede borrarse), `zona`, `grupo_id` (nulo = viaje personal), `km`, `actualizado`. UNIQUE(usuario_id, tramo_id). Migración 0057; entra en descarga y borrado de cuenta.
- **Un recibo por tramo**: el mismo cálculo de hoy (`km_por_zona`: `sin_previo`, `km_tramo`, recorte desde `unido`), pero guardado tramo por tramo.
- **Refrescar** (`premios.refrescar_recibos(db, uid)`): recalcula y actualiza los recibos de los tramos que hoy le tocan (personales y de sus grupos actuales); así se corrige solo si una corrida se borra o se edita. Los recibos de tramos que ya no le tocan (saliste del grupo, o el grupo se borró) **se quedan congelados**: ese es el recibo del grupo.
- **Tus km por zona = la suma de tus recibos** (`km_por_zona` lee la tabla; una consulta).
- Se refresca: en `revisar` (tras cada actividad, para ti y los de tus grupos), al salir de un grupo (`grupos._salir`, antes de borrar la membresía) y antes de borrar un grupo (`grupos._borrar_grupo`, para todos sus miembros).
- Mi monito ya no recuenta al abrirse: solo lee recibos y premios. Abrir la app nunca cuenta.
- Estreno: marca nueva `zona="_"`, `clave="recibos"`; `premios.estrenar` (página del grupo y Mi monito) hace una vez por persona el primer refresco + revisión. Lo que se gane en una persona que ya tenía la marca «inicio» sí avisa (es real); quien no tenía «inicio» sigue siendo silencioso.

## Después (no entra aquí)
- Dato curioso de las salidas (Mérida, La Haya, Oviedo).
- Globito «Llegaste a X · ganaste Y».
