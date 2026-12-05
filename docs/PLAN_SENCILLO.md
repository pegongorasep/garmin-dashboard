# Plan: modo sencillo (caminar con amigos)

Boceto aprobado: https://claude.ai/artifact/E2VE6eNYs5bTy9iM9oonL9 (6 pantallas). Decidido con Pedro el 2026-12-05.

## Qué es

Una forma más simple de usar la web para quien solo quiere el viaje de grupo (por ejemplo, adultos de unos 60 años
que caminan). Sin plan, sin progreso, sin InBody, sin métricas. El viaje del grupo es el centro.

## Decisiones

- **Quién**: toda cuenta nueva, al terminar su primer `/perfil`, ve «¿Cómo quieres usar Ahí la Llevas?»:
  «Caminar con mis amigos» (sencillo) o «Entrenar y ver todo» (completo). Las cuentas que ya existen siguen en
  completo y no se les pregunta.
- **Dónde se guarda**: `usuarios.uso` (ya existe, nadie lo usa): `"sencillo"` = modo sencillo; cualquier otro valor
  (None, «cuerpo») = completo. Sin migración para el modo.
- **Tamaño de letra** (solo en sencillo): justo después de elegir sencillo, «¿Cómo lees mejor?» con tres ejemplos
  escritos en su tamaño: Normal, Grande (elegido de entrada) y Muy grande. Se cambia en el ☰ («Tamaño de letra»).
  Se guarda en la cuenta: columna nueva `usuarios.letra` (None = normal | `grande` | `muy_grande`), migración `0044`.
  Toda la pantalla crece junta (letra, botones, monitos) con `zoom` de CSS sobre el contenido: Grande = 1.2,
  Muy grande = 1.4. En modo completo no se aplica nunca.
- **Una sola pantalla, sin barra de pestañas** (decidido el 2026-12-05: Viaje y Grupos se parecían demasiado). Ruta de
  entrada `#viaje`. Hoy, Plan, Progreso y Juntos no tienen pestaña; `#hoy`, `#plan` y `#progreso` mandan a `#viaje`.
  Siguen abiertas, porque se llega desde la pantalla: `#juntos/<id>` (página del grupo), `#juntos/<id>/viaje` (mapa y
  pasaporte del grupo) y el mapa personal (`#viaje/mio`, alias del `#progreso/viaje` de hoy).
- **La pantalla** (de arriba a abajo):
  1. Botón principal «Anotar caminata» (una sola vez: una caminata avanza todos los viajes).
  2. **Una tarjeta por cada viaje**: cada viaje de grupo (nombre del grupo, ruta, monitos con `tarjetaMonitosGrupo`,
     «Rumbo a X · faltan N km», línea de ciudades con `tarjetaCamino`, ligas «Ver mapa y pasaporte ›» y «Ver grupo ›»)
     y, si la persona tiene uno en camino o recién llegado, su **viaje personal** (la tarjeta de Hoy de hoy, con «Ver mapa ›»).
     Orden lo decide Python (`ui.sencillo.viajes`): en camino con actividad más reciente primero, luego recién llegados,
     al final grupos sin ruta (quien administra ve «Elegir ruta», los demás «Todavía no eligen ruta»).
  3. «Lo que hicieron tus amigos»: el feed completo de todos sus grupos, con reacciones y comentarios (el de Juntos).
  4. Al final, en chico: «Crear un grupo», «Unirme con una liga» y, si no tiene viaje personal en camino, «Empezar mi
     viaje» (abre el mapa personal para elegir país y ruta, como hoy).
  Sin ningún grupo ni viaje: estado vacío «Pide a tus amigos la liga de su grupo» con las tres opciones de abajo.
- **Anotar caminata**: página propia `/caminata/nueva` (Jinja) con ¿Cuándo? (Hoy · Ayer · Otro día), km y tiempo
  (h y min). Guarda una `ActividadManual` de tipo `caminar` con la validación de `web/manual.py`. Antes de guardar dice
  «Tu grupo verá: “Tú caminaste 3.2 km”». Al guardar regresa a `/#viaje` (el monito ya corre solo con km nuevos).
- **☰ en sencillo**: Tu perfil, Tamaño de letra, Notificaciones, Quiero entrenar (pasa a completo, sin borrar nada),
  ¿Tienes reloj Garmin? (`/bienvenida`), Instalar, Salir. **☰ en completo**: lo de hoy más «Solo caminar con amigos».
- **Avisos al grupo** (tipo de notificación nuevo `grupo`, con su interruptor en `/notificaciones`; llega a los dos
  modos):
  - «Ana caminó 3.2 km» (o «corrió») cuando alguien anota a mano o le llega de Garmin una caminata o corrida.
    Si varias personas del grupo lo hacen el mismo día, el aviso se reemplaza en el teléfono (mismo `tag`
    `grupo-<id>-<fecha>`) por uno que las junta: «Ana y Lupe caminaron hoy 7 km entre las dos».
  - «¡Pasaron por San Romao!» cuando los km del grupo cruzan una ciudad, y «¡Llegaron a Santiago!» al llegar.
  - Nunca a quien hizo la actividad, ni a quien tiene el grupo en pausa, ni si la persona no comparte actividades.
  - Nada de «voy a caminar».
- **Coach y MCP**: el sitio del coach (`/a/<id>/`) siempre es completo. El MCP no cambia.
- Sin cambios a `stable` (no se tocan motor.yml, subir.py, garmin_connect.py ni paquete.py).

## Fases (un commit por fase)

