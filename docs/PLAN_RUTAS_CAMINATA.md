# Plan: rutas de caminata, premios guardados y tres tipos de zona

Nota 2026-12-24: la regla «¼ redondeado» y los topes de km de grupo ya no valen para Yucatán y Holanda: los reemplaza `PLAN_NIVELES_RUTAS.md` (siete niveles, caminata por tabla, viaje de grupo = km por persona × integrantes). El Camino sigue con ¼ en personal.

Estado: **diseño cerrado con Pedro (2026-12-21) y simplificado el mismo día (ver «Simplificación»); R1 hecha.** Nada de esto depende de cobrar (eso es `PLAN_COBRO.md`).

## Regla número uno (vale para todo)

La app acompaña tu running; no compite por tu atención. Todo se gana **afuera, corriendo o caminando**; adentro solo miras
cómo vas, eliges tu premio, cambias atuendo o baile y escoges ruta. Nada de rachas, cofres, misiones diarias, cosas que
caducan ni avisos para «volver». Nada que dependa de configurar metas.

## Por qué

- Los premios de zona se ganan hoy por km personales (`dashboard/premios.py`): mascota a 400 km (Camino), 536 (Holanda),
  785 (Yucatán). A 15 km/semana son 6 meses a un año; caminando, nunca.
- Rutas de grupo enormes: Yucatán 1300 km, Holanda 825 km.
- Quien camina (p. ej. gente mayor, ~2 salidas de 2 km por semana) no termina nada.

## Decisiones

### Generales (todas las zonas)

1. **Versión caminata de toda ruta** (personal, de grupo y de regreso): **¼ del largo**, redondeado (a 5 km las cortas, a
   10 km las largas; nunca «346»). Mismos lugares, puestos en proporción.
2. La versión se **elige al empezar el viaje** (no al crear el grupo; el grupo es la gente, el viaje es lo que recorren).
   No se cambia a medias: para la otra versión se abandona y se pierde lo que llevabas en ese viaje.
3. **Todo cuenta para todo**: carreras y caminatas avanzan cualquier viaje, en cualquier versión.
4. **En caminata se ven los km reales y la ruta en su tamaño**: el Camino caminando mide ~100 km y nunca se muestra «400».
   Letrero discreto: «<ruta> · versión caminata».
5. **El mérito vive en el pasaporte**: sello distinto corriendo / caminando. Repetir ya se ve con «×N».
   Los premios (bailes, mascota, cosas) **no** dicen cómo se ganaron.
6. **Los premios se guardan y nunca se quitan** (ya es así desde `PLAN_BAILES.md`: `web/premios.py`). La regla nueva
   solo decide los premios nuevos; lo ya ganado se respeta.
7. **Un contador, la misma regla en todas las zonas.** Cada zona tiene sus **puntos que cuentan** (Camino: sus lugares
   importantes; región: cada ruta distinta terminada; secciones: sus puntos marcados). Cada punto **nuevo para ti** suma 1;
   repetir no suma. **Cada punto nuevo da un premio, en orden: baile 1, baile 2, baile 3 y la mascota al 4.º punto**, igual
   en todas las zonas. Nunca «el premio de tal lugar».
8. **Cuenta desde que entras**: todo punto que el grupo alcanza después de que entraste te cuenta, sin mínimo de km.
   Lo de antes de entrar no cuenta. Quien entra a medio
   viaje lleva su contador más atrás y lo repone pasando por los puntos que le faltaron. El grupo decide a quién mete.
9. **Sin freno de ritmo** (simplificación): el premio llega cuando se gana el punto. El abuso de antes (los km de todo el
   grupo contaban como tuyos y varios grupos en la zona sumaban varias veces) ya lo evitan el contador y el tope de 6.
10. **Grupos de máximo 6 personas** (hoy `web/grupos.MAX_MIEMBROS = 12`). Los grupos que hoy tengan más se quedan; solo no
   entra nadie nuevo hasta bajar de 6.

### Tres tipos de zona (cada zona lo declara en su `viaje/<zona>.yaml`)

**1. Camino de Santiago (especial, se queda como hoy; no se planea otro así)**
- Eliges destino, siempre empiezas desde el inicio, sellos de paso, credencial y Compostela como hoy.
- Puntos que cuentan: **4 lugares** (cualquier viaje: personal o de grupo, corriendo o caminando): el primer destino
  (Salas), los más cerca de ⅓ y ⅔ del camino a Santiago (≈ Pola de Allande y Lugo) y **Santiago**. La mascota = los 4,
  en el orden que sea: quien hace el Camino de una vez la gana en Santiago. Sello dorado solo con todo (Fisterra).
