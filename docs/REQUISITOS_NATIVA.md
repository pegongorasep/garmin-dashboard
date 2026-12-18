# Requisitos: apps nativas (Android e iOS)

Acordados con Pedro el 2026-12-18. Plan de ejecución: `PLAN_NATIVA.md`.

## 1. Qué son

- Dos proyectos nativos en este mismo repo: `apps/android/` (Kotlin, Android Studio) y `apps/ios/` (Swift, Xcode).
  Sin Kotlin Multiplatform, Flutter ni Capacitor. Solo librerías oficiales (AndroidX, Google Play Services, Firebase; en iOS, las de Apple y Firebase).
- **Android primero.** iOS después, con el mismo comportamiento.
- Cada app es: login nativo + un WebView con ahilallevas.com + pantalla nativa de salida con GPS + push nativo.
- La web en el navegador sigue existiendo igual para quien no instale la app.
- **Misma lógica en las dos apps:** el contrato (sección 8) es la referencia; los números oficiales los calcula el servidor en Python.

## 2. Registro abierto

- Se quitan las invitaciones para crear cuenta: cualquiera se registra con correo (código de 6 dígitos), Google o (en iOS) Apple.
- Lo demás del registro no cambia: nombre y casilla de privacidad (onboarding de la web).
- Las ligas para unirse a un grupo se quedan.
- Abuso: límite de códigos por correo (ya existe, 5 por hora) y además por IP; la respuesta no revela si la cuenta existe.

## 3. Login nativo

- Pantalla nativa de entrada: «Continuar con Google», «Continuar con correo» (correo → código), y en iOS «Continuar con Apple».
- Google dentro de un WebView está bloqueado por Google: el login de Google es nativo (Android: Credential Manager; iOS: Google Sign-In o `ASWebAuthenticationSession`).
- El servidor contesta con el mismo valor de sesión que hoy va en la cookie; la app lo pone como cookie del WebView y abre la web ya con sesión.
  Misma tabla de sesiones: cerrar sesión en la web también saca a la app (vuelve a la pantalla de entrada).
- Cuenta nueva: después del login nativo, la web pide nombre y privacidad (onboarding de siempre).
- Apple (solo iOS): obligatorio por la regla 4.8 de la App Store al ofrecer Google; puede dar correo oculto `@privaterelay.appleid.com`.
  Al borrar una cuenta que entró con Apple, se revoca su token con la API de Apple.

## 4. La web dentro de la app

- La app se identifica (agrega `AhiLaLlevasApp/<versión> (<plataforma>)` al User-Agent). Python decide qué sale (`ui.app`); el JS solo pinta.
- Solo dentro de la app sale el botón para salir a caminar o correr (texto por i18n; nombre provisional «Salir»).
- Dentro de la app no se ofrecen Web Push ni «instalar la app».
- Lo que Chrome hacía solo y la app debe hacer: elegir foto (galería o cámara) para chat y perfil, descargar archivos (mis datos), compartir (hoja del sistema), abrir ligas externas en el navegador (GitHub, Garmin, etc.), botón atrás de Android = atrás en la web.
- Que no se sienta como navegador (regla 4.2 de Apple): sin barras, pantalla de entrada nativa, pantalla de salida nativa, ícono y arranque propios.

## 5. La salida (GPS)

- Un solo botón y un solo modo. No se pregunta si es caminata o corrida.
- **Pantalla nativa**: tiempo, distancia y el «caminito» (la ruta dibujada, sin mapa); el ritmo aparece si la salida va de corrida. Botones Pausa / Seguir y Terminar.
- **No hay**: mapa, voz, pausa automática. No hay «versión 2» pensada.
- GPS a buena precisión todo el tiempo (≈1 punto por segundo); sigue con la pantalla apagada:
  Android con servicio en primer plano tipo `location` y notificación fija («2.3 km · 31 min»); sin permiso de ubicación en segundo plano.
- Todo se guarda en el celular mientras dura (si la app se cierra o el celular se reinicia, la salida se recupera). Nada se manda durante la salida.
- Al terminar: resumen con Guardar / Descartar. Al guardar se suben los puntos; el **servidor calcula** distancia, tiempo en movimiento, ritmo y tipo.
  Sin internet: el resumen usa los números del celular, marcado «por subir», y se sube solo después (reintentos).
