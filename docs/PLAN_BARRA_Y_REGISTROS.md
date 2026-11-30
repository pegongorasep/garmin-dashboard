# Barra única del año y registros del tubo (aprobado por Pedro el 2026-11-30)

Reglas de siempre: AGENTS.md. Sin capturas ni navegador para revisar; español llano; un commit local por fase (sin push).

## Qué pasó (2026-11-30)
- La sincronización de una persona llegó completa (12 meses, sin errores), pero la franja se quedó en «mes 8»: un sondeo cayó
  justo entre «mes terminado» y «siguiente mes pedido», vio `ok` y dejó de preguntar.
- Error aparte: tras subir, el tubo manda `avance termina`; su sincronización ya está cerrada, así que `tubo.sinc_del_run` cae a la
  viva sin corrida, que es **la del mes siguiente**: queda `corriendo/termina` (100 %) sin haber empezado. Un `fallo` tardío hasta la mataría.

## F1. Barra de 0 a 100 % para todo el año

### Servidor
1. `tubo.sinc_del_run`: si la persona ya tiene una sincronización con ese `run_id` pero ninguna viva, devuelve None (no cae a otra).
   Con `run_id` desconocido sigue igual (la viva sin corrida). Re-correr la misma corrida en GitHub: `instrucciones` crea una nueva y de ahí sigue.
2. `sync_web`: avance global para el historial por bloques. Índice del mes (0–11) en UNA función (junto a `sincronizar.meses`, que la reusa):
   con `s.hasta`, `(s.creada.date() - hasta)//31`; sin `hasta` y sin `run_id` (aún no arranca), los meses hechos de la persona.
   Acotado a 0..BLOQUES-1. Sin `hasta` pero con `run_id` = motor viejo que baja todo de golpe: porcentaje de siempre.
   `porcentaje = round((i*100 + porcentaje_del_paso)/BLOQUES, 1)`; `tope` igual. `ok` = 100. Error = donde iba (nunca 100).
   El porcentaje nunca baja a lo largo de los 12 meses. Los demás tipos quedan idénticos.
3. `estado_de`, en este orden: (a) viva; (b) si `historial_pendiente` y la última sincronización de tipo historial o comprobación
   (la de id mayor) está `ok`: si terminó hace menos de `ESPERA_SIGUIENTE_S = 180`, un estado sintético **vivo**
   {estado "esperando", tipo "historial", paso null, porcentaje = hechos*100/12, tope = inicio del paso siguiente, texto de arranque
   con la nota del mes que viene, accion null, terminada_hace_s null}; si ya pasaron, el error «Falta tu historial» con Reintentar
   (misma forma que hoy). Ambos solo con `conexion._gh_listo(u)` y `settings.app_github`; (c) `_reciente`; (d) `_historial_fallido`.
   Cuidado: si la última historial/comprobación está en error, lo de hoy. Sin commits ni escrituras en este GET por el estado sintético.
4. `a_json`: agrega `mes` {n, total} (o null) en vivas de historial y en el sintético.
5. Texto: la nota «(mes N de 12 de tu historial)» va en TODOS los pasos vivos del historial, no solo en tres (incluido «Despertando…»).
   Al terminar el último mes: siempre `sync.al_dia` (las `nuevas` del último mes no significan nada).
6. Nada de esto cambia `/api/conexion/estado` (la guía) ni el límite por hora.

### `site/franja.js`
1. Una sola pasada: entre meses no llega terminal, así que la barra no se reinicia. Si dos estados vivos seguidos traen `tipo` distinto
   (comprobación → historial), la barra se reinicia (los dos con tipo definido).
2. Un fallo suelto de red o un 5xx al sondear no mata la franja: se sigue intentando y solo al 3.º seguido se pinta el error
   de conexión. Un sondeo bueno pone la cuenta en 0.
3. Evento nuevo `franja:mes` (solo la global) cuando `mes.n` sube respecto al último visto; `vistas.js` llama `recargarDatos()` solo si
   Hoy está mostrando la tarjeta de primer inicio en vista `historial` («Llevamos N de 12 meses»).
4. La franja sigue con la misma altura; con el texto más largo se corta con puntos suspensivos o cabe (revisa el CSS de las tres formas:
   encabezado, flotante y `franja-dentro`), también a 320 px.
5. `admin_sync.js`: sin cambios, salvo que haga falta; la fila se cierra unos segundos después de «Todo al día» del mes 12.
6. Sube `VERSION` de `sw.js` y sus aserciones.

### Pruebas (F1)
- El recorrido completo de 12 bloques por la API del tubo (instrucciones, avance, subida, avance termina) sondeando `/api/sync` en CADA
  punto, también entre `terminar` y `disparar` (disparo simulado que no crea nada todavía): siempre vivo, porcentaje no decreciente y
  estrictamente < 100 hasta el final; al final `ok` y 100. Lo mismo por `/admin/sync/<id>`.