- Ejemplo: un amigo entra al grupo pasando Pola. Con el grupo: Lugo = su baile 1, Santiago = su baile 2 (y su
  Compostela). En su siguiente viaje del Camino (todos empiezan desde el inicio) pasa por Salas = baile 3 y Pola = mascota.
- Prueba: todas sus rutas empiezan en el mismo inicio y siguen el mismo camino.

**2. Carretera por secciones (para zonas futuras; hoy no hay ninguna)**
- Empiezas el viaje y lo recorres **por secciones en orden**; la siguiente empieza donde te quedaste. Nunca vuelves a cero.
- Viaje personal y viaje de grupo son **avances distintos**.
- Puntos que cuentan repartidos por el camino en proporción; el último es el final.

**3. Región (Yucatán, Holanda)**
- Rutas distintas, en el orden que quieras. Cada **ruta distinta terminada** es un punto (personales y de grupo;
  repetir no cuenta; la misma ruta corriendo y caminando cuenta una vez; quien entra a media ruta la cuenta al terminarla el grupo).
- Rutas 1.ª, 2.ª y 3.ª = bailes 1, 2 y 3; **4.ª ruta = mascota**, tenga la zona las rutas que tenga.

- Todas las rutas = sello dorado de zona (como hoy, `premios.sello_oro`).

### Pruebas automáticas de rutas (ninguna zona entra sin pasarlas; también las de hoy)

- Ruta personal ≤ **400 km**; de grupo ≤ **600 km** (las largas son cosa de grupo).
- Perfil de referencia: corre 15 km/semana; camina 4 km/semana.
- Baile 1 en ≤ 3 semanas para quien corre solo.
- Mascota en ~3–4 meses para un grupo de 3 que corre, y lo mismo para uno de 3 que camina (versión caminata).
- Mascota para quien corre solo: ≤ 35 semanas.
- Región: al menos 4 rutas. Camino: rutas que comparten inicio y camino. Secciones: seguidas y sin huecos.
- Versiones caminata bien redondeadas y con los lugares en orden.

Hoy **no pasan**: grupo de Yucatán (1300 km) y de Holanda (825 km). Antes de recortarlas, revisar si algún grupo va en
ellas y respetarle el avance.

## Cómo está hoy el código (leído el 2026-12-21)

- Premios **ya guardados**: tabla `Premio` (`usuario_id, zona, clave, fecha, avisado, eleccion`), nunca se borran.
  `web/premios.revisar` decide los nuevos con `calificados` = `dashboard/premios.ganados(zona, km)` (km de la zona =
  recibos `PremioKm`: personal + **todo** lo de cada grupo desde que entraste) y `sello_oro`. Se llama tras guardar una
  actividad (`revisar_tras_actividad`, a ti y a todos los de tus grupos) y al abrir Mi monito. `avisar` manda el aviso al chat.
- Mi monito (`web/monito._premios`) dice «te faltan N km» con `motor_premios.umbrales`.
- Lugares cruzados: `PasoLugar` (`web/viaje_lugares._anotar` + `dashboard/viaje.pasos_por_lugar`): **hoy solo a quien
  llevaba ≥ 1 km** a esa fecha. Sello de grupo `g<id>`: también ≥ 1 km. Sello de paso: `rutas_que_completa`.
- Rutas: `viaje/<zona>.yaml` (`rutas` personales, `grupo`), lector `viaje/__init__.py` (`cargar`, `buscar_ruta`, `ruta_de`).
  Distintas por zona: Camino 6 (la de grupo = la personal a Santiago), Yucatán 7, Holanda 7.
  No pasan el tope: grupo `vuelta` (Yucatán, 1300 km) y `vuelta_holanda` (825 km).
- Tope de grupo: `web/grupos.MAX_MIEMBROS = 12` (ya rechaza con «lleno» al llegar), `MAX_GRUPOS = 5`.

## Fases (un commit por fase; Sonnet ejecuta, Opus revisa; suite completa con `set -o pipefail` antes de cada push)

Antes de cada fase: leer esta sección y la de Decisiones. Bug encontrado = prueba que falle primero. Código en inglés.
Al terminar cada fase: actualizar `docs/DETALLE_MODULOS.md` y marcarla aquí como hecha.

