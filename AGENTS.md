# AGENTS.md: guía para cualquier agente que llegue sin contexto

Este archivo se carga en cada turno: aquí va solo lo que aplica siempre. Lo detallado se busca con grep cuando hace falta:
- `docs/MAPA_MODULOS.md`: qué hace cada módulo (web/, dashboard/, site/, apps, workflows).
- `docs/RECETAS.md`: invariantes y pruebas en versión completa, y pasos para clave de config, campo de data.json, dato InBody, texto, ruta, migración, archivo de site/.
- `docs/DETALLE_MODULOS.md`: reglas finas de cada módulo (Tu viaje, chat, avisos, vestuario...).
- `docs/CONTRATO_APP.md`: frontera apps nativas ↔ web.

## 1. Qué es

- **Ahí la Llevas** (https://ahilallevas.com): web de entrenamiento con datos de Garmin Connect y de las apps nativas (iOS/Android). Registro abierto.
- Este repo es el **motor** (Python en `dashboard/` y `plan/`, JS que solo pinta en `site/`), la **web** (`web/`, FastAPI + SQLAlchemy/Alembic) y las apps (`apps/ios`, `apps/android`).
- Cada persona con Garmin tiene un repo-tubo (de `plantilla_v5/`) que baja sus datos y los sube a la web. La web guarda en la base (SQLite local, Postgres/Neon en producción) y calcula el `data.json` de cada quien al pedirlo.
- Idioma: **todo código, identificadores y comentarios nuevos en inglés**. Lo que ve el usuario pasa por el catálogo es/en (`i18n/`).

```
Garmin -> repo-tubo: motor.yml (etiqueta `stable`) -> garmin_connect.py -> scripts/subir.py (dashboard/paquete.py, lista blanca)
  -> web: POST /api/tubo/* (OIDC) -> web/datos.py -> tabla datos_garmin
  -> web/calculo.py -> dashboard/build.py -> data.json (lista blanca) -> GET /data.json -> site/*.js lo pinta
Apps nativas -> POST /api/app/actividades (web/sources/)
```

## 2. Mapa corto (el completo: `docs/MAPA_MODULOS.md`)

- `dashboard/`: motor puro (`build.py` + `construir/`, `metricas/`, `ajustes.py` + `defaults.yaml`, `validar.py`, `paquete.py`, `i18n.py`).
- `plan/`: motor de planes v6 (`motor_v6.py`, `simulador.py`).
- `web/`: un módulo por tema con `router = APIRouter()` y dependencias de `web/deps.py`, registrado en `crear_app()` de `web/app.py` (`sitio` siempre al final). `cambios.py`, `permisos.py`, `calculo.py`, `modelos.py`, `alembic/`, `plantillas/`, `estaticos/`.
- `site/`: JS sin librerías que solo pinta (`base.js`, `app.js`, `vista_*.js`, `componentes.js`); `tokens.css`, `iconos.js`, `i18n/*.json` son generados.
- `apps/ios` (SwiftUI + `AhiCore`), `apps/android`, `i18n/`, `aprende/`, `scripts/`, `tests/`, `docs/` (`docs/README.md` dice qué está vigente).
- Imports siempre de paquete (`from dashboard.metricas import semana`); nada de `sys.path` salvo los puntos de entrada que se corren como archivo.

## 3. Reglas de las recetas (los pasos completos: `docs/RECETAS.md`)

- Clave nueva de `config.yaml` o de `data.json`: siempre con valor por defecto; configs y datos viejos deben seguir funcionando y el sitio tolera claves ausentes. Clave de primer nivel de `data.json` → `CLAVES` en `dashboard/validar.py`.
- Texto nuevo: misma clave en `i18n/es.yaml` y `en.yaml`; para el JS empieza con `sitio.`; regenera `site/i18n/*.json` con `.venv/bin/python dashboard/build.py` y versiónalos.
- Ruta nueva: **nunca `async def`**; todo POST con `form=Depends(formulario)` (CSRF); datos de una persona solo vía `permisos.puede_ver/puede_editar` (si no, 404); escrituras a ajustes/planes/inbody solo por `cambios.aplicar_cambio`; prueba con `web_ctx`.
- Migración: `web/alembic/versions/00NN_*.py` siguiente número, columnas nuevas nullable o con default; si guarda algo de una persona, revisa `web/cuenta.py`.
- Archivo nuevo de `site/`: `ESTATICOS_SITE` en `web/sitio.py`, cárgalo en `site/index.html`, sube `VERSION` en `site/sw.js` y sus aserciones en las pruebas.
- Cambió algo del sitio: sube `VERSION` en `site/sw.js`.

## 4. Invariantes y «no hagas»

Seguridad y privacidad
- **Nunca leas, imprimas ni copies `.env`** (correr `garmin_connect.py`, que lo lee por dentro, sí se vale). Nunca leas ni muevas `secretos/`.
- La key de Garmin nunca en el chat ni en archivos (solo secreto `PERSONAL_API_KEY` de GitHub). Secretos (`DATABASE_URL`, `SECRET_KEY`...) solo en Google Secret Manager.
- El `data.json` sale de una **lista blanca**: sin IDs de Garmin, nombres de actividades, GPS, nombre ni fecha de nacimiento; la FC por segundo y los `splits` nunca salen. `dashboard/validar.py` y `tests/test_build.py` lo vigilan. Nunca un token en el sitio.
- Cookies HttpOnly/Secure/SameSite=Lax, CSRF en todo POST, tokens solo como hash.
- Admin en producción: Cloud Run Job; nunca la cadena de la base en la compu (única excepción: `./run_web.sh`, ver CLAUDE.md).

Compatibilidad
- No rompas los archivos de `stable` (`motor.yml`, `scripts/subir.py`, `garmin_connect.py`, `dashboard/paquete.py` y lo que importan): los repos-tubo los reciben sin tocar nada.
- Dependencias fijas con `==`: motor `requirements.txt`, web `web/requirements.txt`, pruebas `requirements-dev.txt`.

Código y diseño
- JS nuevo o tocado: renglones de máximo 140 caracteres, un paso y una declaración por renglón, nombres descriptivos en inglés.
  `tests/test_js_estilo.py` no deja que suban los renglones largos; si bajan, actualiza la base en el mismo commit (`docs/PLAN_JS_LEGIBLE.md`).
- Lógica en Python; el JS solo pinta lo que Python decide. **Sin librerías de JS.** Colores y espacios solo con variables de `tokens.css`.
- **Altura fija**: elegir no cambia la altura de nada; solo expandir/colapsar. Ranuras en `em`/`lh`, sin cambiar `font-weight` al elegir, gráficas de altura fija.
- Solo la web (ahilallevas.com); sin respaldos para Pages.
- No edites a mano lo generado (`site/tokens.css`, `site/iconos.js`, `site/i18n/*.json`). No toques `.claude/worktrees/`.
- Antes de un push: `git pull --rebase`. Nunca saltes hooks de git (`--no-verify`).

Planes
- Solo el motor v6; el plan se genera al crearlo, sin ajuste semanal. «Repetir semanas» guarda `corrida.saltos` (detalle en `docs/DETALLE_MODULOS.md`). El coach (MCP) hace cambios conservadores; con dolor, parar y descansar.

## 5. Cómo trabajar y probar

- Todo: `.venv/bin/python -m pytest -q -n auto` (el Python del sistema no tiene pytest). Un archivo: `.venv/bin/python -m pytest -q tests/test_x.py`. Antes de cada push, la suite completa con `set -o pipefail`.
- Planes: `.venv/bin/python -m plan.simulador`. Privacidad: `.venv/bin/python dashboard/validar.py [ruta]`. Pantallas: `tests/test_pantallas_node.py` (pantalla o API nueva: agrégala ahí).
- Web local: `./run_web.sh --temporal` (SQLite, migraciones al día; úsalo para todo cambio de estructura). `./run_web.sh` sin flag usa la **base de producción**: solo mirar.
- Emulador: solo `emulator-5554` (`scripts/emulador.sh`), nunca el teléfono físico. iOS: `cd apps/ios && xcodegen generate && xcodebuild ...` (ver `docs/MAPA_MODULOS.md`).
- **Bug**: primero una prueba que falle y lo reproduzca, luego el arreglo. Función nueva con lógica: su prueba en el mismo commit.
- **Revisar código**: reporta solo problemas reales, con archivo:línea y el caso concreto que falla; cero hallazgos es una respuesta válida. Nada de «considera agregar...» sin un caso.
- **Ahorro de contexto**: busca con grep y lee rangos, no archivos enteros; salidas de pruebas cortas (`-q`, `| tail`); reportes de subagentes de ≤15 líneas.