- `avance termina` de la corrida vieja no toca la del mes siguiente; `fallo` tardío tampoco.
- Pasados 180 s sin siguiente mes: error con Reintentar; picarlo dispara el mes que toca. Sin GitHub App: nada.
- Cruce de medianoche entre bloques. Motor viejo (sin `hasta`). Comprobación → historial. Error a media cadena y reintento.
- `franja.js`: lo que se pueda con las pruebas que ya hay en `tests/test_franja.py` y `tests/fixtures/franja_carrera.js` (node).

## F2. Registros del tubo

Meta: cuando a alguien le falle, encontrar en Cloud Logging qué pasó. Nada en pantalla, ninguna tabla nueva.

### Lo que manda el tubo: lista blanca ESTRUCTURADA, nunca texto libre
`str(e)` de una excepción NUNCA sale (las de requests llevan la URL con ids). Campos (todos opcionales):
`resultado` ok|error|cancelado · `paso` (los de `PASOS`) · `error` (nombre de la clase de la excepción) · `http` (código) ·
`ruta` (camino de Garmin sin consulta, todo dígito → `N`) · `lugar` («archivo.py:línea» del último marco dentro del motor) ·
`actividades`, `detalles`, `faltan` (detalles que quedaron pendientes por 429), `esperas_429`, `esperas_5xx`, `segundos`, `subida_http`,
`subida` (subido|no_vinculado|fallo), `bloque_hasta` (fecha), `dias`, `semanas`, `motor` (VERSION_MOTOR), `evento` no se manda (sale del token).
Nunca: key, tokens, correos, nombres, ids de Garmin, GPS, repo, mensajes de excepción.

### Tubo
1. `garmin_connect.py`: un `RESUMEN` de módulo que `main()` reinicia y llena (paso, cuentas, esperas, última ruta limpia); la lógica de bajada no cambia.
2. `scripts/subir.py`: los pasos son procesos aparte, así que cada uno anota en un JSON en `RUNNER_TEMP` (como `_marca`); `instrucciones`
   anota el rango y `bajar` / `subir` lo suyo. Anotar nunca lanza ni cambia el código de salida. Ojo: `instrucciones` imprime SOLO los argumentos por stdout.
   Orden nueva `registro`: manda `POST /api/tubo/registro` (token OIDC, `TIMEOUT_AVISO`, un reintento), nunca falla, 404/403 en silencio.
   Sin archivo (falló antes) manda al menos `resultado` y `motor`.
3. `motor.yml`: último paso `if: always()`, después del de `failure()`: `python motor/scripts/subir.py registro || true` con
   `GARMIN_USER_DIR` y `RESULTADO: ${{ job.status }}`. Debe aguantar que `motor/` no exista.

### Web
1. `POST /api/tubo/registro` en `web/tubo.py`: `autenticar` como las demás; máximo 4 KB; valida por campo (enteros acotados, catálogos, regex
   ancladas con `fullmatch`, ASCII); un campo raro se descarta, no tumba; clave desconocida se ignora. Responde {"ok": true}.
   No escribe en la base (solo lee para saber quién es).
2. Escribe UN renglón JSON a stdout (`print(json.dumps(...), flush=True)`): `severity` (INFO/ERROR), `message` corto y `tubo` {usuario: id, run_id,
   evento: event_name del token, ...campos}. Cloud Run lo vuelve `jsonPayload`. Con id de usuario, nunca correo ni repo.
   Los `log.info` no salen en producción (nivel WARNING): por eso el print. Ponlo en una función chica reutilizable (`web/registro.py`).
3. Con la misma función, renglones para lo que hoy es mudo en la web: una sincronización que termina en error (`sincronizar.terminar`), la que caduca
   por 15 min sin noticias (`actual`), la subida rechazada (422: cuántos problemas, y sus textos solo si se comprueba que no llevan datos; si no, solo la cuenta),
   y el historial que se quedó sin siguiente mes si hay un punto natural sin escribir de más (no en cada sondeo). Nada de eso puede lanzar.
4. Aviso de privacidad: revisa si ya cubre registros técnicos; si no, propón la frase en el reporte (no la cambies).

### Compatibilidad
Tubo viejo + web nueva: igual que hoy. Tubo nuevo + web vieja: 404 en silencio. Orden: publicar la web y DESPUÉS mover `stable` (lo hace Opus).

### Pruebas (F2)
Lista blanca por campo (inyecta key, correo, URL con id, saltos de línea, textos enormes: nada sale en stdout ni en la petición); excepciones reales
(HTTPError 429/500/401, KeyError, KeyRechazada, SystemExit); cada orden sigue con su código de salida aunque el JSON no se pueda leer/escribir;
`instrucciones` no ensucia stdout; sin vincular 403; más de 4 KB; el paso de `motor.yml` existe y es el último.

### Documentos
AGENTS.md (tubo, `registro.py`, cómo consultarlo) con el comando:
`gcloud logging read 'jsonPayload.tubo.usuario=<id>' --limit 30 --format=json`.
