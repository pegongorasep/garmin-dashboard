# AGENTS.md: guía para cualquier agente que llegue sin contexto

## 1. Qué es

- **Ahí la Llevas** (https://ahilallevas.com): web de entrenamiento con datos de Garmin Connect. Cuentas solo por invitación.
- Este repo es el **motor** (Python en `dashboard/` y `plan/`, JS que solo pinta en `site/`) y la **web** (`web/`, FastAPI + SQLAlchemy/Alembic).
- Cada persona tiene un repo-tubo de GitHub (creado desde `plantilla_v5/`) que baja sus datos de Garmin y los sube a la web.
- La web guarda los datos en la base (SQLite en local, Postgres/Neon en producción) y calcula el `data.json` de cada quien al pedirlo.
- Idioma: español en código, comentarios y textos; hay catálogo es/en (`i18n/`).

```
Garmin Connect
  -> repo-tubo de la persona: motor.yml (código en la etiqueta `stable`)
       -> garmin_connect.py  (baja a data/)
       -> scripts/subir.py   (arma el paquete con dashboard/paquete.py, lista blanca por campo)
  -> web: POST /api/tubo/* (token OIDC de GitHub Actions)  [web/tubo.py -> web/datos.py -> tabla datos_garmin]
  -> web/calculo.py (config + plan + datos de la base) -> dashboard/build.py -> data.json (lista blanca)
  -> GET /data.json -> site/*.js lo pinta (app.js, vista_*.js, vistas.js, componentes.js, charts.js)
```

Local de Pedro: `garmin_connect.py` -> `dashboard/build.py` -> `site/data.json` -> `run_local.sh` lo sirve.

## 2. Mapa de módulos

Convención: todo módulo con rutas es `router = APIRouter()` con funciones de primer nivel y dependencias de `web/deps.py` (`get_db`, `actual`, `render`, `formulario`, `campos`, `cuerpo`, `settings`, `doble`; leen `request.app.state`), registrado con `app.include_router(x.router)` en `crear_app()`. Sin `router` = lógica pura o utilería. Única excepción: `mcp_servidor.montar_mcp(app, settings)` (monta una sub-app ASGI en `/mcp` y su lifespan; no cabe en un router).

Imports: siempre de paquete (`from dashboard import metrics as m`, `from plan import pasos`, `from scripts import subir`); nada de `sys.path` ni imports planos. Solo los puntos de entrada que se corren como archivo (`garmin_connect.py`, `reloj.py`, `dashboard/build.py`, `scripts/subir.py`, `scripts/web_local.py`) insertan la raíz del repo en `sys.path` una vez; `pytest` usa `pythonpath = ["."]` (`pyproject.toml`).

### Raíz
- `garmin_connect.py`: descarga historial de la Garmin Connect Personal API a `data/` (lo corre el tubo).
- `reloj.py`: manda entrenamientos al reloj; solo la Mac de Pedro (usa `dashboard/reloj_plan.py`).
- `run_local.sh`: baja datos, construye y sirve en :8000. `Dockerfile`: imagen de la web (sin `data/`, config ni plan personal).
- `config.yaml`, `plan/plan.json`, `plan/inbody.json`, `data/`: archivos personales de Pedro.

### `dashboard/` (motor; funciones puras salvo donde se indica)
- `build.py`: `build`/`_build`/`main`: convierte data/ + plan + config en `data.json` (lista blanca); también escribe `site/i18n/*.json`. Re-exporta `construir/`; el código nuevo importa de `dashboard.construir.*`.
  - `construir/cargar.py`: leer `data/`, el plan y los JSON personales.
  - `construir/comun.py`: `r1`/`r2`, `monday`, `light_on`, `week_assignment`, `rw_json`, fin del plan.
  - `construir/sesiones.py`: pasos, rampas, rachas, estructura de calidad y etiquetas de sesión.
  - `construir/semanas.py`: marcas, semanas del plan y de la vista, resumen de la semana pasada, retomar; `calendario_plan` (`plan.calendario`, un cuadro por semana real, solo si la secuencia no es 1..N; `plan_visible` lo comparte sin fechas).
  - `construir/actividades.py`: corridas, detalle y curva de FC, actividades del día, historial, carreras.
  - `construir/progreso.py`: pruebas, mejora, números, días y detalles.
  - `construir/ui.py`: textos y categorías de la interfaz, eventos del plan, huellas/avisos, titular de hoy.
- `metrics.py`: fachada que re-exporta `metricas/`; sin I/O ni reloj. El código nuevo importa de `dashboard.metricas.*`.
  - `metricas/comun.py`: clasificar actividades, `day_of`, `id_de`, `ZONAS`.
  - `metricas/zonas.py`: zonas de FC, perfil Garmin, minutos por zona, FC máxima. También las zonas que elige la persona sin Garmin (`perfil.zonas` -> `config["zonas_perfil"]`): `validar_zonas` (errores por campo), `normalizar_zonas`, `zonas_de_perfil`, `fc_max_de_perfil`; `ui.zonas_origen` ∈ garmin|edad|reserva|manual|calculadas.
  - `metricas/carga.py`: esfuerzo, RPE, carga de sesión/semana, distribución.
  - `metricas/recuperacion.py`: FC en reposo, HRV, sueño, semáforo, motivos, ayer duro.
  - `metricas/semana.py`: secuencia de semanas, asignar sesiones, tarjeta de hoy, plan vs real.
  - `metricas/corridas.py`: detalle, run/walk, ritmos, deriva, progreso, encadenadas.
  - `metricas/carreras.py`: pruebas, carreras, mejores marcas. `marcar` decide una vez (al inicio de `_build`) qué corrida es carrera (evento de Garmin, día de una carrera agregada con distancia ±10 %, o `corrida.marcas_carrera` a mano); el resto lee `carrera` (`comun.carrera_de`). `es_carrera` (por nombre) queda solo para el tubo.
  - `metricas/inbody.py`: composición y hoja InBody.
- `semanal.py`: cifras de la semana y del plan (cumplimiento, ritmo, volumen, rachas) para Hoy, Plan y Progreso.
- `fechas.py`: `lunes(d)`, única definición del lunes de la semana (`monday` de `construir/comun.py` es alias).
- `ajustes.py`: lee `config.yaml` + `defaults.yaml` y devuelve el dict plano (`cargar_config`, `normalizar_config`).
- `defaults.yaml`: valores por defecto del motor (umbrales, categorías, `sin_plan`).
- `paquete.py`: el paquete que sube cada repo; archivos de `data/` reducidos a lista blanca (ids opacos).
- `validar.py`: revisa `data.json` (claves permitidas/prohibidas, URLs, íconos); también CLI.
- `i18n.py`: catálogo de textos es/en compartido por motor y web (`t`, `tt`, `usar`, `catalogo_sitio`, `escribir_json`).
- `plan_i18n.py`: textos del plan (nombres de sesión, notas de paso) en el idioma en curso.
- `celebraciones.py`: qué logros están a la vista en Hoy (plan, carrera, semana, récord, sesión; hoy o ayer) y la última medición InBody contra la anterior (`data.json` › `celebraciones`); `plan_logrado` es la regla de plan terminado (2/3) que comparte `web/logros.py`. Puro.
- `porques.py`: ligas «¿Por qué?» de la web a Aprende (`data.json` › `ui.porques`, solo con `config["aprende_url"]`): elige la lectura de cada sesión, semáforo, zonas y descarga; todo slug emitido va en `SLUGS` y debe estar en `aprende/temas.yaml`. Puro.
- `cuenta_regresiva.py`: la próxima carrera por venir (renglón con más de 7 días, tarjeta con 7 o menos; se esconde al detectarla o al pasar el día) para Hoy (`data.json` › `cuenta_regresiva`). Puro.
- `viaje.py`: Tu viaje, cuentas puras (`avance`, `llegada`, `reparto`, `recomendada`, `km_tramo`, `ritmo_semanal`, `escenas`/`estado_hueco`, el regreso: `SENTIDOS`, `tiene_regreso` (no en vueltas completas), `al_reves` (la ruta leída del destino al inicio) y `corredor` (`pos` 0–1 sobre el trazo de ida y `mira` der|izq), `peloton` (quiénes corren por un grupo: 6 en escenas y 3 en el mapa (`viaje_grupo.EN_ESCENAS`/`EN_MAPA`), el resto «+N»; cada uno con `turno`: tú, más km (a 1 decimal; menos de 1 km = 0), con foto, alfabético; sale en orden alfabético), `eventos_de_tramo`/`vueltas`/`pasos_por_lugar`); las rutas están en `viaje/<pais>.yaml` (yucatan, holanda; lector `viaje/__init__.py`: `cargar(pais, idioma)`, `ruta_de(..., idioma=)`; `nombre_en`/`dato_en`/6.º elemento de la parada son opcionales y sin ellos sale el español; los ids de ruta no se repiten entre países; cada parada y la salida empiezan con el id fijo del lugar: no se cambia nunca, `buscar_ruta` busca en todos los países). Puro.
- `ayuda.py`: página de ayuda armada con config y plan de cada persona.
- `tipos.py`: catálogo de tipos de entreno y silueta de cada sesión.
- `reloj_plan.py`: arma los entrenamientos del plan en el formato de Garmin (sin red).

### `plan/` (motor de planes v6; solo se genera al crear el plan)
- `motor_v6.py`: genera el plan con las reglas de `docs/INVESTIGACION_PLANES.md`; `secuencia_de` aplica `corrida.saltos`.
- `pasos.py`: piezas básicas (paso = zona + minutos, sesión, versión suave, redondeos); las usan el motor y el editor de sesiones.
- `nivel.py`: nivel de la persona calculado desde sus actividades de Garmin.
- `simulador.py` + `personas.yaml`: personas sintéticas y reglas de seguridad sobre un plan (`python -m plan.simulador`).
- `convertir_viejo.py`: convierte un plan del motor anterior (`plan.json`) al formato v6.
- `plan.example.json`: ejemplo que copia la imagen; `plan.json` e `inbody.json` son de Pedro.

### `web/`
Cuentas y entrada
- `app.py`: `crear_app()` solo configura: settings, `app.state`, middlewares (idioma, cabeceras/`CSP`, gzip por ruta con `sitio.es_comprimible`; el idioma de la cuenta se consulta en un hilo y nunca en rutas estáticas, `sitio.es_estatico`) y `include_router` en orden. Sin rutas.
- `entrada.py`: `/salud`, entrar (código y liga), invitaciones, `/idioma`, `/salir`, `/privacidad`. Rutas. `sitio.py`: `/`, `/data.json`, `/a/<id>/` (sitio del coach), `/i18n/*.json`, `/fuentes`, `/diseno`, `/{archivo}` (estáticos de `site/`, `ESTATICOS_SITE`; siempre al final). Rutas.
- `version.py`: `version_de`/`con_version`/`versionar_html`: `?v=<hash del contenido>` en .js/.css; con la versión correcta `_cabeceras` (`app.py`) responde `immutable` + ETag débil + 304; si no, `no-store`.
- `auth.py`: invitaciones, ligas de entrada, sesiones y CSRF (tokens solo como hash). Lógica.
- `google.py`: login con Google (OIDC + PKCE; sigue exigiendo invitación). Rutas.
- `correo.py`: envío con Resend. `config.py`: `Settings` desde variables de entorno. `db.py`: motor y sesiones SQLAlchemy.
- `deps.py`: dependencias de las rutas con `APIRouter` (`get_db`, `actual`, `render`, `formulario`, `settings`, `poner_sesion`) desde `app.state`. `modelos.py`: tablas. `permisos.py`: `puede_ver`/`puede_editar` y permisos sociales. `errores.py`: errores de formulario con clave i18n.
- `onboarding.py`: guía de Garmin `/bienvenida`. Rutas. `primer_inicio.py`: lo que Hoy ofrece a quien llega sin nada. Lógica.
- `perfil.py`: nombre, apellido y foto. Rutas. `privacidad.py`: versión del aviso y rutas públicas. Constantes.
- `cuenta.py`: descargar mis datos (ZIP) y borrar cuenta. Rutas. `admin.py`: `/admin` (invitaciones y permiso de ver `/diseno`, `usuarios.ve_diseno`; solo admin). Rutas.
- `cuentas_prueba.py`: `/admin/prueba/*`: cuentas `@prueba.test` sin correo real (crear, liga de entrada, llenar con datos inventados, reiniciar, «llega una corrida», completar la semana, InBody nuevo, récord, carrera, terminar el plan, borrar; solo admin y solo `.test`). Rutas. `datos_prueba.py`: genera esos datos; solo lo importa `cuentas_prueba`. Lógica.
- `push.py`: Web Push (N1): cifrado aes128gcm (RFC 8291), VAPID derivado de `SECRET_KEY`, lista blanca de servidores, `notificar(db, settings, usuario, tipo, texto_de, url, tag, clave=None, mandar=None)` (nunca lanza; solo con el interruptor de la cuenta encendido, `usuarios.notificaciones`: None = nunca elegido; interruptor por tipo, dedupe, 3 s de tope; en local no manda), `suscribir` y `liberar` (equipo compartido). Lógica. En pruebas se sustituye con `app.state.mandar_push`.
- `notificaciones.py`: `/notificaciones` (el interruptor «Notificaciones» de la cuenta, la suscripción de cada navegador, interruptores por tipo, «mandarme una de prueba»; JS en `estaticos/notificaciones.js` y `site/notif.js`, que Hoy usa para re-suscribir solo al abrir la app). Rutas. Tablas `suscripciones_push` (ligada a la sesión), `notificaciones_apagadas`, `notificaciones_enviadas`.
- `avisos.py`: N2 y N3, avisos de reacciones, comentarios (`push.notificar_varios`: un solo lote de 3 s) y cambios del coach/IA: `aplicar_cambio` solo anota (`db.info`) y `get_db`/MCP mandan al cerrar la sesión (`enviar_pendientes`; un aviso por atleta cada 10 min); N3 «ya llegó tu corrida» lo llama `tubo.subida` tras guardar (`corrida_llegada`; con una sola corrida que completa una sesión del `data.json` calculado agrega «sesión cumplida», `cumple_sesion`); N4 `semana()`: aviso «Te faltan N sesiones» (solo personas con notificaciones encendidas y suscripción vigente; lee el `data.json` de `calculo.calcular`: plan en curso, sin pausa ni enfermedad/viaje; clave `semana:<lunes>`; devuelve solo cuentas). Lógica.
- `cli.py`: `python -m web.cli crear-admin|invitar|importar|notificar-semana [--ensayo]` (este imprime solo cuentas: los logs de Actions son públicos). `importar.py`: carga los archivos personales de una carpeta a la base.

Conexión con Garmin y GitHub
- `tubo.py`: `/api/tubo/*`: recibe el paquete con token OIDC y da instrucciones al workflow. Rutas.
- `registro.py`: registros técnicos en Cloud Logging: UN renglón JSON a stdout (`severity`, `message`, `tubo` {usuario: id, run_id, evento, campos}); lista blanca por campo con `fullmatch` (`CAMPOS`; lo raro se descarta, nada de texto libre, correo, repo ni mensajes de excepción; la misma lista está en `scripts/subir.py`); nunca lanza ni toca la base. Lo usan `POST /api/tubo/registro` (lo manda el último paso de `motor.yml` con `subir.py registro`, máx. 4 KB, anotado por los pasos en `RUNNER_TEMP/ahi-registro.json`; `garmin_connect.RESUMEN` lleva paso, cuentas, esperas 429/5xx y la última ruta con dígitos vueltos N), `sincronizar` (error, caducada), `tubo` (subida rechazada: solo la cuenta; historial sin GitHub App). Consultar: `gcloud logging read 'jsonPayload.tubo.usuario=<id>' --limit 30 --format=json`. Campo nuevo: agrégalo en las dos listas (`registro.CAMPOS` y `subir.CAMPOS_REGISTRO`). Lógica.
- `tubo.con_reloj(db, ids) -> set[int]`: quiénes tienen alguna subida `ok` (Garmin conectado; una consulta); de ahí sale el booleano `reloj` junto a cada `foto` de corredor (`ui.viaje`, `/api/viaje`, `corredores` del peloton, `monitos`, cabecitas de `ui.viajes_grupo`; no `cabezas` de `grupos.py`). Es lo único que sale: nada más de la subida. `validar.py` lo acepta opcional.
- `datos.py`: guarda y lee los datos de Garmin (`datos_garmin`; subir es upsert, nunca borra). Lógica.
- `github_app.py`: cliente mínimo de la GitHub App. `conexion.py`: instalar la App en el repo de la persona y disparar corridas. Rutas.
- `sincronizar.py`: estado de cada sincronización (lógica; `indice_mes`/`hechos_de`: el mes 0–11 del historial). `sync_web.py`: `/api/sync` (botón Sincronizar y franja). Una sola barra de 0 a 100 % para los 12 meses (`porcentaje(s, mes)`; `mes` {n, total} en el JSON); entre un mes y el siguiente `_entre_meses` da un estado vivo «esperando» (`ESPERA_SIGUIENTE_S` = 180 s; pasado ese tiempo, «Falta tu historial» con Reintentar). `tubo.sinc_del_run` devuelve None si esa corrida ya cerró su sincronización (un aviso tardío no toca la del mes siguiente). Fin del historial (E2): `garmin_connect.historial_fin` (solo con `--actividades-hasta`; nada más viejo que el bloque en la lista ni en las corridas) escribe `meta.json › historial_fin` (el paquete no lo lleva); `subir.py` manda `X-Historial-Fin: 1`; `tubo.subida` lo pasa a `sincronizar.terminar(..., fin=True)`, que en un mes de `historial` deja `historial_pendiente` falso y sin siguiente mes; `a_json` lo ve como el último mes (100 %, «Todo al día»). Rutas.
- `garmin_key.py`: `/garmin/key`, guía cuando Garmin rechaza la key. Rutas.

Plan, ajustes y datos propios
- `calculo.py`: arma el `data.json` de una persona con el motor a partir de la base (`calcular`; `calcular_base` = solo lo común con caché, para tarjetas, feed y perfil; `calcular_propuesta`). Con `viaje=True` (solo el `data.json` propio) agrega fuera de la caché `ui.viaje` y `ui.viajes_grupo`. Lógica.
- `plan_vivo.py`: metas, eventos, repetir (`repetir`/`retomar`: un solo concepto «Repetir semanas»), escalera y edición de sesiones (`plan_efectivo`). Lógica pura.
- `plan_web.py`: `/plan` y `/plan/sesion/<n>/<id>`. Rutas. `plan_nuevo.py`: `/plan/nuevo` (Motor v6, guiado). Rutas.
- `ajustes_web.py`: `/ajustes`, `/historial` (deshacer) y `/cuerpo` (InBody); `resolver` decide con `puede_editar`. Rutas.
- `zonas_web.py`: `/ajustes/zonas` (+ `/previa` JSON y su par `/a/<id>/...`): «Mis zonas»; con zonas de Garmin solo lectura, sin ellas `perfil.zonas` (edad, reserva, manual) vía `aplicar_cambio`; sin `Ajustes` los crea con `sin_plan=True`. JS: `estaticos/zonas.js`. `calculo.ZONAS_URL` -> `ui.zonas_url` (avisos y tarjeta de zonas apuntan ahí). Rutas.
- `cambios.py`: TODA escritura a `ajustes`, `planes` o `inbody` pasa por `aplicar_cambio` (quién, vía, antes/después, deshacer). Lógica.
- `actividad_web.py`: `/actividad/nueva|{id}|borrar`. Rutas. `manual.py`: validación y forma Garmin de las actividades a mano. Lógica.
- `semana_plan.py`: semana contra el plan, compartida por perfil y tarjetas de grupo. Lógica.
- `logros.py`: tabla `logros` (semanas completas y planes terminados; carreras en vivo de `data.json`); `registrar` (idempotente: lee antes y no escribe si no hay cambios; solo la propia persona) y `resumen` (`ui.logros`, perfil de grupo). Lógica.

Social
- `grupos.py`: crear, unirse con liga, salir, pausar lo compartido. `GET /api/grupos` manda por grupo `cabezas` [{foto, color}] (máximo 3: la propia primero y quienes más km llevan esta semana, hasta llenar aunque no lleven km, sin pausa, en orden alfabético y sin nombres ni km; en pausa, solo la propia; color de `viaje_grupo.colores_de`). `GET /api/grupos/<id>` manda `monitos` (`viaje_grupo.monitos`: máximo 5 [{nombre de pila, foto, color, yo}] con la regla de `peloton`; km de la vuelta en curso con viaje en camino, si no de esta semana; quien mira en pausa sale solo). Rutas. `grupos_resumen.py`: tarjetas de avance (solo campos de lista blanca). Lógica.
- `feed.py`: feed de «Juntos», reacciones y comentarios. Rutas. `persona.py`: `/api/juntos/persona/<id>`. Rutas.

Coach y MCP
- `coach.py`: `/coach`, dar y quitar acceso a un coach. Rutas.
- `oauth.py`: OAuth 2.1 del conector MCP (metadatos, registro dinámico, PKCE) y `/conexiones`. Rutas.
- `mcp_servidor.py`: servidor MCP en `/mcp` con las herramientas del coach. Rutas.

- `viaje.py`: «Tu viaje» (V2), `GET /api/viaje`, `POST /api/viaje/elegir` y `POST /api/viaje/abandonar` (form `ruta` = la que se ve; idempotente); solo la propia persona (sin ruta `/a/<id>`), lista blanca de claves (cada ruta trae `vista` = lo que se pinta al mirarla: km, pct, textos; `vista_propia`/`vista_otra`), `armar()` revisa la llegada y arma estado (sin_empezar|en_camino|sin_ruta|llego; `sin_ruta` = abandonó, se ve como al principio con el avance guardado), mapa, rutas con avance guardado y recomendada. Rutas. Lógica en `viaje_estado.py`, km en `viaje_km.py`; datos de rutas en `viaje/<pais>.yaml`. Pasaporte (V3): `pasaporte()` arma `pasaporte` {total, texto_total, hojas[{pais, nombre, cuenta, sellos[]}], orden} desde la tabla `sellos` (un hueco por ruta personal, más los sellos de grupo; la fecha sale ya escrita). Cada sello cuenta `idas` y `regresos` (cada llegada suma 1, una sola vez; `fecha` = la primera) y el hueco trae `idas`, `regresos`, `dorado` (con algún regreso; nunca en rutas que acaban donde empiezan), `numero` (solo desde 2), `detalle` (cómo se gana o nombre, km y fecha) y `cuentas` («1 ida · 0 vueltas» o «Completada N veces»; vacío sin sello). Países (V6): `GET /api/viaje?pais=<id>` (lista blanca; uno raro = el primer país) solo para mirar; el país se elige al empezar y, tras llegar, se puede pasar a otro (`viaje_estado.cambiar_pais`; en camino, 400): con `?pais=` distinto tras llegar la respuesta trae `previa: true` y se ve como «sin empezar» de ese país; igual en el viaje de grupo (`viaje_grupo.elegir`). Los textos salen en el idioma de la petición (`request.state.idioma`). Escenas (V8): cada `rutas[]` (personal y grupo) y cada hueco del pasaporte trae `escenas` {salida?: «salida-<lugar>», llegada?: «llegada-<lugar>»} solo con lo desbloqueado, y cada hueco `estado` candado|en_camino|sello; sale de tramos (inscripción) y sellos o tramos `terminado` (llegada), sin tabla propia. Corredor (V9a): `foto` = la dirección de la foto propia (o null). Regreso (V14a, solo personal; sin pantalla todavía): `POST /api/viaje/elegir` acepta `sentido` ida|regreso (otro, o un regreso sin abrir, 400); el regreso se abre con la ida terminada (sello con `idas` ≥ 1) y no existe en rutas de vuelta completa. Cada ruta trae `sentido` (el de su `vista`), `puede_regreso`, `sentidos` {ida, regreso} (una vista por sentido; null sin regreso), `regreso_km`/`regreso_pct` (aparte de `avance_km`/`pct`, que son de la ida), `escenas` y `escenas_regreso` (también en cada hueco del pasaporte); cada vista trae `titulo`, `pos` y `mira`. `ruta` (la actual) repite `sentido`, `puede_regreso` y las escenas; su trazo es siempre el de ida, y `parada`, `siguiente` y `textos` van en el sentido en curso.

Páginas varias
- `viaje_lugares.py`: fecha en que cada persona pasa por cada lugar (tabla `pasos_lugar`, V8; no se muestra ni sale por la API, solo en «descargar mis datos»; se conserva sin la corrida y sin el grupo; en grupo, a quien llevaba ≥ 1 km a esa fecha). La llaman `viaje_estado.revisar`/`para_hoy` y `viaje_grupo`; sin nada nuevo no consulta (marca `viaje_tramos.lugares_km`); con algo nuevo recalcula toda la historia del viaje. Nunca lanza. Lógica.
- `viaje_estado.py`: Tu viaje personal (lógica): `empezar`, `elegir`, `abandonar` (deja `viajes.ruta` nula y `abandonado`; sin sello; lo corrido sin ruta no cuenta: el tramo siguiente empieza hoy con `previo_km`), `revisar` (detecta la llegada, idempotente), `km_actual`, `sobrante`, `borrar_viaje`. `viaje_km.py`: km (fecha, km) por SQL de correr y caminar (Garmin + a mano, sin duplicar). Tablas `viajes`, `viaje_tramos`, `sellos`. Rutas HTTP en V2. Lógica. Hoy (V4): `viaje_estado.para_hoy` arma `ui.viaje` (invitar|en_camino|llego, nada tras abandonar; 1 consulta sin viaje, 6 en camino (incluye foto y reloj); nunca tumba el data.json) y `calculo.calcular(..., viaje=True)` lo agrega fuera de la caché solo en el `/data.json` de la propia persona (`sitio.data_de`); `POST /api/viaje/ocultar` guarda «Ahora no» en `avisos_ocultos` (`viaje_hoy`). En camino o llegado trae la tarjeta: `ruta_id`, `ruta`, `km`, `total`, `lugares` (salida y paradas con su dibujo), `foto` y, en camino, `pct` y `falta` {lugar, km} (la foto es la quinta consulta y el `reloj` la sexta). JS: `tarjetaViajeInvita` (entre las invitaciones, nunca junto a otra) y `tarjetaViajeHoy` en `app.js`; debajo, `tarjetasViajeGrupo` (una por viaje de grupo, abre `#juntos/<id>/viaje`, nada en el sitio del coach; comparte `tarjetaCamino`). `viajes.sentido` y `viaje_tramos.sentido` (nulo = ida; migración 0034): km previos, llegada, abandonar y `km_por_ruta` van por ruta y sentido; `elegir(..., sentido)` (otro sentido de la misma ruta = cambiar), `puede_regreso`; llegar en regreso suma `sellos.regresos` y el regreso no anota pasos por lugar; `ui.viaje` manda `sentido` y, en regreso, `ruta` = a dónde se regresa y `lugares` en ese orden.
- `viaje_grupo.py`: Tu viaje de grupo (V5a), `GET /api/grupos/<id>/viaje` (miembros) y `POST .../viaje/elegir` y `.../viaje/abandonar` (solo rol admin; inicia, cambia o empieza la siguiente, nunca sola; abandonar deja el viaje en `sin_ruta`). Un tramo por persona (`ViajeTramo.terminado` = vuelta ya completada, no suma). Regreso (V14b, como el personal): `elegir` acepta `sentido`; solo si el grupo terminó la ida (tramos `terminado` o sello `g<id>`) y nunca en vuelta completa; km, llegada y reparto van por ruta y sentido; la llegada de un regreso suma `regresos` (quien no tenía sello queda con 0 idas: no es dorado); `rutas[]` trae lo mismo que la API personal; llegada al abrir bajo `with_for_update` (`_revisar`, idempotente; la actividad que cruza se recorta; sello `g<id>` a quien aportó ≥ 1 km, también a quien salió). Respuesta: `personas` (alfabético, color estable, sin ranking) y `otros` en gris. Ganchos que llaman `grupos.py` y `cuenta.py` (`entra`, `cierra`, `borrar`; sin viaje no hacen nada). `resumen(db, grupo_id, admin)` -> `viaje` {estado (también sin_ruta, visible a todos), ruta: nombre|None (en el regreso, a dónde se regresa), sentido} de `GET /api/grupos/<id>` (una consulta, dos al llegar; sin viaje solo el admin lo ve, a los demás `None`; no cuenta km ni revisa la llegada). Pantalla (V5b): tarjeta en la página del grupo (`tarjetaViajeGrupo`, vista_grupo.js), ruta `#juntos/<id>/viaje` (`cargarViajeGrupo`, usa el `cargarViaje` de vista_progreso.js) y `VIAJE.pintarGrupo` en viaje.js (mapa por tramos de color `--viaje-g1…g12`, `--viaje-g0` = «Otros»; los miembros pueden tocar y mirar las rutas, sin botón; cada ruta trae su `vista` con su reparto y su `peloton` {corredores[{color, foto, mapa}], mas_mapa, mas}; foto `/perfil/foto/<id>` solo de quien sigue sin pausar). Hoy: `para_hoy` arma `ui.viajes_grupo` (una tarjeta por grupo sin pausa con viaje en camino o con sello `g<id>` de la ruta de hace ≤ 3 días; todas las cabecitas con su `turno` (`v.peloton`), la propia al frente y luego alfabético; revisa la llegada; un grupo que truena se omite; nunca para coach ni MCP). Rutas y lógica.
- `aprende.py`: «Aprende»: lecturas `aprende/es/<slug>.yaml` (solo `titulo`/`resumen` obligatorios; `puntos`, `en_tu_plan`, `mito`, `dibujo` de `aprende/dibujos/`, `interactivo`, `importante`, `publicado`, `actualizado`, `reemplaza`) ordenadas en temas por `aprende/temas.yaml`; «Ya lo leí» (`POST /aprende/<slug>/leida`, tabla `lecturas`, privada). Un `interactivo` (lista `INTERACTIVOS`) incluye `plantillas/_aprende_<nombre>.html` y carga `estaticos/aprende_<nombre>.js`; sin JS se lee como lista (`zonas` muestra las zonas de quien mira, `mis_zonas`; `calculadora` pide la cuenta a `GET /aprende/calcular/zonas`, que usa `zonas_web.previa` y no guarda nada). Inglés: `aprende/en/<slug>.yaml` solo con los textos (mismas claves y cifras; los metadatos salen del español), `titulo_en` en `temas.yaml` y dibujos con texto en `aprende/dibujos/en/` (misma figura); sin traducción sale el español con aviso. Rutas.
- `plantillas/`: Jinja2 (una por página; las `_x.html` son parciales; `base.html`, `componentes.html`, `_nav.html` compartidas). `_nav.html` pone «← Inicio» y, si la plantilla hace `{% set seccion = "…" %}` antes del include, la barra de secciones de Ajustes. El ☰ del sitio sale de `calculo.menu_de` (y `menu_admin`, solo admin).
- `estaticos/`: `dialogos.js`, `instalar.js`, `un_envio.js` (formularios `data-un-envio`: un solo envío), `paginas.css` de las páginas con Jinja (se sirven en `/estaticos`).
- `alembic/`, `alembic.ini`: migraciones. `requirements.txt`: dependencias de la web.

### `site/` (el JS solo pinta; sin librerías)
- `index.html`: página del dashboard. `catalogo.html`: catálogo del sistema de diseño (en la web, `/diseno`: el admin y quien tenga su permiso); los grupos entran cerrados con su cuenta y, al abrirlos, sus primeros 3 bloques ya van abiertos (el único de su grupo va a la vista); cada título de grupo y de bloque trae un icono que copia su liga (`?abre=<grupo o bloque>`: entra con eso abierto y a la vista; sin sesión, entrar y regresar); su sección «Escenas de Tu viaje» (`catalogo.js`) lista las ciudades (`viaje.ciudades()`: inicio y destinos de cada país, sacadas de los yaml; `/diseno` las pone en `<main data-ciudades>`) (las genéricas, con borde punteado y «genérica»); al tocar una se abre su video, con Persona | Grupo y flechas entre ciudades («3 de 14»), sin guardar nada.
- `base.js`: utilidades compartidas, `T("sitio.clave")` de i18n. `app.js`: Hoy (la sesión de arriba la elige Python: `hoy.tarjeta.arriba_id`), ayuda, grupo y la navegación.
- `vista_comun.js` (tarjeta con vistas, unidad min/km), `vista_plan.js`, `vista_progreso.js` (Corridas, Cuerpo), `vista_grupo.js` (Juntos; arriba en la página del grupo, `tarjetaMonitosGrupo`: los `monitos` grandes con corredor.js, en una fila: se ven los que quepan (`monitosCaben`, 46 px cada uno; los de menor `turno`, el resto `hidden`, al cambiar el ancho vía ResizeObserver); llegan corriendo una vez a la vista y se quedan quietos, tocar uno lo hace bailar; cada fila de «Tus grupos» lleva los circulitos de `cabezas` o, si el grupo está en `ui.viajes_grupo`, su nombre y la tarjeta de Hoy, que ahí abre el grupo) y `vistas.js` (ayuda, tema, rutas, menú y arranque; va al final). Scripts clásicos con globales: el orden de carga es el de `index.html`, `plan_nuevo.html` y `sw.js`. `charts.js`: gráficas SVG a mano.
- `componentes.js` (objeto `DS`) y `componentes.css`: componentes del sistema de diseño. `arte.js` (objeto `ARTE`): dibujos SVG de los estados vacíos. `celebraciones.js` (objeto `CELEBRA`): las nueve escenas de celebración y su tarjeta. `celebra_hoy.js` (`CELEBRA_HOY`): qué hay de nuevo para este teléfono (`localStorage` `celebrado-<llave>`), qué dice la tarjeta y cuándo sale (Hoy y Progreso › Cuerpo). `styles.css`: layout propio de la app.
- `viaje_hoy.js` (objeto `VIAJE_HOY`): la tarjeta de Tu viaje en Hoy (arriba el corredor o el pelotón encimado con un piquito al km exacto, en medio la línea con un punto por ciudad, abajo los dibujos y nombres de las ciudades; estilos `.vr-*` en `styles.css`). Con km nuevos desde lo último visto en el teléfono (`viaje-hoy-<llave>-<ruta>`, aparte del mapa) corre y festeja (más en la meta), solo con la tarjeta completa a la vista. Se pide solo con viaje en curso (`cargarViajeHoy`, vista_progreso.js: corredor.js, viaje_dibujos.js y viaje_hoy.js; `pedirGuion` evita pedir dos veces). La misma tarjeta sirve para los grupos (`ui.viajes_grupo`): cabecitas en pelotón (`CORREDOR.peloton`, colores `--viaje-g*`, quien mira al frente; Python manda a todos con `turno` y `arma()` pinta a lo más 3: `caben(n)`, las de menor `turno`), textos `sitio.viaje.hoy_g_*` y llave `viaje-hoy-<llave>-g<id>-<ruta>[-regreso]`. Muestra aprobada: `docs/muestras/viaje_hoy.html`. `viaje_dibujos.js` (objeto `DIBUJOS`): los dibujos de los lugares, para el mapa, las escenas y esta tarjeta.
- `viaje.js` (objeto `VIAJE`) y `viaje.css`: mapa y rutas de Tu viaje (Progreso › `#progreso/viaje`). Con una ruta en curso solo se ve esa; «Abandonar ruta» (en ⋯, `menuAbandonar`) pide confirmar, guarda y deja el viaje sin ruta (`sin_ruta`: país, fila y botón como al principio). `tarjetaViaje` (personal y grupo): fila de rutas bajo el mapa; tocar solo muestra (sin reconstruir la tarjeta; los datos de todas van encimados para la altura fija) y un botón aparte elige. Se piden solo al abrir el segmento: `vista_progreso.js` (`cargarViaje`/`abrirViaje`) toma sus URLs con versión de las `<link rel="x-diferido" id="dif-viaje-js|css">` de `index.html`; no van como `<script>`. Colores `--viaje-*` en `tokens.css`. Segundo nivel Mapa | Pasaporte (`pasaporteNodo`: «Mi pasaporte» = solo los sellos ganados en `pasaporte.orden`; «Ver todos los sellos» = una hoja por país con candado / «En camino»; tocar un hueco dice `detalle` y `cuentas` y permite repetir su video; altura fija. Regreso: la ruta con `puede_regreso` tiene «Hacer la ida» y «Hacer el regreso» (mandan `sentido`); en el regreso el mapa usa el mismo trazo al revés (`alReves`; el corredor mira según la curva dibujada, no según `mira`), `lado()` cambia nombre, dibujo y escenas (cada sello trae `inicio`; el pasaporte repite las de ida y las del regreso) y solo las llaves de `localStorage` del regreso llevan `-regreso` (en lo visto del pasaporte, `<sello>#regreso`). El sello `VIAJE.sello` pinta «×N» y, si es `dorado`, oro, doble aro y «⇄»; muestras en /diseno). Escenas (V9b): viaje.js decide cuáles salen solas, una vez por teléfono (`localStorage` `viaje-escena-<llave>-<p|g<id>>-<ruta>-<salida|llegada>`; los sellos ya vistos en `viaje-sellos-<llave>` no se repiten) y nunca dos seguidas: la salida de la ruta en curso y la llegada (primero el monito corre en el mapa hasta la meta; si ya vas en otra ruta o es un sello de grupo, sale directo). La salida que sale sola termina en la salida; la llegada empieza en la llegada. Se repiten con los botones junto al mapa (solo lo desbloqueado): desde esa parte hasta el final.
- `escenas.js` (objeto `ESCENAS`): reproductor del video de una ruta en un diálogo a pantalla (`abrir`, `armar`, `registrar`): `abrir({salida, llegada, desde, hasta})` con botones Salida · Llegada · Sello (el que falta, apagado; se sale con la ✕); corre desde la parte elegida hasta el final (`hasta: "salida"` no sigue) y devuelve `{poner}` para cambiar de ruta en el mismo diálogo (`arriba`/`abajo`: nodos extra del catálogo). `pinta(ms)` depende solo de ms («Sello» empieza la llegada a la mitad). Fondo por lugar: `registrar("llegada-<lugar>", (svg, o) => pinta(ms))`; sin fondo propio usa el genérico de su tipo, y letrero, cuenta, corredores, sello y confeti van encima solos (`pinta.deja = [x0, x1]` en una llegada: lo de abajo que los corredores no tapan). Se pide con Tu viaje, entre corredor.js y viaje.js (`dif-escenas-js`).
- `escenas_yucatan.js`: los fondos propios de Yucatán (salida y llegada de las 7 ciudades de Yucatán), con las piezas de `ESCENAS.util` y colores `--viaje-esc-*`. Se pide justo después de escenas.js (`dif-escenas-yucatan-js`, lista `lugares` de `cargarViaje`); si falla, sale la genérica. Lugar nuevo: `registrar` aquí (u otro `escenas_<pais>.js`, dado de alta igual y en `catalogo.html`); /diseno lo toma solo.
- `escenas_holanda.js`: lo mismo para Holanda (salida y llegada de sus 7 ciudades; las 28 de los dos países ya tienen fondo propio); se pide con el de Yucatán (`dif-escenas-holanda-js`).
- `corredor.js` (objeto `CORREDOR`: `monito`, `peloton`, `caja`, `sepDe`; con más de 3 corredores van más juntos, y quien trae `yo` se pinta encima sin cambiar de lugar): el corredor «cabezón» en SVG (con `quien.reloj` = Garmin conectado, `tubo.con_reloj`, lleva un reloj en la muñeca del brazo de enfrente, tokens `--viaje-mono-reloj*`, y la pose «quieto» pasa a «mira»: ese brazo doblado, mirándolo; sin `reloj` no cambia nada; cara = foto o color con banda; colores `--viaje-mono-*`). Se pide con Tu viaje (antes de escenas.js y viaje.js) o con la tarjeta de Hoy (`dif-corredor-js`). Poses: quieto, corre, festeja y gana (brazos por fuera de la cabeza; la de la tarjeta). En el mapa, Quietos, los corredores se paran en el primer lugar libre (`lugarLibre`: arriba, si no a los lados o abajo, sin tapar dibujo, punto ni nombre de ninguna ciudad ni el camino; se deslizan ahí al terminar de correr; sin lugar, arriba y se esconde lo que tapan; los botones de repetir se eligen con esa caja final). `ponerCorredor` (viaje.js; los pies van `piesDe(k)` sobre el km exacto, que marca un punto con piquito) lo mueve desde lo último visto en el teléfono (`viaje-km-<llave>-<p|g<id>>-<ruta>`) solo en la ruta en curso (o la recién terminada con su llegada por salir) y con el mapa a la vista; esconde el dibujo del lugar que tapa.
- `pronto.js`: primer `<script>` del `<head>` de `index.html` (solo ahí): pide `data.json` de inmediato (`window.PEDIDO_DATOS`); `iniciar()` de `vistas.js` lo toma una sola vez.
- `notif.js` (objeto `NOTIF`): notificaciones en este navegador (qué puede el aparato, qué tarjeta toca en Hoy, suscribir y reparar); lo usan Hoy y `/notificaciones`.
- `franja.js`: franja de sincronización (`window.Franja`; eventos `franja:lista`, `franja:estado` y `franja:mes`; no se reinicia entre meses, sí al cambiar de tipo; error de conexión solo al 3.er sondeo fallido seguido). `actualizar.js`: registra el service worker y ofrece la versión nueva.
- `sw.js`: service worker (`VERSION`, lista `ESTATICOS` solo con lo que no lleva versión; no intercepta nada con `?v=`). `manifest.webmanifest` e íconos PNG: la PWA.
- `tokens.css` e `iconos.js`: GENERADOS por `scripts/tokens.py`; no se editan a mano. `fuentes/`, `dibujo-github.svg`: recursos.
- `data.json` (generado por build; no se versiona) e `i18n/{es,en}.json` (generados por build; sí se versionan).

### Otras carpetas
- `i18n/`: `es.yaml` (referencia) y `en.yaml`. `aprende/es/` y `aprende/en/`: lecturas (cambiar una = cambiar las dos). `diseno/`: `tokens.json`, `iconos/*.svg`, `LEEME.md`.
- `scripts/`: `subir.py` (lo corre `motor.yml` en el tubo), `tokens.py` (genera `tokens.css` e `iconos.js`), `iconos_pwa.py` (íconos PNG).
- `plantilla_v5/`: solo el README de la plantilla de repos-tubo nuevos (repo destino `PLANTILLA_V5_URL` en `web/config.py`).
- `.github/workflows/`: `web.yml` (pruebas, imagen, Cloud Run), `deploy.yml` (tubo de Pedro), `motor.yml` (tubo de todos, vía `stable`), `respaldo.yml`, `notificar.yml` (jueves 16:00 UTC: corre el Job `ahi-cli` con `notificar-semana`; a mano, con `ensayo`), `keepalive.yml`.
- `tests/`: pytest (`conftest.py` trae `web_ctx`); `docs/`: planes y requisitos (`docs/README.md` dice qué está vigente).

## 3. Recetas

**Clave nueva de `config.yaml`**
1. Pon su valor por defecto en `dashboard/defaults.yaml` (o con `cfg.get("x", default)` en `ajustes.normalizar_config`). Sin default no se acepta: configs viejas deben seguir funcionando.
2. Léela en `normalizar_config` (`dashboard/ajustes.py`), valida y truena con `ConfigError` (mensaje en español); un valor viejo o raro cae al default.
3. Si la web debe poder editarla: `web/ajustes_web.py` (formulario) y pasa por `cambios.aplicar_cambio`. La web arma el config con `calculo.config_de`.
4. Prueba en `tests/test_ajustes.py`; agrega el caso de config sin la clave.

**Campo nuevo de `data.json`**
1. Calcúlalo en Python (`dashboard/build.py`, `metrics.py` o `semanal.py`); el JS solo lo pinta.
2. Si es una clave de primer nivel, agrégala a `CLAVES` en `dashboard/validar.py` (lista blanca; sin eso `validar` y `tests/test_build.py` fallan). Las obligatorias van en `OBLIGATORIAS`.
3. Nunca ids de Garmin, nombres de actividades, GPS ni nada de `PROHIBIDAS` (`validar.py`); URLs solo las permitidas (`ui.acciones_url`, `ui.repo_estado`).
4. Si viene de un campo nuevo de Garmin, súbelo también en la lista blanca de `dashboard/paquete.py` (y documéntalo en su docstring).
5. El sitio debe tolerar la clave ausente (datos viejos). Pruebas: `tests/test_build.py`; revisa `test_privacidad_*` y `dashboard/validar.py`.

**Texto nuevo**
1. Agrega la clave plana con puntos en `i18n/es.yaml` Y en `i18n/en.yaml` (mismas claves y mismas variables `{x}`; `tests/test_i18n.py` lo exige).
2. Python: `i18n.t(clave, idioma, **vars)`; en el cálculo del motor, `i18n.tt(clave)`; en plantillas, `t("clave")`.
3. Para el JS, la clave debe empezar con `sitio.`; se usa con `T("sitio.x", {var})`.
4. `site/i18n/es.json` y `en.json` se generan: corre `.venv/bin/python dashboard/build.py` y versiona los dos (la prueba falla si están desactualizados). La web los sirve en `/i18n/<idioma>.json` desde el catálogo.
5. Cambió algo del sitio: sube `VERSION` en `site/sw.js` (ver la receta de archivo nuevo).

**Ruta nueva de la web**
1. Crea `web/<tema>.py` con `router = APIRouter()` y funciones de primer nivel que importan de `web/deps.py` (copia `web/coach.py`); regístralo con `app.include_router(<tema>.router)` en `crear_app()` de `web/app.py` (la tupla de módulos; el orden importa: `plan_nuevo` antes de `plan_web` porque `/plan/nuevo` no debe chocar con `/plan/{...}`; `sitio` va siempre al final por su `/{archivo}`).
2. **Ninguna ruta es `async def`**: la web es un solo proceso con un solo event loop, y una ruta `async` que espera un correo, a GitHub, a la base o calcula frena a todos. Con `def` corre en un hilo. Todo POST declara `form=Depends(formulario)` antes de `usuario`/`db` (verifica el CSRF, 403 si falla); en plantillas el campo es `csrf` (viene de `render`). Sin cookies (APIs): `campos` (formulario sin CSRF) o `cuerpo(request)` (bytes), de `deps.py`; son lo único que usa el loop. En un middleware o app ASGI, lo síncrono va con `run_in_threadpool`. Nunca la misma Session en dos hilos a la vez. Antes de una llamada de red lenta con la base ya consultada, `db.commit()` (suelta la conexión). `tests/test_web_velocidad.py` lo vigila. Las escrituras de un mismo remitente van de una en una (`_UnoALaVez`, `app.py`); lo que sea de un solo uso o con límite entre remitentes distintos debe aguantar hilos a la vez. Sin sesión: `RedirectResponse("/entrar", 303)`.
3. Toda consulta de datos de una persona pasa por `permisos.puede_ver` / `puede_editar` (si no puede: 404). Páginas de edición: `ajustes_web.resolver(db, usuario, atleta_id)`; la ruta se repite bajo `/a/{atleta_id}/...` para el coach.
4. Toda escritura a `ajustes`, `planes` o `inbody` va por `cambios.aplicar_cambio`.
5. Textos por i18n, plantilla en `web/plantillas/`. Rutas públicas o de API que no deba cachear el service worker: `sw.js` ya ignora `/api`, `/oauth`, `/mcp`, `/admin`.
6. Prueba en `tests/test_web_<tema>.py` con la fixture `web_ctx`.

**Migración Alembic**
1. Edita la tabla en `web/modelos.py` (fechas en UTC naive; JSON con `sa.JSON`).
2. Crea `web/alembic/versions/00NN_nombre.py` con la siguiente numeración (hoy la última es `0037`); `revision = "00NN"`, `down_revision = "00NN-1"`, con `upgrade()` y `downgrade()`.
3. Aplícala en local: `.venv/bin/alembic -c web/alembic.ini upgrade head`. En producción corre sola al arrancar (el `CMD` del Dockerfile; máximo 1 instancia).
4. Columnas nuevas con `nullable=True` o valor por defecto. Si la tabla guarda algo de una persona, revisa `web/cuenta.py` (descarga y borrado de cuenta).

**Archivo nuevo de `site/`**
1. Agrégalo a `ESTATICOS_SITE` en `web/sitio.py` (si no, `/archivo` da 404) y, si carga en las páginas, ponlo en las plantillas con `{{ "/x.js"|est }}` (versión por contenido, `web/version.py`; el HTML de `site/` se reescribe solo). `ESTATICOS` de `site/sw.js` es solo para lo que no lleva versión.
2. Cárgalo en `site/index.html` (y en `catalogo.html` si aplica); orden: `base.js` primero.
3. Sube `VERSION` en `site/sw.js` (hoy `"v180"` -> `"v181"`) y actualiza la aserción en `tests/test_autorizar.py` (y en `tests/test_web_version.py`; busca `VERSION = "v`). Es lo que hace que la app abierta ofrezca actualizar.
4. Colores y espacios solo con variables de `tokens.css`; los valores crudos permitidos están en `tests/test_componentes.py`. `tokens.css` e `iconos.js` se generan: edita `diseno/tokens.json` o `diseno/iconos/*.svg` y corre `.venv/bin/python scripts/tokens.py`.
5. Si el archivo entra a la imagen: `COPY site/` ya lo cubre. Si es un directorio nuevo de la raíz, agrégalo al `Dockerfile`.

## 4. Invariantes y «no hagas»

Seguridad y privacidad
- **Nunca leas, imprimas ni copies `.env`.** Correr `garmin_connect.py` (que lo lee por dentro) sí se vale.
- La key de Garmin nunca en el chat ni en archivos; solo como secreto `PERSONAL_API_KEY` de GitHub. La web no tiene ni pide la key. Las copias se vinculan únicamente al autorizar la GitHub App (no hay código de seis dígitos).
- El `data.json` público sale de una **lista blanca**: sin IDs de Garmin, nombres de actividades, GPS, nombre ni fecha de nacimiento. `dashboard/validar.py` y `tests/test_build.py` lo vigilan. Nunca un token de GitHub en el sitio.
- La FC por segundo (`serie`) y los `splits` pueden subir a la web dentro de `activity_details`, pero nunca salen en un `data.json`.
- Cookies HttpOnly/Secure/SameSite=Lax, CSRF en todo POST, tokens solo como hash, `permisos.puede_ver/puede_editar` en toda consulta de datos de una persona.
- Secretos y variables (`DATABASE_URL`, `SECRET_KEY`, `RESEND_API_KEY`, `OIDC_AUDIENCE`...) viven en Google Secret Manager; nunca en el repo ni en el chat. El admin en producción corre como Cloud Run Job, nunca con la cadena de la base en la compu (única excepción: `./run_web.sh`, ver CLAUDE.md).

Compatibilidad
- El motor debe seguir funcionando con configs viejas: **toda clave nueva de `config.yaml` o de `data.json` lleva un valor por defecto** (`dashboard/defaults.yaml` o `ajustes.cargar_config`) y el sitio tolera claves ausentes.
- Los repos-tubo reciben cada cambio de `stable` sin tocar nada: no rompas los archivos de `stable` (`.github/workflows/motor.yml`, `scripts/subir.py`, `garmin_connect.py`, `dashboard/paquete.py`; lo que estos importan, como `dashboard/ajustes.py` y `validar.py`, debe seguir compatible).
- Dependencias del motor: `requirements.txt` (lo instalan los repos-tubo; fijas con `==`). De la web: `web/requirements.txt`. De pruebas: `requirements-dev.txt`. Dependencia nueva: instálala en `.venv` y fíjala en el requirements que corresponda.

Código y diseño
- Lógica en Python; el JS solo pinta (lo que se muestra lo decide Python). Textos en español, por i18n. **Sin librerías de JS.**
- **Altura fija**: elegir no cambia la altura de nada; solo expandir/colapsar. Ranuras reservadas en `em`/`lh`; nunca cambios de `font-weight` al elegir; gráficas de altura fija.
- Solo la web: Pages ya no existe (retirado 2026-11-26); diseña solo para ahilallevas.com, sin respaldos para Pages. El build local de Pedro (`dashboard/build.py`, `run_local.sh`) pinta lo de la web; en el servidor estático algunas ligas (`/plan/...`, Ajustes) no funcionan.
- No edites a mano lo generado (`site/tokens.css`, `site/iconos.js`, `site/i18n/*.json`).
- Las plantillas de repos nuevos viven en `plantilla_v5/`; `template/` ya no existe.
- No toques `.claude/worktrees/` (tiene trabajo sin integrar).
- Antes de un push: `git pull --rebase`.

Planes
- Solo el motor v6 (`plan/motor_v6.py`). El motor genera el plan al crearlo; no hay ajuste semanal.
- «Repetir semanas» (un solo diálogo: la semana pasada, esta semana o una anterior; en el código siguen `repetir`/`retomar` y sus rutas, y ninguna palabra «retomar» sale en pantalla) guarda `corrida.saltos` (`motor_v6.secuencia_de`), con vista previa en `/plan/propuesta.json`; se deshacen solo en la misma semana. Python decide qué opciones salen (`calculo._ui_saltos`: `ui.repetir_pasada` = la semana de plan de la semana real anterior, con pausa en medio la última con plan, solo si es menor que la actual; `ui.repetir_esta`; `retomar_opciones` = las demás, con las fechas de su última vuelta); lo que no aplica no sale. La vista previa trae `texto` (plan que se alarga) o `aviso` (plan de carrera: la carrera sigue en su fecha y se quita semana).
- «Agregar carrera» = carrera de paso (`de_paso`, reemplaza la larga en `plan_efectivo`) o plan nuevo para esa carrera.
- El coach (MCP) hace cambios conservadores: poco a poco, nunca saltos grandes; con dolor, parar y descansar.

## 5. Cómo probar

- Todo: `.venv/bin/python -m pytest -q -n auto` (en paralelo; el Python del sistema no tiene pytest). Un archivo: `.venv/bin/python -m pytest -q tests/test_build.py`.
- Planes: `.venv/bin/python -m plan.simulador` (personas sintéticas y reglas de seguridad).
- Privacidad del `data.json`: `.venv/bin/python dashboard/validar.py [ruta/data.json]`.
- Construir el sitio: `.venv/bin/python dashboard/build.py` (`--day AAAA-MM-DD`, `--out ruta`). Con `GARMIN_USER_DIR=<carpeta>` usa config.yaml, plan/ y data/ de otra persona.
- Web en local: `./run_web.sh` usa la **base de producción** (lee la cadena de Secret Manager con la sesión de `gcloud`; no migra: si la revisión de la base no es la del código, no arranca; lo que se guarda ahí es real). `./run_web.sh --temporal` usa SQLite (`web/dev.db`) con las migraciones al día; para probar cambios de estructura, siempre este. En ambos modos solo escucha en esta compu, no manda correos ni habla con GitHub o Google, no usa la caché de `data.json`, y la liga o código de entrada sale en la consola.
- Admin local: `python -m web.cli crear-admin <correo>`, `invitar [--nota X]`, `importar <correo> <carpeta> [--repo-id N]`.
- Sitio estático solo con datos de Pedro: `./run_local.sh` (baja datos, construye y sirve en http://localhost:8000).
- CI (`web.yml`), todo a la vez y el deploy espera a todo: `revision` (`pip-audit` y `ruff check .`), `imagen` y `pruebas`: `python -m pytest -q -n auto --dist worksteal` repartido entre las máquinas de `matrix.parte` (`--parte i/n` de `tests/conftest.py`, una prueba y una; cada prueba debe pasar sola, sin depender de que otra corra antes). `revision` y `pruebas` instalan con `uv` (`UV_VERSION` en `web.yml`) las versiones fijas de los requirements. Si el despliegue muestra el aviso «Conviene otra máquina de pruebas» (pytest de más de `LIMITE_PRUEBAS_S` en una máquina) varias veces, agrega un número a `matrix.parte`.
