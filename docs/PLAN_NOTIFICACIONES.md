# Plan: cuenta regresiva, botón de actividad y notificaciones

Estado: construido (F1, F2, N1 a N4 y Cierre). Fecha: 2026-11-28. Aprobado por Pedro («ya puedes planear y ejecutar»). Un commit y un despliegue por fase; Sonnet ejecuta, Opus revisa.
Reglas: AGENTS.md (Python decide, i18n es/en, altura fija, CSP sin scripts en línea, VERSION del SW, lista blanca). Sin probar en el navegador.
No se toca nada de `stable` (motor.yml, scripts/subir.py, garmin_connect.py, dashboard/paquete.py).
Marcas: **[P]** decidido por Pedro, **[S]** detalle que fijó Claude.

## F1. Cuenta regresiva en Hoy

- [P] Renglón en Hoy siempre que haya una carrera por venir, aunque falte un mes: ícono de medalla, nombre, «faltan N días», fecha. Toca → Plan.
- [P] A 7 días o menos crece a tarjeta: «Faltan N días» (grande), nombre y fecha larga, y «Te quedan N sesiones antes de la carrera»
  (solo las pendientes de la semana en curso y hasta la carrera; [S] sin ese dato, la línea no sale). «Mañana es tu X. Hoy descansa o
  muévete suave.» «¡Hoy es tu X! Disfrútala.» Sin ritmo sugerido.
- [P] Se esconde cuando se detecta la carrera (hay una corrida con `carrera` ese día, `metricas/carreras.marcar`): queda la celebración y
  la tarjeta de resultado que ya existen. [P] También al pasar el día. Después, la siguiente carrera.
- Fuente: la misma que `grupos_resumen` (`plan.eventos` tipo carrera) más la meta; la más próxima, sin duplicar meta y evento del mismo día.
  Con y sin plan. Campo `data.json` › `cuenta_regresiva` (a `CLAVES` de validar.py; None/ausente = nada): {nombre, fecha, dias, modo: "renglon"|"tarjeta", quedan}.
- Va después del saludo y los avisos, antes de «Esta semana». Al coach también se le muestra, con texto de atleta (`deCoach()`).
- Componente en el catálogo (`/diseno`).

## F2. Botón «+ Registrar actividad»

- [P] Con Garmin (`repo_id`): un + chico (mínimo 44 px de toque, con aria-label) en el encabezado de la tarjeta «Tus corridas»; sin plan, en el de la
  tarjeta de la semana (o, si esa tarjeta no sale por no haber actividad, en «Recuperación»; si tampoco, botón actual).
- [P] Sin Garmin: un solo botón grande «+ Registrar actividad» en Hoy; «¿Corriste? Anótalo» sale de Hoy y se queda en Plan.
- [P] Coach: igual, según si el atleta tiene Garmin. Python decide: `ui.primer_inicio.discreto` (bool).

## N1. Base de notificaciones (Web Push)

- Sin dependencias ni secretos nuevos: cifrado aes128gcm (RFC 8291) y VAPID (RFC 8292) con `cryptography`/`pyjwt`; la llave VAPID se deriva de
  `SECRET_KEY` (HKDF con etiqueta fija). Si se rota SECRET_KEY las suscripciones viejas se borran solas al fallar. Prueba con el vector de RFC 8291.
- `web/push.py`: cifrar, firmar, `enviar(...)` con httpx, 3 s de tope, nunca truena ni tumba la petición; 404/410/403 borra la suscripción.
  Síncrono (Cloud Run congela la CPU al responder), en paralelo si hay varias. **Lista blanca de servidores** (https, sin puerto ni usuario:
  `fcm.googleapis.com`, `*.push.apple.com`, `updates.push.services.mozilla.com`, `*.notify.windows.com`): evita que la web llame a donde sea. Sin redirecciones.
- Migración 0025: `suscripciones_push` (endpoint único, p256dh, auth, usuario, sesión, creada), `notificaciones_apagadas` (usuario, tipo; sin fila =
  prendida), `notificaciones_enviadas` (usuario, clave única, fecha; para no repetir). En `cuenta.py` (descarga sin endpoint ni llaves; borrado) y `datos_prueba.py`.
- La suscripción va ligada a la sesión: al salir se borra; no se manda a sesiones vencidas; si otra cuenta se suscribe en ese navegador, se la queda. Máximo 10 por persona.
- Página `/notificaciones` (liga en Ajustes): «Activar en este dispositivo» / «Desactivar aquí», los cuatro interruptores (todos prendidos de inicio [P]),
  «Mandarme una de prueba», y explicación en iPhone sin instalar (hay que agregarla a inicio) y con permiso bloqueado. JS en `web/estaticos/notificaciones.js`.
- `sw.js`: `push` (siempre muestra; título, cuerpo, `tag`, ícono) y `notificationclick` (enfoca o abre una ruta **propia**, que empiece con `/` y no `//`).
- Tarjeta cerrable en Hoy una vez por teléfono: «Activa las notificaciones» → `/notificaciones`; solo si el navegador puede y el permiso es "default". No al coach.
- Aviso de privacidad: un párrafo (el aviso pasa cifrado por Google/Apple/Mozilla/Microsoft). [S] Sin cambiar VERSION_AVISO si eso obliga a todos a volver a aceptar.

## N2. Reacciones, comentarios y cambios del coach

- Reacción y comentario: al dueño de la actividad, nunca a uno mismo. [S] El comentario avisa también a quien ya comentó ahí, si todavía puede verlo.
  [S] Una reacción de la misma persona a la misma actividad avisa una sola vez. Respeta permisos y pausas al momento de mandar.
  [S] El texto del comentario no sale en la notificación (pantalla bloqueada): «Ana comentó tu corrida».
- Coach: al atleta, cuando otra persona (o su IA) aplica un cambio; mismo texto que `avisos_de`. No por tu propia IA ni por «sistema». [S] Máximo una cada 10 min por coach.
- Cada quien en el idioma de su cuenta.

## N3. Ya quedó tu corrida

- En `/api/tubo/subida`, después de guardar: corridas **nuevas de hoy o ayer** (su zona horaria). Nunca en la carga del historial ni en la primera subida.
  [S] No se manda si esa sincronización la pidió la persona desde la web (ya está en la app). Una por corrida.
- «Ya quedó tu corrida: 5.2 km, sesión cumplida» (sin sesión: solo km y minutos; varias: «2 corridas»; carrera: «¡Terminaste tu carrera!»).
  El resultado sale del data.json calculado. Un fallo aquí nunca cambia la respuesta al tubo.

## N4. Te faltan sesiones

- [P] Una vez a la semana; [S] jueves a las 10:00 de Mérida, solo con plan en curso y sesiones pendientes: «Te faltan 2 sesiones esta semana».
  No si está marcado enfermo/lesión/viaje esa semana.
- `python -m web.cli notificar-semana` (idempotente por semana) y `.github/workflows/notificar.yml` (cron y manual) que corre el Job `ahi-cli`, como `respaldo.yml` se autentica.

## Cierre

AGENTS.md (mapa, última migración, VERSION), `docs/README.md`, `docs/DUDAS.md`.