### S1. Modo y letra en la cuenta
- Migración `0044_letra.py`: `usuarios.letra` (String(12), nullable). `web/modelos.py`. `uso` ya existe.
- `web/modo.py` (router): `GET/POST /modo` (la pregunta; `siguiente` opcional) y `GET/POST /letra` (los tres tamaños).
  `POST /modo` con `uso=sencillo|completo`; elegir sencillo la primera vez lleva a `/letra`, luego a `/instalar?siguiente=/`.
  Cambiar desde el ☰ regresa a `/`. Plantillas `modo.html` y `letra.html` (botones grandes, como el boceto).
- `web/perfil.py`: la primera vez, después de guardar, va a `/modo` en lugar de `/instalar`.
- `web/calculo.py`: `menu_de(idioma, modo)` según el modo (ver Decisiones); `sitio.data_de` agrega fuera de la caché
  `ui.modo` (`sencillo`|`completo`) y `ui.letra` solo para la propia persona; el coach siempre recibe completo.
  `dashboard/validar.py` los acepta.
- `web/cuenta.py`: `letra` en «descargar mis datos».
- i18n es/en de todo. Pruebas `tests/test_web_modo.py`: cuenta nueva ve la pregunta; cuenta vieja no; cambiar de modo
  ida y vuelta; letra inválida cae a None; el coach recibe completo; `ui.modo` ausente = completo.

### S2. El sitio sencillo
- `vistas.js`: con `ui.modo === "sencillo"` no hay barra de pestañas; la ruta de entrada es `#viaje`; `#hoy`, `#plan`
  y `#progreso` mandan a `#viaje`; `#viaje/mio` abre el mapa personal.
- Python arma `ui.sencillo` {viajes: [{tipo: grupo|personal, grupo_id?, estado: en_camino|llego|sin_ruta, admin?}] en orden, puede_empezar (sin viaje personal en camino)} (`calculo`/`viaje_grupo`, fuera de
  la caché, solo en el `data.json` propio; lista blanca en `validar.py`).
- `site/vista_sencillo.js` (archivo nuevo: `ESTATICOS_SITE`, `index.html`, `catalogo.html` si aplica) pinta la pestaña
  Viaje reutilizando `tarjetaMonitosGrupo`, `tarjetaCamino` y el feed del grupo (`/api/juntos/feed` filtrado al grupo;
  si hace falta, un parámetro `grupo=` en la API con `permisos`).
- Letra: `index.html` y `base.html` (Jinja) ponen `data-letra` en `<html>` desde la cuenta solo en sencillo;
  `styles.css`/`paginas.css`: `[data-letra=grande] #app { zoom: 1.2 }` y `muy_grande` 1.4 (también en las páginas
  Jinja). Revisar que `monitosCaben` (ResizeObserver) y el piquito de `viaje_hoy.js` midan bien con zoom.
- Altura fija: la tarjeta del viaje reserva su lugar; elegir nada cambia alturas.
- Sube `VERSION` de `sw.js` y las aserciones (`test_autorizar.py`, `test_web_version.py`).
- Pruebas: `ui.sencillo` con varios grupos (orden), sin ruta, sin grupo, lista blanca, tabs (prueba de JS si existe el patrón; si no, de Python).

### S3. Anotar caminata
- `GET/POST /caminata/nueva` (en `web/actividad_web.py` o `web/caminata.py`), plantilla `caminata.html` como el boceto:
  días en botones grandes, km y h/min con teclado numérico, «Tu grupo verá…», Guardar (`data-un-envio`). Valida con
  `manual.py` (tipo `caminar`); errores por campo con i18n. Solo la propia persona (sin `/a/<id>`).
- El botón «Anotar caminata» de la pestaña Viaje lleva aquí.
- Pruebas: guarda, errores (km vacío, 0, más de 100; tiempo 0), «Otro día» con fecha, no se puede del futuro.

### S4. Avisos al grupo
- `push.TIPOS` + `grupo`; interruptor en `/notificaciones` (plantilla e i18n).
- `web/avisos.py`: `actividad_grupo(db, settings, u, actividades)`: para cada grupo sin pausa de `u`, a cada otro miembro
  que comparte grupo y quiere el tipo: texto del día juntando a quienes caminaron/corrieron hoy (de la base, no del
  aviso anterior), `tag` `grupo-<id>-<fecha>`, `clave` para no repetir la misma actividad. Lo llaman el guardado de
  `/caminata/nueva`, el de `/actividad/nueva` (solo caminar o correr) y `corrida_llegada` (Garmin).
- Ciudades: comparar la posición del viaje del grupo antes y después de los km nuevos (`viaje_grupo` / `viaje.py`);
  si cruza una parada, «¡Pasaron por X!»; si llega, «¡Llegaron a X!» (`tag` `grupo-<id>-lugar`). Una sola vez por lugar
  (clave `grupo:<id>:<ruta>:<sentido>:<lugar>`).
- Nunca lanza, nunca frena el guardado (lo de la red después de `db.commit()`, tope de 3 s como los demás).
- Pruebas con `app.state.mandar_push`: texto de uno, de dos juntas, no al autor, no en pausa, no sin compartir,
  cruce de ciudad una sola vez, llegada.

### S5. Revisión final y documentación
- AGENTS.md (mapa: `web/modo.py`, `vista_sencillo.js`, columna `letra`, tipo `grupo`; «hoy la última es `0044`»),
  `docs/README.md`, versión de `sw.js` si cambió algo más.
- Pruebas completas (`-n auto`), `ruff`, `validar.py`.