**R1. Reglas de zona y pruebas de rutas (puro, sin cambiar nada visible). ✅ hecha (2026-12-21)**
- `viaje/<zona>.yaml`: clave nueva `tipo: camino | secciones | region` (Camino → `camino`; Yucatán y Holanda → `region`);
  en el Camino, `puntos: [salas, pola_allande, lugo, santiago]` (ids de lugar). El lector valida `tipo` (por defecto `region`).
- `dashboard/premios.py` (puro): `puntos_para(zona)` → cuántos puntos pide cada premio (región: tabla de la regla
  «4 rutas, o todas menos 2 si hay más de 6»; bailes 1, 2, 3 con ≤ 6 rutas y 1, 2, 4 con 7–8; camino: 1, 2, 3, 4 con sus
  `puntos`). `debidos(zona, n_puntos)` → claves que tocan, en orden. Pruebas de la tabla.
- `tests/test_rutas_reglas.py`: para TODA zona del repo: personal ≤ 400 km, grupo ≤ 600 km, región ≥ 4 rutas distintas,
  camino: todas las rutas empiezan en `inicio` y cada una es prefijo de la más larga, `puntos` existen y van en orden.
  Simulador sencillo (perfiles: corre 15 km/sem, camina 4 km/sem; solo y grupo de 3; rutas más cortas primero):
  baile 1 solo corriendo ≤ 3.5 semanas; mascota de grupo de 3 (corriendo, y caminando en versión caminata ¼) entre
  6 y 16 semanas. Las dos rutas largas fallan: marcarlas `xfail` con el motivo hasta R2.
- Nada de pantalla ni de base. Sin subir `VERSION`.

**R1b. Regla única (simplificación). ✅ hecha (2026-12-21)**
- `dashboard/premios.puntos_para`: siempre `{baile1: 1, baile2: 2, baile3: 3, mascota: 4}` (camino: exige ≥ 4 `puntos`; la
  mascota es el 4.º). Actualizar su docstring y pruebas (`tests/test_premios.py`).
- `tests/test_rutas_reglas.py`: quitar el `xfail` de Yucatán en `test_mascota_grupo_de_3`; prueba nueva: mascota de quien
  corre solo ≤ 35 semanas en toda zona. `docs/DETALLE_MODULOS.md`.

**R2. Tope de grupo y rutas largas más cortas. ✅ hecha (2026-12-21): `MAX_MIEMBROS = 6`, `grupos-reporte` y rutas acortadas (`vuelta` 1300→600 km, `vuelta_holanda` 825→600 km, paradas proporcionales). Revisión en producción hoy: 0 viajes en ambas, 5 grupos, ninguno con más de 6 personas.**
- `MAX_MIEMBROS = 6`; prueba: el 7.º no entra («lleno»), un grupo que ya tenía 8 sigue igual.
- Mirar en producción (Cloud Run Job, solo lectura; agregar si hace falta un subcomando `grupos-reporte` en `web/cli.py`
  que imprima solo conteos: grupos por tamaño y grupos con viaje en `vuelta`/`vuelta_holanda`, sin nombres).
- Bajar los km de `vuelta` y `vuelta_holanda` a ≤ 600 (mismo id, mismos lugares, paradas en proporción; ver Decisiones de Pedro).
- Quitar los `xfail` de R1.

**R3. Premios por contador (reemplaza km por puntos). ✅ hecha (2026-12-21): R3a motor y web, R3b texto de Mi monito.**
- `web/premios.py`: `puntos_de(db, uid, zona)` = puntos nuevos para la persona desde que entró a cada grupo, sin mínimo de km:
  - región: rutas distintas terminadas (sello personal con ida, incluso de paso; o la ruta terminada por un grupo en el
    que estaba: tramo propio `terminado`/llegada del grupo después de `unido`). Caminata y carrera de la misma ruta = 1.
  - camino: lugares de `puntos` alcanzados (`PasoLugar` propio, personal o de grupo).
  - Hoy `PasoLugar` y el sello `g<id>` piden ≥ 1 km: quitar ese mínimo en los dos (decisión de Pedro). Prueba que falle
    primero: miembro con 0 km recibe su lugar, su cosa, su sello de grupo y su punto.
- `calificados` usa `motor.debidos(zona, puntos)` en vez de km; `sello_oro` igual. Lo ya ganado se respeta (`revisar`
  nunca borra; si alguien ya tiene premios de más por la regla vieja, simplemente no recibe nuevos hasta alcanzarlos).
