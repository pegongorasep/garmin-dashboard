# Plan: Viajes primero (2026-12-17)

Hecho 2026-12-17: V1–V8 completos (V8d: textos sin uso y documentación al día; este plan pasó a `docs/historial/`).

Acordado con Pedro el 2026-12-17. Interruptor: solo admins (Pedro es el único) y cuentas de prueba. Boceto aprobado: artifact «Así quedaría Viajes»
(https://claude.ai/artifact/VPKyBH482HE99HsX9nsPu4). Dos pestañas: **Viajes** (junta Hoy y Grupos) y **Entreno**
(Semana · Plan · Progreso · Cuerpo).

## Reglas para todas las fases

- **Se reusan las piezas que ya existen; no se reescriben.** Cada fase mueve, esconde o achica algo que ya funciona
  (`renderSencillo`, `tarjetaCamino`, `tarjetaMonitosGrupo`, el chat de `vista_grupo.js`, `pasaporteNodo`, `renderHoy`,
  `renderPlan`, `renderProgreso`, `cargarPersona`…). Si algo parece pedir una pieza nueva, primero se busca la vieja.
- **Interruptor.** Hasta la fase V7 todo lo nuevo sale solo a quien tenga el interruptor (`web/interruptor.py`,
  ver V1). Sin interruptor la app se ve exactamente como hoy (las pruebas actuales pasan sin tocarlas).
- Lo que se muestra lo decide Python; el JS solo pinta. Textos por i18n (es y en). Altura fija. Sin librerías.
- Cada fase: un commit, `VERSION` de `site/sw.js` sube en uno (y sus aserciones en `tests/test_autorizar.py` y
  `tests/test_web_version.py`), pruebas completas con `set -o pipefail`, `git pull --rebase` antes del push.
- Rutas: se quedan los hash de hoy (`#hoy`, `#plan`, `#progreso`, `#progreso/cuerpo`, `#juntos/<id>`,
  `#juntos/<id>/chat`, `#juntos/persona/<id>`, `#viaje`, `#viaje/mio`, `#monito`); así las notificaciones y ligas
  viejas siguen sirviendo. Lo que cambia es qué pestaña se enciende y qué se muestra.
- `tests/test_pantallas_node.py`: cada fase agrega sus rutas con una cuenta de prueba con interruptor.

## V1 · Interruptor, dos pestañas y rutas

**Python.**
- `web/interruptor.py` (nuevo, se borra en V8): `def viajes(usuario) -> bool`. Es el único lugar que decide.
  Regla durante la prueba: `usuario.es_admin or auth.es_correo_prueba(usuario.correo)`.
- `calculo.ui_modo` agrega, fuera de la caché, `ui.nav = "viajes"` a quien tenga interruptor.
- `sitio.py` pone `<main data-nav="viajes">` para que la barra no parpadee antes del `data.json`.
- `ui.entreno` (bool, en `primer_inicio.vacios` o junto a `hechos`): `hechos.plan` o al menos una actividad que no sea
  caminar (de Garmin o a mano: correr, gym, CrossFit, bici…). Quien solo camina no tiene Entreno (decidido con Pedro).
- La parte **Plan** de Entreno solo sale con plan (`hechos.plan`). Sin plan, el segmento es «Semana | Progreso | Cuerpo»,
  `#plan` manda a `#hoy` y el plan se hace desde «Hacer un plan para correr» del ☰ (V6).
- Al coach (`pref`): ni `ui.nav` ni Viajes; ve como hoy.

**JS (`vistas.js`).**
- `navViajes()` lee `ui.nav` (antes del `data.json`, `data-nav`).
- `tabsDef`: con `navViajes()` son **Viajes** (`#viaje`) y **Entreno**. Entreno abre el último segmento visto
  (de entrada `#hoy`) y queda encendida cuando la vista es hoy, plan o progreso.
- Sin `ui.entreno`: no hay barra (como el modo sencillo hoy) y `#hoy`, `#plan` y `#progreso` mandan a `#viaje`.
- Inicio = `#viaje`. `#juntos` (la lista) manda a `#viaje`. `#progreso/viaje` manda a `#viaje/mio`. `rutaPrevia` arranca
  en `#viaje`.
- **Segmento de Entreno:** un `DS.segmento` «Semana | Plan | Progreso | Cuerpo» arriba de `vista-hoy`, `vista-plan` y
  `vista-progreso`. Cada opción cambia el hash (`#hoy`, `#plan`, `#progreso`, `#progreso/cuerpo`). Con `navViajes()`,
  el segmento propio de Progreso (`#prog-subtabs`) no se pinta.
- `#viaje` pinta por ahora `renderSencillo()` tal cual, pero sin la sección del feed de amigos.

**Pruebas.** Cuenta con interruptor y plan: `#viaje` y los cuatro segmentos. Cuenta con interruptor y sin
plan ni corridas: sin barra, `#hoy` manda a `#viaje`. Cuenta sin interruptor: igual que hoy.

## V2 · Lo de arriba de Viajes y la línea de hoy

**Python.**
- `ui.hoy_linea` (fuera de la caché, solo con interruptor y plan): `{texto, estado}`. Los estados son:
  - `toca`: «Hoy te toca 40 min suaves · ≈ 5 km para tus 3 viajes»;
  - `descanso`: «Hoy descansas»;
  - `hecho`: «Listo por hoy ✓».

  Si un viaje en camino llega a su siguiente ciudad con esos km, se agrega «…y Los Madrugadores llegan a Chichén
  Itzá». Sale de la sesión de hoy que ya arma el motor y de `falta.km` de `ui.viaje` / `ui.viajes_grupo`.
- La url del «+»: `ui.primer_inicio.registrar`. Ya existe; solo se revisa que venga a todos los que pueden anotar.

**JS.** Arriba de `#viaje`, en este orden:
1. el saludo (`saludoHoy`) con el «+» a la derecha;
2. `avisoKeyRechazada()`;
3. `invitaciones().arriba`;
4. `tarjetaTuSemana(d)`;
5. `tarjetaResultadoCarrera(d)`;
6. la línea de hoy (toca → `#hoy`).

Al final de Viajes va `invitaciones().abajo`. Quien no tiene `ui.entreno` ve además el botón grande «Anotar caminata»,
que ya existe en `renderSencillo`.

En Entreno › Semana (`renderHoy` con `navViajes()`) ya no salen:
- `tarjetaViajeHoy` y `tarjetasViajeGrupo`;
- `tarjetaTuSemana`; en su lugar queda `resumenSemanaPasada`;
- `tarjetaResultadoCarrera`;
- las invitaciones.

La cuenta regresiva, el aviso de zonas y el de repetir se quedan en Semana. En `renderHoySinPlan` pasa lo mismo.

## V3 · Chat chiquito en las tarjetas

**Python.**
- `GET /api/grupos` agrega a cada grupo `chat: {ultimos: [...2 mensajes armados con chat._armar...], sin_leer}` (una
  consulta por grupo, máximo 2 filas; los grupos son pocos). Solo con interruptor; sin él, la respuesta no cambia.
- Orden (`viaje_sencillo.armar`): todos los grupos por **actividad de los últimos 7 días** (actividades de los
  miembros no pausados, de Garmin y a mano, de cualquier tipo, más mensajes de persona del chat; `actividad_grupos`,
  consultas agrupadas); desempate lo más nuevo (actividad o mensaje) y luego el nombre. El estado del viaje ya no manda.
  **Tu viaje siempre al final**.

**JS.**
- `DS.chatChico` (en `componentes.js`/`.css`, también en `/diseno`) tiene altura fija con **dos renglones** y debajo
  «Abrir chat · N nuevos» y el campo para escribir.
- Los avisos automáticos se pintan con `DS.chatAuto` (tarjetita, con su reacción) y los de persona como burbuja de una
  línea con `…`.
- Al enviar se usa el mismo `POST /api/grupos/<id>/chat`: el mensaje entra abajo, el más viejo sale y la altura no
  cambia.
- Tocar los mensajes o «Abrir chat» lleva a `#juntos/<id>/chat`. Tocar el nombre o el mapa lleva a `#juntos/<id>`.
  Tocar un monito o una carita lleva al perfil.
- Se pone en cada tarjeta de grupo de `sencilloTarjetaGrupo`, también en los grupos sin viaje.
- Ver el chat chiquito no cuenta como leído; contestar o abrir el chat completo sí (`/chat/leido`, como hoy).
- **Puntito:** la pestaña Viajes lleva punto cuando algún grupo tiene `sin_leer > 0` y estás en Entreno. Reusa
  `punto`/`nuevo` de `DS.tabs`.

**Pastillas abajo** (decidido con Pedro 2026-12-17: con varios grupos Viajes era muy largo y no se veía dónde empieza y acaba cada uno).
- Arriba sigue lo de siempre (saludo, avisos, Tu semana, resultado de carrera, línea de hoy); debajo solo se pinta **la tarjeta
  del elemento elegido** (grupo o Tu viaje), más «Anotar caminata» si aplica e invitaciones abajo.
- Una fila fija de pastillas (`DS.pastillas`, `#pastillas` encima de la barra de pestañas o al fondo si no hay barra), una por
  elemento de `ui.sencillo` en el orden de Python (más activo primero, Tu viaje al final). Desliza a los lados; la elegida va
  rellena sin cambiar de tamaño; punto en las de grupo con `sin_leer > 0`. Con un solo elemento no hay fila. Sin tope de grupos.
- Ruta: `#viaje` = la última elegida (sessionStorage) o la primera; `#viaje/g/<id>` = ese grupo (id que no existe: la primera);
  `#viaje/tu` = Tu viaje; `#viaje/mio` sigue siendo el mapa grande. Cambiar de pastilla usa `history.replaceState`.
- Orden manual de las pastillas: después, si hace falta.
- El diseño de las pastillas no convenció (la idea sí: abajo, cerca del pulgar): lo reemplazan las tarjetitas (sección siguiente).

**Tarjetitas para cambiar de grupo** (decidido con Pedro 2026-12-17; sustituye a `DS.pastillas`, ahora `DS.selectorGrupos`, contenedor `#selector-grupos`).
- Misma fila fija abajo y mismo comportamiento (tocar elige, `replaceState`, recuerda la última, puntito de no leídos, «Tu viaje» al final,
  la elegida se desliza a la vista), pero con tarjetitas de 128 px de ancho y alto fijo, scroll-snap, radio 16, borde de 2 px transparente;
  la elegida = borde de acento y fondo suave, sin cambio de grosor. Sin barra de avance.
- Tres renglones de una línea con «…»: nombre del grupo; destino y avance («Oaxaca · 42 %», «Ya llegaron», «Sin ruta aún»; Python los decide en
  `ui.sencillo[].linea` con `viaje_sencillo.linea_grupo`, claves `viaje.tarjetita.*`); y las caritas.
- Caritas: `GET /api/grupos` › `caras` {caras: [{foto, color, iniciales}], mas} (solo con el interruptor de Viajes). Son los miembros sin pausa
  SIN quien mira, hasta 3 (`grupos.CARAS`), elegidos con `dashboard.viaje.peloton` (más km de la semana, con foto, alfabético) y pintados
  en ese orden; `mas` = los que no caben («+N»). Foto o iniciales con el color del viaje del grupo. Nunca nombres completos; el `data.json` solo
  lleva el renglón de texto. «Tu viaje» lleva el ícono de globo en vez de caritas.
- Las ranuras de los tres renglones existen siempre (las caritas llegan con la lista de grupos): la altura no cambia al llegar los datos.

**Todo el grupo en su tarjeta** (decidido con Pedro 2026-12-17: con las pastillas, la página del grupo sobra).
- La tarjeta del grupo elegido en Viajes trae, en orden: nombre y monitos; la tarjeta lineal del viaje (abre el mapa); el chat
  chiquito; «Esta semana» (`tarjetaMiembro` de cada quien, abre su página) y «Últimas corridas», **ambas cerradas** al entrar
  (`DS.desplegable` con resumen corto en el título); al pie «Ajustes del grupo · Invitar» si es admin.
- Se quita «Ver grupo». `#juntos/<id>` (con interruptor) se vuelve `#viaje/g/<id>` (`replaceState`): ligas viejas y avisos caen ahí.
- Páginas aparte que se quedan: chat completo (`#juntos/<id>/chat`, «←» regresa a `#viaje/g/<id>`), mapa del grupo, persona,
  todas las corridas y los ajustes del grupo.
- Chat chiquito: **4 mensajes** (antes 2), con su altura reservada para 4.
- Chat chiquito expandible (2026-12-17): «Ver más» o tocar los mensajes lo expande en su sitio a una altura fija de 12 renglones con scroll propio, los
  últimos 20 mensajes (mismo `GET /api/grupos/<id>/chat?previa=1` del chat completo, sin endpoint nuevo) y pegado al final; «Ver menos» lo regresa. «Abrir chat» sigue
  abriendo el completo. El estado vive en memoria por grupo (`expandidoChico`) y sobrevive repintados. Solo expandir/colapsar cambia la altura.
- La tarjeta lineal dentro del grupo va sin monitos (`tarjetaCamino({..., monitos: false})`; los grandes de arriba ya son ellos): sin corredor ni piquito,
  la línea sube y el dibujo mide 82 px en vez de 118 (`.vr-sin`, `Y_SIN` en `viaje_hoy.js`). Los demás usos no cambian.

## V4 · Dentro del grupo y chat completo

- `#juntos/<id>` (con interruptor) ya no tiene el segmento Grupo | Chat. El orden queda así:
  1. encabezado con el nombre;
  2. `tarjetaMonitosGrupo`;
  3. chat chiquito (el mismo de V3);
  4. `tarjetaViajeGrupo` (mapa con ciudades);
  5. «Esta semana»: las `tarjetaMiembro` de hoy;
  6. `tarjetaCorridasGrupo` («Últimas corridas», con reacciones y comentarios), igual que hoy;
  7. al pie, «Ajustes del grupo · Invitar» (`admin_url`).
- `#juntos/<id>/chat`: el mismo panel de chat de hoy, a pantalla completa, con «← <grupo>» que regresa a donde venías
  (Viajes o el grupo). El botón de silenciar se queda en su encabezado. Se reusa `grupoMontar`/`grupoVerPanel`; solo se
  quita el segmento y se cambia el «volver».
- El botón «Todos» (lista de grupos) se cambia por «← Viajes».

## V5 · Tu viaje y pasaporte

- `#viaje/mio` (`renderSencilloMio`): el mapa grande y el pasaporte, con «← Viajes».
- Python marca en el pasaporte `por_ganar`: solo los huecos de rutas que van en camino, sean tuyas o de tus grupos. El
  resto sale en «Ver todos los sellos (N) ›», que expande debajo (abrir/cerrar; nada más cambia de alto).
- Ya no hay Progreso › Tu viaje para quien tiene interruptor.

## V6 · Menú ☰, Ajustes y primer inicio

- `menu_de(idioma, "viajes")`:
  - Tu perfil, Ajustes, Notificaciones, Mi monito;
  - «Hacer un plan para correr» (`/plan/nuevo`), solo sin plan;
  - Aprende, Instalar app, Salir;
  - más el bloque de admin de siempre.
- **Letra para todos los que tienen interruptor:**
  - `deps.actual` y `sitio.py` aplican `data-letra` también a ellos;
  - `/ajustes` lleva un renglón «Tamaño de letra» que va a `/letra`.
- **Primer inicio:** `perfil.py` manda a `/instalar?siguiente=/` (sin `/modo`) a quien tenga interruptor. No se hace
  ninguna pregunta.

**→ Rondas de ajuste en el teléfono de Pedro.** Cada cosa que no le late es un commit chico.

## V7 · Pasar a todos

- `interruptor.viajes` regresa `True` para todos. Quien estaba en modo sencillo queda en Viajes sin Entreno (si no
  tiene plan ni corridas) y conserva su letra.
- Se publica y Pedro revisa con una cuenta suya y una de prueba de quien solo camina.
- Hecho 2026-12-17 (v275): `interruptor.viajes` regresa `True`; los `if` siguen hasta V8.

## V8 · Limpieza (obligatoria)

Se borra todo lo viejo; nada queda detrás de un interruptor.

- **Interruptor** (hecho 2026-12-17, V8a, v276; sin Viajes quedan el coach y el build local: `conViajes()` en `vista_sencillo.js`, solo Entreno):
  - se borran `web/interruptor.py`, `ui.nav`, `data-nav`, `navViajes()` y cada `if` que los usaba;
  - **prueba nueva** `tests/test_sin_interruptor.py`: falla si existe `web/interruptor.py` o si aparece `interruptor`,
    `data-nav` o `navViajes` en `web/` o `site/`.
- **Modo sencillo:**
  - se borran `/modo` (rutas y `modo.html`), `ui.modo`, `data-modo`, `sencillo()`, `rutaSencillo` y el menú «sencillo»;
  - también la cuenta «sencillo» de `/admin/uso` y el caso sencillo de `avisos.py`;
  - `modo.py` se queda solo con `/letra` (renombrado `letra.py`);
  - `vista_sencillo.js` → `vista_viajes.js` y `viaje_sencillo.py` → `viajes_orden.py`;
  - migración que borra `usuarios.uso`, con el cambio en `cuenta.py`.
- **Pestañas viejas** (hecho 2026-12-17, V8c, v278; migración 0051):
  - fuera la pestaña Grupos (`hayGrupos` en `tabsDef`) y la lista `#juntos` con su feed (`pintarListaGrupos`,
    `pintarFeed` de la lista, `/api/juntos/nuevo`, `/api/juntos/visto`, la columna `usuarios.juntos_visto` con su
    migración);
  - fuera las tarjetas de viaje y Tu semana en Hoy, el segmento Progreso › Tu viaje y el segmento Grupo | Chat.
- **Textos:** se borran las claves i18n que ya no usa nadie.
- `AGENTS.md` y `docs/DETALLE_MODULOS.md` quedan al día y este plan pasa a `docs/historial/`.
- Build local de Pedro (`run_local.sh`): sin datos de viajes, la app abre directo en Entreno.

## «Cómo va cada quien» (2026-12-17)

- Sustituye a «Esta semana» en la tarjeta del grupo de Viajes: va al final (después de «Últimas corridas», antes del pie de ajustes), cerrada, con resumen
  «N personas · X km juntos». Abierta: una fila fija por miembro (avatar, nombre y a la derecha hasta dos renglones: «14.2 km · 2 gym · 1 CrossFit»,
  «Aún nada esta semana» o «En pausa»). Orden: km, sesiones, nombre.
- Python (`grupos_resumen.cada_quien`) arma `cada_quien` en `GET /api/grupos/<id>` solo con el interruptor; sale de las tarjetas ya con privacidad
  (quien no comparte actividades va solo con nombre y avatar). La página vieja `#juntos/<id>` y `grupoTarjetaMiembro` no cambian.

## C1 · Chat chiquito con burbujas (2026-12-17)

- `DS.chatChico` va en una caja con fondo de acento suave (`color-mix` del acento al 14 % sobre `--surface`) y aro interior de acento al 25 %; sin línea arriba.
- Encabezado de 44 px: «Chat del grupo», globito redondo de 22 px con solo el número de nuevos (aria-label «N mensajes nuevos», `sitio.chico.nuevos`), botón de ícono
  `expandir` (abre el chat completo) y flecha (`flecha-abajo`) que expande/colapsa con `aria-expanded` y gira 180° en 220 ms (sin movimiento con reduced-motion).
  Se quitaron los botones «Abrir chat» y «Ver más» del pie. Sin caritas en el encabezado.
- Mensajes como burbujas: de otros a la izquierda con carita y nombre chico arriba; los tuyos a la derecha con acento. Renglones de 3.5em, una línea con «…».
- Cerrado muestra los **últimos 3** (el servidor sigue mandando 4; basta con el recorte del JS). Abierto: hasta 20 con scroll propio, pegado al final.
- La caja para escribir ya existía (`chatCaja`), se queda abajo.


## H · Caritas junto al nombre que se abren en monitos con sus km (2026-12-17)

- Sustituye a «Cómo va cada quien» (se quitó, junto con `cada_quien` de la API y sus textos). Cabecera fija de 44 px: nombre, caritas apiladas (`DS.carasGrupo`,
  las mismas del selector; hueco reservado) y flecha de 44 px (`aria-expanded`, «Ver al grupo» / «Ocultar al grupo», gira 180°). Tocar caritas o flecha abre/cierra.
- Panel cerrado de inicio (estado en memoria por grupo, `abiertoGrupo`); se anima con `grid-template-rows` 0fr→1fr en 260 ms (sin movimiento con reduced-motion) y las caritas se desvanecen.
- Dentro: TODOS los monitos (`tarjetaMonitosGrupo(g, {todos: true})`) en cuadrícula con varias filas, con su ropa; cargan y «llegan corriendo» la primera vez que se abre (`fila.abrir()`).
  Bajo el nombre, dos renglones reservados: «14.2 km» y «3 sesiones» (o «Aún nada esta semana» / «En pausa»; sin líneas si la persona no comparte actividades).
- Python: `grupos_resumen.semana_monitos` da `km`, `ses` y `orden` (km, sesiones, nombre) y `viaje_grupo.monitos(..., semana)` los suma a cada monito, solo con el interruptor.
  Sesiones = corridas de la semana (`semana.corridas`, nuevo en la tarjeta) + otras actividades (`semana.otras`).
