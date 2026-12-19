# Plan: fuentes de datos (Health Connect, Salud de Apple) — borrador 2026-12-19

Requisitos y resultados de experimentos: `docs/REQUISITOS_FUENTES.md`. Este plan se aprueba antes de construir;
cada fase = un commit, Sonnet ejecuta, Opus revisa y publica.

## Lo que ya existe y se reusa

- `ActividadManual` (`origen` «mano»/«app») ya entra al `data.json` (`calculo` → `manual.a_actividad`), al feed, a los
  premios y a la descarga/borrado de cuenta. Las corridas de las fuentes nuevas entran por el mismo camino.
- `salidas.ocultar_duplicados` ya oculta salidas del botón ▶ que se enciman > 50 % con Garmin. Se generaliza.
- Zonas por método `edad` / `reserva` / `manual` (`dashboard/metricas/zonas.py`, `web/zonas_web.py`). Hoy la edad usa
  220 − edad.

## Fases

**F1. Servidor: corrida estándar (`web/sources/`)**
- `web/sources/standard.py`: valida la corrida estándar (inicio con zona horaria, duración, distancia, tipo, fuente,
  id en la fuente; opcionales: FC promedio/máxima, lecturas de FC `[[segundo, bpm], ...]`, FC en reposo diaria).
- `web/sources/store.py`: upsert idempotente por (persona, fuente, id en la fuente) en `ActividadManual` con
  `origen` = `hc` | `apple`; las lecturas de FC en una tabla aparte (`fc_actividad`, como `RutaSalida`): nunca salen en
  un `data.json`, feed ni grupo. Borrado en la fuente = se borra aquí.
- `web/sources/routes.py`: `POST /api/app/actividades` (lote, sesión de la app, límite de tamaño) y
  `DELETE /api/app/actividades/{fuente}/{id}`. Migración Alembic. `cuenta.py`: descarga y borrado incluyen lo nuevo.
- Pruebas `tests/test_web_sources.py`.

**F2. Duplicados para todas las fuentes**
- `web/sources/dedupe.py` reemplaza a `salidas.ocultar_duplicados`: encimadas > 50 % = la misma; gana la que trae FC;
  empate: Garmin > Health Connect / Salud > botón ▶. Se oculta (`oculta`), nunca se borra.

**F3. Zonas sin Garmin**
- Las lecturas de FC de F1 entran al motor como el `serie` de Garmin → minutos por zona y carga salen solos.
- Registro: paso opcional «año de nacimiento / FC máxima / FC en reposo» con «Saltar» (reusa los métodos de zonas).
- Reposo: el que escriba > promedio de 7 días de la fuente. Letrerito único si una corrida muestra máxima mayor.
- La tarjeta de zonas y carga sale solo si la semana tiene FC; sin edad ni máxima, pide el año de nacimiento.

**F4. Android: lectura real**
- Paquete `com.ahilallevas.app.sources` en `src/main` (sale de la prueba): permisos, lectura por changes token,
  conversión a la corrida estándar, subida en lote, revisión automática según el resultado de E3.
- Pantalla «Conecta tu reloj» (Ajustes y primer inicio): explica y pide permisos de Health Connect.
- Diagnóstico que sube con cada lote (permisos dados, app de origen, lecturas de FC por minuto, errores; nada
  personal), para revisar a distancia el Samsung del papá/hermano de Pedro con una consulta de admin.
- Aviso en el teléfono al llegar una corrida o caminata nueva (como el «tu actividad está lista» de Garmin):
  «Llegó tu corrida: 5.2 km» y al tocarlo abre la app. Solo correr/caminar, una vez por actividad, nunca por una
  reescritura ni por una que quedó oculta como duplicado (la respuesta de `POST /api/app/actividades` dice cuáles
  son nuevas y visibles). Igual en iOS (F6).
- La prueba de `src/debug` se borra al final.
- **F4c (hecho)**: quien no tiene el tubo (sin `repo_id`, instalación ni datos de Garmin) ya no ve nada de `/bienvenida`: ni en Hoy,
  ni Progreso, ni Ajustes, ni la franja de sincronizar. Su primer paso es «Conecta tu reloj» (abre la pantalla nativa en la app Android;
  fuera de ella dice «descarga la app» y puede anotar a mano); cuenta como hecho al llegar datos del teléfono. Sin «esperando historial».
  Cuando una sincronización nativa trae algo nuevo y la página está abierta, la app llama `AhiDatos.refrescar()` (docs/CONTRATO_APP.md).

**F5. Google Play** (lo hace Pedro con mi ayuda): declaración de permisos de salud en la consola, política de
privacidad actualizada. Empezar en cuanto F4 tenga una versión que mandar a prueba interna.

**F6. iOS** (cuando esté la cuenta de Apple): mismo módulo con HealthKit en `AhiCore`, misma corrida estándar.

**F7. Congelar y luego quitar el tubo** (después de F4 y F6): cuando salgan las dos apps, el repo-tubo deja de
ofrecerse a gente nueva (quien lo tiene lo conserva); cuando nadie dependa de él, se borra (tubo, Personal API key,
GitHub App, plantilla). `/reloj` de Pedro no depende del tubo.

## Decisiones de Pedro (2026-12-19)

1. FC máxima por edad: Tanaka (208 − 0.7 × edad) para todos, también para quien hoy usa el método «edad».
2. Al conectar Health Connect: solo de ahí en adelante (sin historial).
3. Health Connect se ofrece a todos, también a quien tiene el repo de Garmin (gana el repo en duplicados).