- **Caminata o corrida lo decide el servidor:** corrida si al menos el 20 % del tiempo en movimiento fue más rápido que 9:00 min/km; si no, caminata.
  En el resumen hay un «cambiar» chico, opcional.
- Pantallita que explica cómo evitar que el celular cierre la app (optimización de batería de algunas marcas).
- La salida guardada cuenta como cualquier actividad registrada a mano: Tu viaje, plan, grupo, feed. Aviso al grupo al empezar y al terminar (push, tipo `grupo`, se puede apagar).

## 6. Privacidad de la ruta

- La ruta (puntos GPS) la ve **solo la persona** (en el resumen al terminar). No la ve el coach, ni el grupo, ni sale en `data.json`, ni en el feed.
- El grupo ve km y tiempo, como hoy.
- Entra en la descarga de mis datos y se borra con la cuenta.

## 7. Duplicados con Garmin

- El botón sale a todos, también a quien tiene Garmin.
- Si una salida de la app y una actividad de Garmin se enciman en el tiempo (más de la mitad), cuenta la de Garmin y la de la app se oculta (no se borra).

## 8. Contrato entre apps y servidor (lo mismo en Android e iOS)

Resumen de toda la frontera (incluye la cookie `ahi_app` y las reglas del contenedor): `CONTRATO_APP.md`.

Todo bajo `/api/app/` (JSON, sin CSRF, sin cookies salvo `sesion` donde se dice; límite de peticiones por IP).

- `POST /api/app/codigo` `{correo, idioma}` → 200 siempre (si es válido manda el código; crea la cuenta si no existe).
- `POST /api/app/entrar` `{correo, codigo}` → `{sesion, nuevo}` o 400.
- `POST /api/app/google` `{id_token, nonce}` → `{sesion, nuevo}` (el `aud` es el client id web de siempre). `GET /api/app/nonce` da el nonce.
- `POST /api/app/apple` `{id_token, code, nonce, nombre?}` → `{sesion, nuevo}` (fase de iOS).
- `POST /api/app/dispositivo` (cookie `sesion`) `{token_fcm, plataforma}` → registra el dispositivo para push. `DELETE` lo quita.
- `POST /api/app/salida` (cookie `sesion`) → guarda una salida. Idempotente por `id` (UUID que genera el celular).
  ```json
  {"id": "uuid", "inicio": "2026-12-18T07:01:02Z", "fin": "...", "zona": "America/Mexico_City",
   "pausas": [["...Z", "...Z"]],
   "puntos": [[t_ms_desde_inicio, lat, lon, precision_m, alt_m_o_null], ...],
   "celular": {"distancia_m": 5123, "duracion_s": 3840}}
  ```
  Respuesta: `{distancia_m, duracion_s, movimiento_s, ritmo_s_km, tipo: "caminar"|"correr", actividad_id}`.
- `PATCH /api/app/salida/{id}` `{tipo}`: el «cambiar». `DELETE /api/app/salida/{id}`: descartar después de guardada.
- Puente JS de la web hacia la app: `window.AhiApp.salir()` abre la pantalla de salida; `window.AhiApp.compartir(texto, url)`; la web avisa `AhiApp.sesionCerrada()` al salir.
- Push: mensaje FCM con `notification {title, body}` y `data {url, tipo, tag}`; tocarlo abre el WebView en `url`.

## 9. Tiendas (revisado 2026-12-18)

- Google Play: declarar el servicio en primer plano tipo `location` y el uso de ubicación precisa en «Contenido de la app»; el servicio arranca solo por un toque de la persona y para al terminar. Cuenta de prueba en «Acceso a la app».
- App Store: Iniciar sesión con Apple (4.8), borrar cuenta dentro de la app (5.1.1(v); ya está en Cuenta), cuenta de prueba en «App Review Information», no ser una web empaquetada (4.2).
- Cuentas: Google Play ya existe; Apple Developer ($99 USD/año) se paga al empezar iOS.
