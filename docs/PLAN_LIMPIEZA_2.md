# PLAN_LIMPIEZA_2: revisión técnica (Clean Code, sin capas nuevas)

Acordado con Pedro el 2026-12-17. Objetivo: menos copias, nombres claros, un solo lugar para cada regla. Sin Clean
Architecture (nada de repositorios, interfaces ni capas). Cada fase = un commit local con el nombre de la fase.

Fuera de este plan (decidido): los validadores largos (`cuerpo_forma.medicion_desde_form`, `manual.validar`,
`inbody_haiku._validar`, `validar.problemas`) y los `except Exception` que ya tienen sentido. V8 (limpieza de Viajes)
sigue en `historial/PLAN_VIAJES.md` y va después de V7.

## Reglas de la hora (decididas con Pedro)

1. **Una actividad cuenta en el día del reloj donde se hizo.** `startTimeLocal` de Garmin tal cual; a mano, la fecha
   que la persona pone. Nunca se convierte. (Ya funciona así; no se toca.)
2. **«Hoy» de cada persona = su zona horaria** (`perfil.zona_horaria`; `cfg["timezone"]` es el mismo valor). Si el
   teléfono está en otra zona, **la web la cambia sola y avisa una vez** («Cambiamos tu hora a Madrid»). Así Hoy, la
   semana y las notificaciones (19:00 locales) siguen a la persona.
3. **Los momentos (chat, cambios, avisos) se guardan en UTC** y se muestran en la zona de **quien mira**.
4. En lo de grupo, **cada miembro usa su propio «hoy»**, no el de quien hizo la acción.

## Fases

### H1 · `web/hora.py`: un solo lugar para la zona y el «hoy» (sin cambio de comportamiento)
- `dashboard/fechas.py`: constante `ZONA_DEFAULT = "America/Merida"` (el motor no importa de `web/`).
- `web/hora.py` (sin `router`): `zona_de(crudo_o_cfg) -> str` (lee `perfil.zona_horaria` o `timezone`; cae a
  `ZONA_DEFAULT`; zona inválida también cae al default), `hoy_de(reloj_o_ahora, crudo) -> date`,
  `local(instante_utc_naive, zona) -> datetime` (UTC naive → hora local con tz).
- Reemplaza: las 4 funciones de «hoy» (`ajustes_web.hoy_de`, `mcp_servidor._hoy`, `viaje_grupo.hoy_de`,
  `cuentas_prueba._hoy`), cada `"America/Merida"` escrito a mano en `web/` y `dashboard/` (salvo listas de opciones
  como `onboarding.ZONAS` y datos de prueba) y las conversiones `.replace(tzinfo=ZoneInfo("UTC")).astimezone(...)`
  de `calculo.py`, `cambios.py`, `ajustes_web.py`, `avisos.py`.
- Prueba: `tests/test_hora.py` (zona ausente, inválida, cambio de día a medianoche en dos zonas).

### H2 · Grupo: cada miembro con su «hoy»
- `viaje_grupo.elegir` (y lo que abre tramos para varios: `entra`, `revisar`, etc.) calcula `desde`/`previo_km` de
  cada miembro con `hora.hoy_de` de ese miembro, no con el `hoy` de quien hizo la acción. Las firmas pueden seguir
  recibiendo `hoy` para quien actúa.
- Prueba: grupo con un miembro en Mérida y otro en Madrid; Mérida inicia el lunes 23:00; el de Madrid queda con
  `desde` = martes y su `previo_km` del martes.

### H3 · La zona sigue al teléfono
- JS (al abrir la app, solo la propia persona, nunca el coach viendo a un atleta): compara
  `Intl.DateTimeFormat().resolvedOptions().timeZone` con la zona que trae el `data.json` (agregar `ui.zona` si no
  existe; clave nueva = lista blanca en `validar.py`). Si difiere, `POST /api/zona` con CSRF como los demás POST del
  sitio.
- Ruta (`web/zona.py` o dentro de `ajustes_web.py`): valida con `ZoneInfo`, solo cambia la zona de quien manda,
  escribe con `cambios.aplicar_cambio` (como el formulario de Ajustes) y deja un aviso de una vez
  «Cambiamos tu hora a {lugar}» (reusar el mecanismo de avisos de `cambios.avisos_de` si encaja). Textos por i18n
  es/en. Tope: una vez por zona distinta (si ya es esa, 204 sin escribir).
- `sw.js` VERSION +1 y sus aserciones; `tests/test_pantallas_node.py` con la URL nueva.
- Pruebas: zona distinta cambia y avisa; misma zona no escribe; zona inválida 400; sin sesión 303/401; coach no.

### L1 · `web/atleta.py`: utilerías fuera de una página de rutas
- Mueve de `ajustes_web.py` a `web/atleta.py` (sin `router`): `crudo_de`, `plan_guardado`, `resolver`, `prefijo` (y
  lo que necesiten). Actualiza los ~12 llamadores (`aw.` → `atleta.`). Sin re-exportar desde `ajustes_web`.
- Quita los imports tardíos que existían por el ciclo (p. ej. `viaje_grupo` en `calculo.calcular`).

### L2 · `deshacer(db, donde, e)`: un solo bloque de «anota y deshaz»
- En `web/db.py` (o `web/errores.py`): `def deshacer(db, donde: str, e: Exception | None = None)` que hace el
  `log.warning("%s (%s)", donde, type(e).__name__)` y el `try: db.rollback() except Exception: pass`.
- Reemplaza las ~20 copias (`avisos.py`, `viaje_grupo.py`, `tubo.py`, `chat.py`, `viaje*.py`, `push.py`...). Mismos
  mensajes de log.

### L3 · `calculo.calcular` en pasos con nombre + parámetros por nombre
- `calcular(db, usuario, *, ahora_utc=None, ...)`: todo lo opcional solo por nombre. Igual (`*,`) en funciones no-ruta
  con 7+ parámetros: `viaje.pasaporte`, `viaje.filas_viaje`, `viaje.textos_viaje`, `feed.feed`, `sync_web.pedir_de`,
  `avisos.chat_mensaje`, `conexion.vuelta`/`google.vuelta` si no son rutas.
- El cuerpo de `calcular` queda como lista de pasos: `_ui_recordatorio`, `_ui_viaje`, `_ui_avisos`, etc.
- JS: `mapaSVG(d, rs, ruta, km, todo, alt, tramos, geo)` (`site/viaje.js`) recibe un objeto. VERSION +1.

### L4 · `site/vista_semanas.js`
- Saca de `site/app.js` la sección «semanas navegables: selector, esta semana, calendario» a `site/vista_semanas.js`
  (receta de archivo nuevo de AGENTS.md: `ESTATICOS_SITE`, `index.html`, `catalogo.html` si aplica, VERSION +1).

### L5 · Basurita
- Quita el parámetro sin uso `desc_de` (`web/plan_web.accion`) y `paquete.a_archivos` (solo la usaban pruebas).
- Quita la fachada `dashboard/metrics.py`: cada llamador importa de `dashboard.metricas.*`. Toca `garmin_connect.py` y
  `dashboard/paquete.py` (archivos de `stable`: mover `stable` tras el despliegue). Actualiza AGENTS.md.
