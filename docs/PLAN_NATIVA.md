# Plan: apps nativas

Requisitos y contrato: `REQUISITOS_NATIVA.md` (sección 8 = contrato; las dos apps lo siguen al pie de la letra).
Orden: servidor primero (N1–N4), luego Android (A1–A5), luego iOS (I1–I5). Un commit local por fase con su nombre.

## Dónde vive

- `apps/android/`: proyecto de Android Studio (Kotlin, Jetpack Compose para lo nativo, `applicationId = "com.ahilallevas.app"`,
  minSdk 26, compileSdk/targetSdk 36; si falta la plataforma 36: `~/Library/Android/sdk/cmdline-tools/latest/bin/sdkmanager "platforms;android-36"`).
  Gradle wrapper dentro del proyecto; compilar con el Java de Android Studio:
  `JAVA_HOME="/Applications/Android Studio.app/Contents/jbr/Contents/Home" ./gradlew assembleDebug testDebugUnitTest`.
- `apps/ios/`: proyecto de Xcode (SwiftUI + WKWebView, bundle `com.ahilallevas.app`).
- `apps/` va en `.dockerignore` y lo excluye `ruff`. Nada de `apps/` toca `stable`.
- Secretos y archivos de Firebase (`google-services.json`, `GoogleService-Info.plist`) y llaves de firma: fuera del repo (`.gitignore`).

## Pasos que hace Pedro (consola; Claude le dice cuándo)

1. Firebase: crear el proyecto ligado al mismo proyecto de Google Cloud, agregar la app Android `com.ahilallevas.app`, bajar `google-services.json` a `apps/android/app/`.
2. Google Cloud: cliente OAuth tipo Android con el SHA-1 de la llave debug y después la de release (Credential Manager lo exige aunque el `aud` del token sea el cliente web).
3. Dar a la cuenta de servicio de Cloud Run el rol «Firebase Cloud Messaging API Admin» (o habilitar la API FCM v1 en el proyecto).
4. Play Console: crear la app, prueba interna, declaraciones de ubicación y servicio en primer plano, cuenta de prueba.

## Servidor

**N1 Registro abierto.** `/entrar` con un correo que no existe crea la cuenta (pendiente de onboarding) y manda el código;
Google igual crea cuenta sin invitación. `/invitacion/{token}` sigue sirviendo (no estorba) pero ya no hace falta; `admin` sigue pudiendo invitar.
Límite de códigos por IP además del de por correo. Textos de la pantalla de entrada sin «solo con invitación». Pruebas.

**N2 Login para la app.** `web/app_nativa.py` con `/api/app/nonce`, `/api/app/codigo`, `/api/app/entrar`, `/api/app/google`
(reusa `auth.gastar_codigo`, `google.verificar_id_token`, `auth.crear_sesion`; nada de cookies, JSON). Devuelven `{sesion, nuevo}`.
Límite por IP. `ui.app` en el cálculo cuando el User-Agent trae `AhiLaLlevasApp/`; en la app no se ofrece Web Push ni instalar.
Botón «Salir» solo con `ui.app` (llama `window.AhiApp.salir()`); al cerrar sesión la web llama `AhiApp.sesionCerrada()` si existe. Pruebas.

**N3 Push nativo.** Tabla `dispositivos` (usuario, sesión, token FCM, plataforma, creado, último uso; se borra con la sesión y con la cuenta).
`POST/DELETE /api/app/dispositivo`. `push.notificar*` manda también por FCM HTTP v1 (token de acceso del metadata server de Cloud Run;
en local/pruebas un `mandar` falso); token inválido = se borra el dispositivo. Misma lógica de tipos apagados. Pruebas.

**N4 Salidas GPS.** Migración: `actividades_manuales` gana `origen` ("mano"|"app"), `salida_id` (UUID único), `inicio`, `fin`, `oculta`;
tabla `rutas_salida` (actividad, puntos JSON). `dashboard/metricas/salida.py` puro: filtra puntos malos (precisión > 30 m, saltos imposibles),
distancia, tiempo en movimiento (fuera de pausas y parado), ritmo, tipo (≥20 % del movimiento a < 9:00 min/km = correr).
`POST /api/app/salida` (idempotente), `PATCH` (tipo), `DELETE`. Duplicado con Garmin (encimadas > 50 %) = `oculta`.
La ruta nunca sale en `data.json`/feed/coach; entra en descarga y borrado de cuenta. Push al grupo al empezar/terminar (tipo `grupo`).
Pruebas (puras con rutas sintéticas, y web).

## Android

**A1 Base.** Proyecto, ícono, splash, WebView a pantalla completa con User-Agent de la app; atrás = atrás de la web;
ligas fuera de ahilallevas.com en el navegador; elegir foto (galería/cámara) con `onShowFileChooser`; descargas; `AhiApp.compartir`.
Por ahora con login de la web dentro del WebView solo por correo (para probar). Pruebas unitarias de lo que se pueda.

**A2 Login nativo.** Pantalla de entrada (Google con Credential Manager, correo → código), guarda la sesión cifrada, la pone como cookie
`sesion` del WebView (`CookieManager`, dominio ahilallevas.com, Secure, HttpOnly) y abre la web. `AhiApp.sesionCerrada()` o un 401 → pantalla de entrada.

**A3 Salida.** `AhiApp.salir()` → pide permisos (ubicación precisa, notificaciones) con explicación; servicio en primer plano tipo `location`
con `FusedLocationProviderClient` (1 s); puntos a un archivo local (se recupera si se cierra); pantalla Compose con tiempo, distancia,
ritmo si va rápido, caminito (Canvas), Pausa/Seguir, Terminar; resumen Guardar/Descartar y «cambiar»; subida con WorkManager y reintentos;
pantallita de optimización de batería. Pruebas unitarias del cálculo en vivo y del archivo de puntos.

**A4 Push.** Firebase Messaging: permiso de notificaciones, registra el token en `/api/app/dispositivo` (y al cambiar), canal de avisos,
tocar abre la `url` en el WebView; al cerrar sesión lo quita.

**A5 Tienda.** Firma de release (llave fuera del repo), `bundleRelease`, textos de la ficha, política de privacidad (ya existe `/privacidad`; agregar la ruta GPS y la app), prueba interna.

## iOS (cuando Pedro pague Apple Developer)

**I1** Base (WKWebView, mismo puente). **I2** Login (Google, correo, Apple; servidor: `/api/app/apple` y revocar al borrar cuenta).
**I3** Salida (CoreLocation con modo de fondo `location`). **I4** Push (Firebase + llave APNs). **I5** TestFlight y App Store.