- Sin ritmo ni regla de transición: `revisar` guarda lo que toque en cuanto toca (ver Simplificación).
- Mi monito: «te faltan N km» → «Te faltan N rutas» / «Te faltan N lugares» (i18n es/en; `site/i18n` regenerado).
- Dejar `PremioKm` y sus recibos sin usar (no borrar tablas); `premios-reporte` del CLI pasa a contar puntos.
- Sube `VERSION` de `site/sw.js` si cambió algo del sitio.

**R4. Versión caminata en el motor (sin pantalla). ✅ hecha (2026-12-21): derivadas en `rutas_caminata`/`grupo_caminata`, `tests/test_viaje_caminata.py`.**
- Diseño: la versión caminata es **otra ruta derivada**, generada por el lector a partir del yaml: id `<id>__caminata`,
  mismos lugares e ids de lugar, km de cada parada × ¼, total redondeado (a 5 km si < 100, a 10 km si ≥ 100; las paradas
  en proporción y nunca dos en el mismo km ni fuera de orden). Así tramos, sellos, `PasoLugar`, sellos de paso y regreso
  funcionan sin cambiar su lógica: solo cambia el id de ruta.
- `buscar_ruta`, `ruta_de`, `rutas_que_completa` reconocen las derivadas; sello de paso dentro de la misma versión.
- Para el contador (R3): `<id>__caminata` cuenta como `<id>`.
- Pruebas: derivadas de todas las zonas, redondeo, orden de paradas, regreso, sello de paso caminando, contador.

**R5. Versión caminata en la web y el sitio. ✅ hecha (2026-12-21): `version=correr|caminar` en los dos «elegir», selector «Corriendo | Caminando», renglón «<ruta> · versión caminata», sello caminando en el pasaporte, muestra en `/diseno`.**
- `POST /api/viaje/elegir` y `/api/grupos/<id>/viaje/elegir` aceptan `version=correr|caminar` (default correr); se elige al
  empezar y no se cambia en camino (400); para cambiar: abandonar (y empezar de cero en la otra versión).
- Pantalla: selector «Corriendo | Caminando» junto a «Empezar» (altura fija), la ruta muestra sus km reales (nunca los de
  la versión corriendo) y un renglón «<ruta> · versión caminata». Pasaporte: sello caminando con su propio dibujo/color
  (tokens), «×N» igual. `docs/CONTRATO_APP.md` si cambia algo que lean las apps. i18n, `VERSION`, `/diseno` con muestra.
- Pruebas de rutas HTTP con `web_ctx` y `tests/test_pantallas_node.py`.

**R6 (futuro). Tipo `secciones`**, cuando exista una zona así: viaje por secciones seguidas que empiezan donde te
quedaste; personal y de grupo, avances distintos.

## Decisiones de Pedro sobre las preguntas (2026-12-21)

1. (R2) Las rutas largas se quedan **iguales** (mismo recorrido, mismos lugares, mismo id): solo se **bajan sus km** a
   ≤ 600, con las paradas en proporción. Es una simulación. Si en producción algún grupo va en ellas, avisar a Pedro
   antes (con la ruta más corta podrían llegar de golpe).
2. (R1) Salas a 47 km está bien: 3 semanas corriendo solo es aceptable (la app es social). La prueba usa ≤ 3.5 semanas.
3. (R3) **Se quita el mínimo de 1 km en todo**: contador de premios, cosas del vestuario (`PasoLugar`, `pasos_por_lugar`)
   y sello de grupo `g<id>`. Todo cuenta desde que entras al grupo.
4. ~~(R2) Acortar rutas personales de Yucatán~~: ya no hace falta (ver Simplificación).

## Simplificación (Pedro, 2026-12-21, tras la revisión de producto)

Pedro quiere las reglas de negocio más sencillas posibles. Cambia lo de arriba así (el texto de arriba ya lo refleja):

- **Una sola regla de premios en toda zona**: puntos 1, 2, 3 = bailes 1, 2, 3; punto 4 = mascota. Se quita la tabla
  «todas menos 2 si hay más de 6». Con eso Yucatán pasa la prueba de grupo de 3 (~10.6 semanas) sin acortar rutas personales.
- **Sin freno de ritmo**: nada de «un baile por semana» ni «mascota 2 semanas después».
- **No se arregla**: grupos mezclados (corren y caminan) ni el atajo de elegir caminata corriendo; entrar a un grupo justo
  antes de que llegue; el tipo `secciones` (ni se valida hasta que exista una zona).
- **Sin regla especial el día del cambio** (R3): Pedro cree que nadie está cerca de un premio por km; lo ya ganado se respeta.
- Sigue igual: tope de 6, rutas de grupo ≤ 600 km, caminata a ¼, sello dorado con todas las rutas.
