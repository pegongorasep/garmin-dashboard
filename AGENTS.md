# AGENTS.md: guía para cualquier agente que llegue sin contexto

## 1. Qué es

- **Ahí la Llevas** (https://ahilallevas.com): web de entrenamiento con datos de Garmin Connect. Registro abierto (antes solo por invitación).
- Este repo es el **motor** (Python en `dashboard/` y `plan/`, JS que solo pinta en `site/`) y la **web** (`web/`, FastAPI + SQLAlchemy/Alembic).
- Cada persona tiene un repo-tubo de GitHub (creado desde `plantilla_v5/`) que baja sus datos de Garmin y los sube a la web.
- La web guarda los datos en la base (SQLite en local, Postgres/Neon en producción) y calcula el `data.json` de cada quien al pedirlo.
- Language: **all new code, identifiers and code comments in English** (Pedro's rule since 2026-12-18; older Spanish code is refactored over time). User-facing texts go through the es/en catalog (`i18n/`).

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

Imports: siempre de paquete (`from dashboard.metricas import semana`, `from plan import pasos`, `from scripts import subir`); nada de `sys.path` ni imports planos. Solo los puntos de entrada que se corren como archivo (`garmin_connect.py`, `reloj.py`, `dashboard/build.py`, `scripts/subir.py`, `scripts/web_local.py`) insertan la raíz del repo en `sys.path` una vez; `pytest` usa `pythonpath = ["."]` (`pyproject.toml`).


### Raíz
- `garmin_connect.py`: baja el historial de la Garmin Connect Personal API a `data/` (lo corre el tubo; reintenta 429/5xx; key rechazada = `KeyRechazada`).
- `reloj.py`: manda entrenamientos al reloj; solo la Mac de Pedro (`dashboard/reloj_plan.py`). `inbody_a_garmin.py`: InBody a `.fit`; solo Pedro.
- `run_local.sh`: baja datos, construye y sirve en :8000. `Dockerfile`: imagen de la web (sin `data/`, config ni plan personal).
- `config.yaml`, `plan/plan.json`, `data/`: archivos personales de Pedro. El InBody no vive en el repo: la base de la web es su única fuente.

### `dashboard/` (motor; funciones puras salvo donde se indica)
- `build.py`: `build`/`main`: data/ + plan + config -> `data.json` (lista blanca) y `site/i18n/*.json`; el código vive en `construir/` (`cargar`, `comun`, `sesiones`, `semanas`, `actividades`, `progreso`, `ui`).
- `metricas/`: cálculos puros sin I/O, un módulo por tema (`comun`, `zonas`, `carga`, `recuperacion`, `semana`, `corridas`, `carreras`, `inbody`); se importa de `dashboard.metricas.<tema>`.
- `basculas/`: una sola InBody: `catalogo.yaml` (claves, nunca se renombran), `inbody.yaml` (acomodo único), `forma.py`, `__init__.py` (etiqueta `bascula`). Puro.
- `semanal.py`: cifras de la semana y del plan. `fechas.py`: `lunes(d)`. `ajustes.py`: `cargar_config`/`normalizar_config` + `defaults.yaml` (defaults del motor).
- `paquete.py`: el paquete que sube cada repo (lista blanca, ids opacos). `validar.py`: revisa `data.json` (también CLI).
- `i18n.py` (catálogo es/en: `t`, `tt`, `usar`), `plan_i18n.py` (textos del plan), `tipos.py` (tipos de entreno), `ayuda.py` (página de ayuda), `reloj_plan.py` (sin red).
- `celebraciones.py`, `porques.py`, `cuenta_regresiva.py`: lo que Hoy muestra de logros, ligas «¿Por qué?» a Aprende y la próxima carrera. Puros.
- `construir/semanas.tu_semana`: `hoy.tu_semana` (domingo desde las 18:00 y lunes; destacado, `desde` hora local); `web/calculo` le agrega `viaje` {km, lugar}. JS: `tarjetaTuSemana` (el lunes reemplaza a la semana pasada).
- `premios.py`: premios por zona (3 bailes, mascota, sello de oro); umbrales de km sacados del yaml de la zona (`umbrales`, `ganados`, `siguiente`, `sello_oro`). Puro; docs/PLAN_BAILES.md.
- `viaje.py` (cuentas puras de Tu viaje; rutas en `viaje/<pais>.yaml`, lector `viaje/__init__.py`) y `vestuario.py` (puro; catálogo en `viaje/vestuario/<zona>.yaml`).

### `plan/` (motor de planes v6; solo se genera al crear el plan)
- `motor_v6.py` (genera el plan; `secuencia_de` aplica `corrida.saltos`), `pasos.py` (piezas básicas), `nivel.py`, `simulador.py` + `personas.yaml`, `convertir_viejo.py`, `plan.example.json`.

### `web/`
- `app.py`: `crear_app()` configura y registra routers (sin rutas). `deps.py`: dependencias de rutas. `modelos.py`: tablas. `db.py`, `config.py` (`Settings`), `errores.py`, `version.py`.
- @usuario (`docs/PLAN_USUARIOS.md`): `usuario_nombre.py` (puro: normalizar, validar, generar, reservados; el hook `before_flush` de `modelos.py` le da uno a toda cuenta nueva, venga de donde venga; la cuenta absorbida por `fusion` conserva el suyo) y `usuario_web.py` (`GET /api/usuario/disponible`, `cambiar`; se edita en `/perfil`; sale en `persona.py`). `buscar_personas.py` (`GET /api/personas/buscar?q=`: por @usuario o nombre, nunca por correo; `usuarios.buscable_por_nombre`, interruptor en Ajustes; sin demo/bloqueos/borradas, 30 por minuto). Migraciones 0069 y 0070.
- Cuentas: `registro_nuevo.py` («¿Es tu primera vez?» antes de crear cualquier cuenta: tabla `registros_pendientes`, `/cuenta/nueva/<token>`, «Ya tengo cuenta» liga la identidad nueva a la vieja con `vincular`, `/app/listo` + `POST /api/app/liga` para las apps, `nuevo_ok`; `.test` nunca pregunta; `docs/PLAN_CUENTAS.md`), `apple.py` (puro: verifica el identity token de Apple, `audience` = bundle id o Services ID; `user_from_apple`) y `apple_web.py` (`/entrar/apple` → Apple `form_post` → `POST /entrar/apple/vuelta`, exento de CSRF, cookie de estado `SameSite=None`, deja un boleto de un solo uso `boletos_apple` → `GET /entrar/apple/fin`, donde con la cookie Lax se decide entrar/ligar/unir; `APPLE_SERVICES_ID`), `entrada.py` (entrar, invitaciones, `/salud`), `auth.py` (`buscar_por_correo` = la única búsqueda por correo, principal o extra de la tabla `correos_cuenta`; `correo_libre`, `agregar_correo`, máx. 5 extra), `google.py`, `correo.py`, `perfil.py`, `privacidad.py`, `onboarding.py`, `primer_inicio.py`, `cuenta.py`, `formas_entrar.py` (`/cuenta/formas`: correos, Google, Apple; agregar correo con código a ese correo, tabla `pruebas_correo`; `/cuenta/unir/<id>` es el hueco de C3), `admin.py`, `permisos.py`.
- Unir cuentas: `fusion.py` (sin rutas: `CLASIFICACION` de toda tabla con llave a `usuarios` en vacia/datos/contenido —una prueba falla si falta alguna—, `resumen`, `decidir` quién se queda, `razon_rechazo`, `fusionar`/`deshacer` en una transacción sin borrar filas, lo movido queda en `fusiones.movido`; la cuenta absorbida lleva `usuarios.fusionada_en` y no entra; pruebas `PruebaCorreo` tipo correo|google|apple); rutas en `formas_entrar.py` (`/cuenta/unir/<prueba>`, `/cuenta/deshacer-union/<token>`); CLI `deshacer-union`, `revisar-cuentas`; docs/PLAN_CUENTAS.md.
- Sitio: `sitio.py` (`/`: la landing pública `plantillas/landing.html` + `estaticos/landing.{css,js}` + `landing_demo_<idioma>.json` si no hay sesión, y a `/entrar` en las apps nativas; `/data.json`, estáticos; siempre al final), `letra.py` (tamaño de letra), `viajes_orden.py` (`ui.sencillo`: orden de Viajes), `caminata.py`, `aprende.py`.
- Pruebas de cuentas: `cuentas_prueba.py` + `datos_prueba.py` (solo admin y `.test`). CLI: `cli.py` (`crear-admin|invitar|importar|notificar-semana|notificar-domingo`), `importar.py`.
- Uso: `uso.py` (`POST /api/uso`, tabla `uso_diario`: aperturas, pantallas y toques de notificación por día; `site/uso.js`, `contar_pantalla` en Aprende y Ajustes; `docs/PLAN_USO.md`); `uso.resumen` arma `/admin/uso` (solo admin, anónimo, GROUP BY; ruta en `admin.py`).
- Aviso de actualización de las apps: `app_version.py` (`GET /api/app/version`, lee `web/versiones_app.json`; lo escribe `scripts/version_app.py` al publicar con fastlane `actualizacion:`; docs/PUBLICAR_APPS.md).
- Avisos: `push.py` (Web Push y, para la app nativa, FCM HTTP v1 a los `dispositivos`; `FCM_PROYECTO` vive en Secret Manager/variables de Cloud Run como las demás y, vacío, no manda por FCM; rutas `/api/app/dispositivo` en `app_nativa.py`), `notificaciones.py` (`/notificaciones`), `avisos.py` (chat, grupo, semana, corridas).
- Garmin y GitHub: `tubo.py` (`/api/tubo/*`), `registro.py` (logs del tubo), `datos.py`, `github_app.py`, `conexion.py`, `sincronizar.py`, `sync_web.py`, `garmin_key.py`.
- Cálculo y plan: `calculo.py` (`calcular`: arma el `data.json`), `plan_vivo.py` (lógica pura), `plan_web.py`, `plan_nuevo.py`, `cambios.py` (`aplicar_cambio`: TODA escritura de ajustes/planes/inbody).
- Perfil de FC: `fc_perfil.py` (año de nacimiento, FC máxima y reposo opcionales: paso `/fc/inicio` del primer inicio, campos en Mis zonas, y la sugerencia de Hoy `ui.sugerir_fc_max` con `/ajustes/fc-max/aceptar|rechazar`; `perfil.fc_max_rechazada`).
- Ajustes y cuerpo: `ajustes_web.py`, `zonas_web.py`, `cuerpo_forma.py`, `cuerpo_vistas.py`, `cuerpo_importar.py`, `inbody_lectura.py`, `inbody_haiku.py`, `formatos.py`.
- Enlaces de la app y buscadores: `enlaces.py` (`robots.txt`, `sitemap.xml` con `INDEXABLE` = `/` y `/privacidad`; las demás páginas llevan `noindex` en `base.html`; `/.well-known/apple-app-site-association` y `assetlinks.json`: Universal/App Links solo para `/grupos/unirse/*`; la lista está igual en `AhiCore/AppLinks.swift` y Android `EnlacesApp.kt`; huellas de Android en `ANDROID_FINGERPRINTS`).
- App nativa, monito: `app_monito.py` (`GET /api/app/monito`: hash y paquete de archivos de `site/` para la salida sin red; `site/monito_salida.html|js`, `AhiMonito.poner`; docs/CONTRATO_APP.md).
- Atleta: `atleta.py` (sin rutas: `resolver`, `prefijo`, `crudo_de`, `plan_guardado`; el «hoy» de una persona es `hora.hoy_de`).
- Fotos del chat: `fotos_chat.py` (recodifica y guarda; bucket privado `FOTOS_BUCKET` o `FOTOS_DIR` local; `chat.py` las recibe y sirve).
- Premios (bailes, mascotas, sello de oro; `docs/PLAN_BAILES.md`): `premios.py` (sin rutas: `km_por_zona` personal + grupos desde `unido`, `revisar` guarda en `premios` lo ganado sin borrar nunca, `ganados_de`; se llama desde `avisos.avisar_actividad`; CLI `premios-reporte`).
- Fuentes del celular: `sources/` (`standard.py` valida la corrida estándar, `store.py` upsert idempotente por (persona, fuente, id) y FC aparte en `activity_heart_rate`, `routes.py` = `POST /api/app/actividades`, `dedupe.py` = la regla única de duplicados de todas las fuentes y las salidas ▶ (gana Garmin, luego la que trae FC, luego hc/apple sobre ▶; `oculta`, nunca borra); `web.cli diagnostico-fuentes`; docs/PLAN_FUENTES.md).
- Actividad: `actividad_web.py`, `manual.py`, `semana_plan.py`, `logros.py`.
- Invitar por búsqueda (docs/PLAN_USUARIOS.md U3–U4): `invitaciones_persona.py` (lógica pura: `enviar` con todas las reglas, `pendientes_de`, `cancelar`, `borrar_de_persona|grupo`; tabla `invitaciones_persona`, push tipo `invitacion_grupo` vía `avisos.invitacion_grupo`) + `invitar_persona.py` (`POST /api/grupos/{gid}/invitar-persona`, `GET /api/invitaciones`, `POST /api/invitaciones/{id}/aceptar|rechazar`; aceptar usa `grupos.unir`, la misma ruta que la liga); panel en `plantillas/grupo.html` + `estaticos/invitar_persona.js`, tarjeta de pendientes en `site/vista_viajes.js` (`cajaInvitaciones`) y en `/grupos`. Nunca se le dice a quien invita que alguien rechazó.
- Social: `grupos.py`, `grupos_resumen.py`, `feed.py` (feed de actividades de corridas y perfiles, reacciones y comentarios), `persona.py`, `chat.py` (chat por grupo, solo miembros).
- Coach y MCP: `coach.py`, `oauth.py`, `mcp_servidor.py` (`/mcp`).
- Tu viaje: `viaje.py` (`/api/viaje`, pasaporte), `viaje_estado.py`, `viaje_km.py`, `viaje_lugares.py`, `viaje_grupo.py`, `monito.py` (`/api/monito`), `vestuario.py` (lógica).
- `plantillas/` (Jinja2; `_x.html` parciales), `estaticos/` (js/css de las páginas Jinja), `alembic/` + `alembic.ini` (migraciones), `requirements.txt`.

### `site/` (el JS solo pinta; sin librerías)
- `index.html`, `catalogo.html` (`/diseno`), `base.js` (utilidades, `T()`), `app.js` (Hoy y navegación), `vista_*.js` (comun, plan, progreso, grupo, viajes, monito, semanas: selector y calendario de semanas; `vista_grupo.js` = página del grupo, `vista_chat.js` = chat, `vista_feed.js` = feed y perfil de una persona; todos ven Viajes | Entreno, salvo el coach y el build local de Pedro, sin `ui.entreno`: `conViajes()` false, solo Entreno), `vistas.js` (arranque; va al final), `charts.js`.
- `componentes.js`/`.css` (objeto `DS`), `arte.js`, `celebraciones.js`, `celebra_hoy.js`, `styles.css`, `tokens.css` e `iconos.js` (GENERADOS por `scripts/tokens.py`).
- Tu viaje: `viaje_mapa.js` (`VIAJE_MAPA`: trazo, mapa y corredor) + `viaje_pasaporte.js` (`VIAJE_PASAPORTE`: sellos, credencial, escenas) + `viaje.js` (pantalla) y `viaje.css`, `viaje_hoy.js`, `viaje_dibujos.js`, `escenas.js` + `escenas_<pais>.js`, `vestuario.js`, `corredor.js` (el monito).
- Bailes y mascotas (`docs/PLAN_BAILES.md`): `bailes.js` (`BAILES[zona]`, `BAILES.animar(mono, svg, zona, nivel, {quieto, base, alTerminar})`: los 9 bailes sobre el monito real por el gancho `poseH`) y `mascotas.js` (`MASCOTAS.dibujar(svg, id, {x,y,k,lado})` -> `{g, coloca, paso(ms, modo)}`, `MASCOTAS.pareja`, `MASCOTAS.LISTA`; colores `--mascota-*`); ambos se piden con `dif-bailes-js` / `dif-mascotas-js` (después de `dif-corredor-js`) y los usa `vista_monito.js` (renglón «Baile» y «Elige tu compañero»; el baile elegido es `VestuarioPuesto` ranura `baile`).
- `pronto.js` (pide `data.json` primero), `notif.js`, `franja.js`, `actualizar.js`, `sw.js` (service worker, `VERSION`), `manifest.webmanifest`, `i18n/{es,en}.json` (generados, sí se versionan).

### Otras carpetas
- `apps/ios/`: app de iOS (SwiftUI, iOS 17+; `project.yml` de XcodeGen, el `.xcodeproj` no se versiona; lógica pura en el paquete `AhiCore`). Compilar: `cd apps/ios && xcodegen generate && xcodebuild -scheme AhiLaLlevas -destination 'generic/platform=iOS Simulator' CODE_SIGNING_ALLOWED=NO build`; pruebas de lógica: `cd apps/ios/AhiCore && swift test`. Ícono: `scripts/iconos_pwa.py --variant ios`. Plan: `docs/PLAN_IOS.md`.
- Publicar apps: `scripts/subir_ios.sh` y `scripts/subir_android.sh` (fastlane en `apps/*/fastlane`); `docs/PUBLICAR_APPS.md`.
- `i18n/`: `es.yaml` (referencia) y `en.yaml`. `aprende/es|en/`: lecturas (cambiar una = cambiar las dos). `diseno/`: `tokens.json`, `iconos/*.svg`.
- `scripts/`: `subir.py` (lo corre `motor.yml`), `tokens.py`, `iconos_pwa.py` (ÚNICA fuente del logo: PNG de la PWA `--variant web` y los íconos del lanzador/notificación de Android `--variant app`, con aro dorado; el AppIcon de iOS saldrá de aquí también; nunca se dibuja a mano). `plantilla_v5/`: README de la plantilla de repos-tubo (`PLANTILLA_V5_URL`).
- `.github/workflows/`: `web.yml` (revisión, imagen y Cloud Run en una máquina, sin pruebas), `pruebas.yml` (pruebas completas en Linux una vez al día si cambió `main`, 2 máquinas), `deploy.yml` (tubo de Pedro), `motor.yml` (tubo de todos, vía `stable`), `respaldo.yml`, `prueba_respaldo.yml` (lunes: restaura el último respaldo en un Postgres desechable y revisa que esté completo), `notificar.yml` (jueves: te faltan sesiones; cada hora del domingo y lunes 0–6 UTC: `avisos.domingo`, push «Tu semana» a las 19:00 locales de cada quien, tipo `domingo`), `limpiar_cuentas.yml` (diario 10:00 UTC: `web.cli limpiar-cuentas` borra cuentas sin verificar de más de 24 h, `web/cuentas_limpieza.py`), `keepalive.yml`.
- `tests/`: pytest (`conftest.py` trae `web_ctx`); `docs/`: planes y requisitos (`docs/README.md` dice qué está vigente).

Detalle de cada módulo (reglas finas de Tu viaje, chat, avisos, vestuario, etc.): `docs/DETALLE_MODULOS.md`; léelo por partes con grep cuando toques ese módulo.

## 3. Recetas

**Clave nueva de `config.yaml`**
1. Pon su valor por defecto en `dashboard/defaults.yaml` (o con `cfg.get("x", default)` en `ajustes.normalizar_config`). Sin default no se acepta: configs viejas deben seguir funcionando.
2. Léela en `normalizar_config` (`dashboard/ajustes.py`), valida y truena con `ConfigError` (mensaje en español); un valor viejo o raro cae al default.
3. Si la web debe poder editarla: `web/ajustes_web.py` (formulario) y pasa por `cambios.aplicar_cambio`. La web arma el config con `calculo.config_de`.
4. Prueba en `tests/test_ajustes.py`; agrega el caso de config sin la clave.

**Campo nuevo de `data.json`**
1. Calcúlalo en Python (`dashboard/build.py`, `metricas/` o `semanal.py`); el JS solo lo pinta.
2. Si es una clave de primer nivel, agrégala a `CLAVES` en `dashboard/validar.py` (lista blanca; sin eso `validar` y `tests/test_build.py` fallan). Las obligatorias van en `OBLIGATORIAS`.
3. Nunca ids de Garmin, nombres de actividades, GPS ni nada de `PROHIBIDAS` (`validar.py`); URLs solo las permitidas (`ui.acciones_url`, `ui.repo_estado`).
4. Si viene de un campo nuevo de Garmin, súbelo también en la lista blanca de `dashboard/paquete.py` (y documéntalo en su docstring).
5. El sitio debe tolerar la clave ausente (datos viejos). Pruebas: `tests/test_build.py`; revisa `test_privacidad_*` y `dashboard/validar.py`.

**Dato nuevo del catálogo (InBody)**
1. Clave en `dashboard/basculas/catalogo.yaml` con `unidad`, `rango`, `entero` y `etiquetas` en/es como vienen impresas (Haiku y el CSV salen de ahí). Una clave nunca se renombra: está guardada en la base.
2. Nombre en `ib.c.<clave>` de `i18n/es.yaml` y `en.yaml`.
3. Sección en `dashboard/basculas/inbody.yaml`: en `campos` (`grupo`, `rango`, `pct`) y en las `claves` del grupo de la hoja donde se muestra.
4. Prueba en `tests/test_inbody_forma.py` (o la de lectura). No hay templates por modelo: un modelo nuevo no necesita nada.

**Texto nuevo**
1. Agrega la clave plana con puntos en `i18n/es.yaml` Y en `i18n/en.yaml` (mismas claves y mismas variables `{x}`; `tests/test_i18n.py` lo exige).
2. Python: `i18n.t(clave, idioma, **vars)`; en el cálculo del motor, `i18n.tt(clave)`; en plantillas, `t("clave")`.
3. Para el JS, la clave debe empezar con `sitio.`; se usa con `T("sitio.x", {var})`.
4. `site/i18n/es.json` y `en.json` se generan: corre `.venv/bin/python dashboard/build.py` y versiona los dos (la prueba falla si están desactualizados). La web los sirve en `/i18n/<idioma>.json` desde el catálogo.
5. Cambió algo del sitio: sube `VERSION` en `site/sw.js` (ver la receta de archivo nuevo).

**Ruta nueva de la web**
1. Crea `web/<tema>.py` con `router = APIRouter()` y funciones de primer nivel que importan de `web/deps.py` (copia `web/coach.py`); regístralo con `app.include_router(<tema>.router)` en `crear_app()` de `web/app.py` (la tupla de módulos; el orden importa: `plan_nuevo` antes de `plan_web` porque `/plan/nuevo` no debe chocar con `/plan/{...}`; `sitio` va siempre al final por su `/{archivo}`).
2. **Ninguna ruta es `async def`**: la web es un solo proceso con un solo event loop, y una ruta `async` que espera un correo, a GitHub, a la base o calcula frena a todos. Con `def` corre en un hilo. Todo POST declara `form=Depends(formulario)` antes de `usuario`/`db` (verifica el CSRF, 403 si falla); en plantillas el campo es `csrf` (viene de `render`). Sin cookies (APIs): `campos` (formulario sin CSRF) o `cuerpo(request)` (bytes), de `deps.py`; son lo único que usa el loop. En un middleware o app ASGI, lo síncrono va con `run_in_threadpool`. Nunca la misma Session en dos hilos a la vez. Antes de una llamada de red lenta con la base ya consultada, `db.commit()` (suelta la conexión). `tests/test_web_velocidad.py` lo vigila. Las escrituras de un mismo remitente van de una en una (`_UnoALaVez`, `app.py`); lo que sea de un solo uso o con límite entre remitentes distintos debe aguantar hilos a la vez. Sin sesión: `RedirectResponse("/entrar", 303)`.
3. Toda consulta de datos de una persona pasa por `permisos.puede_ver` / `puede_editar` (si no puede: 404). Páginas de edición: `atleta.resolver(db, usuario, atleta_id)`; la ruta se repite bajo `/a/{atleta_id}/...` para el coach.
4. Toda escritura a `ajustes`, `planes` o `inbody` va por `cambios.aplicar_cambio`.
5. Textos por i18n, plantilla en `web/plantillas/`. Rutas públicas o de API que no deba cachear el service worker: `sw.js` ya ignora `/api`, `/oauth`, `/mcp`, `/admin`.
6. Prueba en `tests/test_web_<tema>.py` con la fixture `web_ctx`.

**Migración Alembic**
1. Edita la tabla en `web/modelos.py` (fechas en UTC naive; JSON con `sa.JSON`).
2. Crea `web/alembic/versions/00NN_nombre.py` con la siguiente numeración (averígualo: `ls web/alembic/versions | sort | tail -1`); `revision = "00NN"`, `down_revision = "00NN-1"`, con `upgrade()` y `downgrade()`.
3. Aplícala en local: `.venv/bin/alembic -c web/alembic.ini upgrade head`. En producción corre sola al arrancar (el `CMD` del Dockerfile; máximo 1 instancia).
4. Columnas nuevas con `nullable=True` o valor por defecto. Si la tabla guarda algo de una persona, revisa `web/cuenta.py` (descarga y borrado de cuenta).

**Archivo nuevo de `site/`**
1. Agrégalo a `ESTATICOS_SITE` en `web/sitio.py` (si no, `/archivo` da 404) y, si carga en las páginas, ponlo en las plantillas con `{{ "/x.js"|est }}` (versión por contenido, `web/version.py`; el HTML de `site/` se reescribe solo). `ESTATICOS` de `site/sw.js` es solo para lo que no lleva versión.
2. Cárgalo en `site/index.html` (y en `catalogo.html` si aplica); orden: `base.js` primero.
3. Sube `VERSION` en `site/sw.js` (valor actual: `grep VERSION site/sw.js`; súbelo en uno) y actualiza la aserción en `tests/test_autorizar.py` (y en `tests/test_web_version.py`; busca `VERSION = "v`). Es lo que hace que la app abierta ofrezca actualizar.
4. Colores y espacios solo con variables de `tokens.css`; los valores crudos permitidos están en `tests/test_componentes.py`. `tokens.css` e `iconos.js` se generan: edita `diseno/tokens.json` o `diseno/iconos/*.svg` y corre `.venv/bin/python scripts/tokens.py`.
5. Si el archivo entra a la imagen: `COPY site/` ya lo cubre. Si es un directorio nuevo de la raíz, agrégalo al `Dockerfile`.

## 4. Invariantes y «no hagas»

Seguridad y privacidad
- **Nunca leas, imprimas ni copies `.env`.** Correr `garmin_connect.py` (que lo lee por dentro) sí se vale.
- La key de Garmin nunca en el chat ni en archivos; solo como secreto `PERSONAL_API_KEY` de GitHub. La web no tiene ni pide la key. Las copias se vinculan únicamente al autorizar la GitHub App (no hay código de seis dígitos).
- El `data.json` público sale de una **lista blanca**: sin IDs de Garmin, nombres de actividades, GPS, nombre ni fecha de nacimiento. `dashboard/validar.py` y `tests/test_build.py` lo vigilan. Nunca un token de GitHub en el sitio.
- La FC por segundo (`serie`) y los `splits` pueden subir a la web dentro de `activity_details`, pero nunca salen en un `data.json`.
- Cookies HttpOnly/Secure/SameSite=Lax, CSRF en todo POST, tokens solo como hash, `permisos.puede_ver/puede_editar` en toda consulta de datos de una persona.
- `secretos/` (llaves de firma y de las tiendas): ignorado por git y Docker; nunca se lee, imprime, sube ni copia a otro lado.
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
- Pantallas del sitio: `tests/test_pantallas_node.py` corre `site/index.html` entero en node (`tests/dom_sitio.js`: DOM mínimo y `fetch` con las respuestas reales de cuentas de prueba) y falla si alguna pantalla lanza o hace `console.error`. Pantalla o API nueva: agrega su ruta/URL ahí.
- Construir el sitio: `.venv/bin/python dashboard/build.py` (`--day AAAA-MM-DD`, `--out ruta`). Con `GARMIN_USER_DIR=<carpeta>` usa config.yaml, plan/ y data/ de otra persona.
- Web en local: `./run_web.sh` usa la **base de producción** (lee la cadena de Secret Manager con la sesión de `gcloud`; no migra: si la revisión de la base no es la del código, no arranca; lo que se guarda ahí es real). `./run_web.sh --temporal` usa SQLite (`web/dev.db`) con las migraciones al día; para probar cambios de estructura, siempre este. En ambos modos solo escucha en esta compu, no manda correos ni habla con GitHub o Google, no usa la caché de `data.json`, y la liga o código de entrada sale en la consola.
- Emulador Android (solo `emulator-5554`, nunca el teléfono físico): `scripts/emulador.sh` levanta la web `--temporal` (log y códigos de entrada en `/tmp/ahi_web.log`), siembra datos falsos (`scripts/seed_local.py`: `admin@prueba.test`, grupo con chat y fotos), arranca el AVD `Pixel_9_API_35` e instala el APK debug (apunta a `10.0.2.2:8000`; el http solo está permitido en `src/debug`).
- Medir sin capturas: `node --experimental-websocket scripts/cdp.js '<expresión JS>'` evalúa en el WebView de la app (CDP); la UI nativa se lee con `adb -s emulator-5554 shell uiautomator dump`. Frontera app ↔ web/servidor (lo único compartido entre apps y web): `docs/CONTRATO_APP.md`.
- Admin local: `python -m web.cli crear-admin <correo>`, `invitar [--nota X]`, `importar <correo> <carpeta> [--repo-id N]`.
- Sitio estático solo con datos de Pedro: `./run_local.sh` (baja datos, construye y sirve en http://localhost:8000).
- CI: el repo será privado (3,000 min de Actions al mes; cada máquina cobra redondeado al minuto). Antes de cada push corre la suite completa en la Mac (`set -o pipefail`). `web.yml` no corre pruebas: revisión (`pip-audit`, `ruff check .`), imagen y despliegue en una sola máquina. `pruebas.yml` corre `python -m pytest -q -n auto --dist worksteal` en Linux una vez al día (solo si cambió `main`; a mano con `gh workflow run pruebas.yml`), repartido entre las máquinas de `matrix.parte` (`--parte i/n` de `tests/conftest.py`; cada prueba debe pasar sola). Pocas máquinas a propósito. Los deploys se juntan por tanda.
