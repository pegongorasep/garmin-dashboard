<!-- Movido de AGENTS.md el 2026-12-20 para que no se cargue en cada turno. Léelo por partes con grep. -->

# Recetas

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

## Invariantes (versión completa)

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

## Cómo probar (versión completa)

- Todo: `.venv/bin/python -m pytest -q -n auto` (en paralelo; el Python del sistema no tiene pytest). Un archivo: `.venv/bin/python -m pytest -q tests/test_build.py`.
- Planes: `.venv/bin/python -m plan.simulador` (personas sintéticas y reglas de seguridad).
- Privacidad del `data.json`: `.venv/bin/python dashboard/validar.py [ruta/data.json]`.
- Pantallas del sitio: `tests/test_pantallas_node.py` corre `site/index.html` entero en node (`tests/dom_sitio.js`: DOM mínimo y `fetch` con las respuestas reales de cuentas de prueba) y falla si alguna pantalla lanza o hace `console.error`. Pantalla o API nueva: agrega su ruta/URL ahí.
- Construir el sitio: `.venv/bin/python dashboard/build.py` (`--day AAAA-MM-DD`, `--out ruta`). Con `GARMIN_USER_DIR=<carpeta>` usa config.yaml, plan/ y data/ de otra persona.
- Web en local: `./run_web.sh` usa la **base de producción** (lee la cadena de Secret Manager con la sesión de `gcloud`; no migra: si la revisión de la base no es la del código, no arranca; lo que se guarda ahí es real). `./run_web.sh --temporal` usa SQLite (`web/dev.db`) con las migraciones al día; para probar cambios de estructura, siempre este. En ambos modos solo escucha en esta compu, no manda correos ni habla con GitHub o Google, no usa la caché de `data.json`, y la liga o código de entrada sale en la consola.
- Emulador Android (solo `emulator-5554`, nunca el teléfono físico): `scripts/emulador.sh` levanta la web `--temporal` (log y códigos de entrada en `/tmp/ahi_web.log`), siembra datos falsos (`scripts/seed_local.py`: `admin@prueba.test`, grupo con chat y fotos), arranca el AVD `Pixel_9_API_35` e instala el APK debug (apunta a `10.0.2.2:8000`; el http solo está permitido en `src/debug`).
- Medir sin capturas: `node --experimental-websocket scripts/cdp.js '<expresión JS>'` evalúa en el WebView de la app (CDP); la UI nativa se lee con `adb -s emulator-5554 shell uiautomator dump`. Frontera app ↔ web/servidor (lo único compartido entre apps y web): `docs/CONTRATO_APP.md`.
- InBody en producción (Cloud Run Job `ahi-cli`): `gcloud run jobs execute ahi-cli --args="-m,web.cli,inbody-reciente,--correo,<correo>,--n,30"` (solo mira; marca con `gemela` las fechas con día y año cruzados y los mismos valores) y `...,inbody-quitar,--correo,<correo>,--fecha,AAAA-MM-DD[,--si]` (sin `--si` solo muestra; con `--si` quita esa medición por `cambios.aplicar_cambio` e imprime el id para `deshacer-cambio`). Fechas: `web/inbody_fecha.py` (año primero, nunca futuras, `es_gemela`).
- Admin local: `python -m web.cli crear-admin <correo>`, `invitar [--nota X]`, `importar <correo> <carpeta> [--repo-id N]`.
- Sitio estático solo con datos de Pedro: `./run_local.sh` (baja datos, construye y sirve en http://localhost:8000).
- CI: el repo será privado (3,000 min de Actions al mes; cada máquina cobra redondeado al minuto). Antes de cada push corre la suite completa en la Mac (`set -o pipefail`). `web.yml` no corre pruebas: revisión (`pip-audit`, `ruff check .`), imagen y despliegue en una sola máquina. `pruebas.yml` corre `python -m pytest -q -n auto --dist worksteal` en Linux una vez al día (solo si cambió `main`; a mano con `gh workflow run pruebas.yml`), repartido entre las máquinas de `matrix.parte` (`--parte i/n` de `tests/conftest.py`; cada prueba debe pasar sola). Pocas máquinas a propósito. Los deploys se juntan por tanda.

## Restaurar un respaldo de producción

`respaldo.yml` (diario 09:00 UTC) deja `gs://<bucket>/respaldos/AAAA-MM-DD.sql.gz`; `prueba_respaldo.yml` (lunes) restaura el último en un Postgres desechable y revisa que esté completo. Para restaurar de verdad:

1. `gcloud storage cp gs://<bucket>/respaldos/<fecha>.sql.gz .` y `gunzip`.
2. Con una base vacía de Neon: `psql "$DATABASE_URL" < respaldo.sql` (la cadena se pega en la terminal desde Secret Manager, nunca en el chat).
3. `alembic -c web/alembic.ini stamp head` si la tabla `alembic_version` no vino en el respaldo.

## Simulación de uso (varias personas, varios días)

`scripts/sim/` (guía completa: `scripts/sim/README.md`): arranca la web real en `127.0.0.1:8031` con una SQLite nueva en una carpeta de corrida, correo y push
grabados en archivos (`correo.log`, `push.log`) y un reloj en `reloj.json` (`app.state.reloj`, más `web.modelos.ahora` y `date.today()` parchados en
caliente solo en los procesos de la simulación). `servidor.py iniciar --nuevo|parar`; `dia.py ahora|fijar|avanzar|cerrar-dia|correo|suscribir|estado|premios`
(el director); `actividad.py` (un reloj/teléfono que sube por `POST /api/app/actividades`); `telefono.js` (un Chrome móvil por persona por CDP: `abrir`,
`ver`, `tocar`, `escribir`, `tecla`, `desplazar`, `atras`, `subir-foto`, `esperar`, `consola`, `cerrar`); `GUIA_PERSONA.md` es lo que se le da a cada agente.
Nunca toca producción ni el teléfono/emulador; puerto 8031 (no 8000/8001). Pruebas: `tests/test_sim_arnes.py` (sin Chrome).

## Pedir a una sola cuenta que relea o mande diagnóstico

`gcloud run jobs execute ahi-cli --args=pedir-fuentes,<correo|nombre|usuario>,--releer,--dias,7,--diagnostico` (ensayo; agrega `--si` para aplicarlo).
Sube contadores de esa cuenta (`usuarios.fuentes_*`); su app lo obedece en la siguiente subida, sin actualizar la app. Para todas las cuentas: `RESCAN_ID` / `DIAGNOSTIC_ID` en `web/sources/config.py`. Luego mira con `diagnostico-fuentes` y `sueno-reciente`.
