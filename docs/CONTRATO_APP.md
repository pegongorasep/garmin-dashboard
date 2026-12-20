# Contrato app nativa ↔ web/servidor

La **única** frontera entre las apps (Android, iOS) y la web/servidor. Todo lo que no está aquí es interno de cada lado
(la pantalla de salida, el GPS, el login nativo, el caminito, etc. son código de la app; nadie más los ve).
Regla: **no se agrega nada a esta frontera sin anotarlo aquí**, y lo que se agrega debe hacerse igual en las dos apps.
Detalle de los JSON: `REQUISITOS_NATIVA.md` sección 8.

## 1. App → web (cómo se reconoce la app)

| Qué | Dónde | Para qué |
|---|---|---|
| User-Agent con `AhiLaLlevasApp/<versión> (<plataforma>)` | app: `Urls.userAgent` · servidor: `web/app_nativa.es_app` | `ui.app` en `data.json` |
| Cookie `ahi_app=android/<versión>` (o `ios/...`), HttpOnly, 1 año | app: `Inicio.cookieApp` · servidor: `app_nativa.COOKIE_APP` | lo mismo; hace falta porque el service worker pide `data.json` con el User-Agent normal |
| Cookie `sesion` | app la pone al entrar (`CookieManager`) | la misma sesión de la web |

La web nunca adivina si está en la app: Python decide `ui.app` y el JS solo pinta (botón ▶, sin Web Push, sin «instalar»).

## 2. Web → app (puente JS `window.AhiApp`)

Solo existe dentro de la app y solo en páginas de ahilallevas.com (`Urls.puedeUsarPuente`). La web siempre revisa que exista.

| Función | Hace |
|---|---|
| `AhiApp.salir()` | abre la pantalla nativa de salida (GPS). Android: `SalidaActivity`; iOS: `OutingView` a pantalla completa sobre la web (CoreLocation con `UIBackgroundModes: location`, MapKit, monito local en un `WKWebView` de 64 pt; `apps/ios/AhiLaLlevas/Outing/`). Al guardar, iOS sube la salida con el mismo `POST salida` y llama `AhiDatos.refrescar()` |
| `AhiApp.sesionCerrada()` | la web cerró sesión: la app vuelve a su pantalla de entrada |
| `AhiApp.idioma(codigo)` | `"es"` o `"en"`: el idioma de la cuenta (Python lo decide; el JS solo lo reenvía tras cargar `data.json`). La app lo aplica a todas sus pantallas nativas (salida, franja, canales de notificación, selector de zona del monito), lo guarda y no hace nada si ya es el actual o si el código no es válido. Antes de entrar manda el idioma del teléfono; al cerrar sesión se queda el último |
| `AhiApp.tema(t)` | `"light"` o `"dark"`: el tema de la web (`localStorage["tema"]`, por defecto oscuro; el JS lo manda al cargar y cada vez que se cambia). La app lo aplica a todas sus pantallas nativas (entrada, salida, franja, permiso de avisos, barras del sistema, estilo del mapa), lo guarda y no hace nada si ya es el actual o si el valor no es válido. Colores: `diseno/tokens.json` (oscuro/claro) |
| `AhiApp.conectarReloj()` | abre la pantalla nativa «Conecta tu reloj» (Health Connect; `docs/PLAN_FUENTES.md` F4b). Android (`ConnectActivity`) e iOS (`ConnectView`): la fila de Ajustes (`fuentes_fila`, Python la decide con `es_app`) queda oculta si el puente no trae esta función, así que iOS y las apps viejas no la ven. El paso «Conecta tu reloj» de Hoy (F4c, `ui.primer_inicio.barras.vista = "reloj"`) usa la misma función; con `ui.app` pero sin el puente dice que actualices la app, y fuera de la app que la descargues |
| `window.AhiDatos.refrescar()` (app -> web, al revés: la app la llama con `evaluateJavascript`) | la página vuelve a pedir `data.json` y se repinta en silencio (lo mismo que tras `franja:lista`: sin franja ni recarga). La app la llama desde `MainActivity` (mientras está en primer plano) cuando una sincronización nativa de Health Connect subió, borró o actualizó algo (`sources/DataRefresh.kt`); sin página abierta no pasa nada. Chrome normal nunca la llama |
| `AhiApp.compartir(texto, url)` | hoja de compartir del sistema (hoy la web no la usa) |

Android: `PuenteJs.kt` (`conectarReloj` -> `sources/ConnectActivity.kt`; `idioma` -> `IdiomaApp.kt`: `LocaleManager` en API 33+, preferencias y contexto envuelto en 26-32; las actividades declaran `locale` en `configChanges`, así el WebView principal no se recarga). iOS: mismo nombre y mismas funciones (`WKScriptMessageHandler`); `idioma` = aplicar ese idioma a la app (p. ej. `Bundle`/`UserDefaults["AppleLanguages"]` y refrescar las vistas nativas). `tema` = misma función: `overrideUserInterfaceStyle` en la ventana y la misma paleta de `diseno/tokens.json` en AhiCore (Android: `TemaApp`/`Paleta`).

## 3. App → servidor (API JSON en `/api/app/`, `web/app_nativa.py`)

- Entrada: `GET nonce`, `POST codigo` (`{ok: true}` siempre; la app solo avanza si llega ese 2xx), `POST entrar`, `POST google` (`{id_token, nonce}`), `POST apple` solo iOS (Sign in with Apple: `{identity_token, nonce}` con el nonce **crudo** de `GET nonce`; la app le pasa a Apple `sha256(nonce)` en hex y el servidor lo compara con el claim `nonce`; verifica RS256 contra las llaves de Apple, `iss` `https://appleid.apple.com`, `aud` `com.ahilallevas.app`, `exp`; usa `sub` y `email`, que puede ser de relay privado; guarda `usuarios.apple_sub`; `web/apple.py`) → `{sesion, nuevo}`. Android no tiene Apple.
- «¿Es tu primera vez?» (C4, `web/registro_nuevo.py`, `docs/PLAN_CUENTAS.md`): ningún inicio de sesión crea una cuenta sin preguntar. La app avisa que lo soporta con `"nuevo_ok": true` en `POST codigo`, `entrar`, `google` y `apple`; sin él (apps viejas) el servidor crea directo como antes. Si la entrada **crearía** una cuenta, `entrar|google|apple` responden `{"estado": "nuevo", "url": "/cuenta/nueva/<token>"}` (ruta relativa; la app solo acepta `/cuenta/nueva/`) y **no** hay `sesion`; con `nuevo_ok` el código por correo de una dirección sin cuenta queda en un registro pendiente (`registros_pendientes`) y `codigo` sigue contestando `{ok: true}`. La app abre esa URL (base + ruta) en un WebView **sin sesión** (Android `NuevaCuenta.kt`, iOS `NewAccountView.swift`; mismo User-Agent y cookie `ahi_app`; nunca navega fuera del sitio) con un botón «Volver» (no se creó nada). La página ofrece «Sí, soy nuevo» (crea la cuenta) o «Ya tengo cuenta» (entra con el código de la cuenta de antes y lo nuevo se liga a ella). Al terminar el servidor redirige a `/app/listo?c=<liga>[&next=/cuenta/formas]`: la app intercepta esa navegación (`Inicio.listo` / `NewAccountHandoff.parse`: solo el sitio, `c` alfanumérico, `next` solo `/cuenta/formas`), cambia la `liga` (un solo uso, 15 min) por la sesión con `POST liga` `{liga}` → `{sesion, nuevo}` (igual que una entrada) y sigue como siempre; con `next`, abre esa ruta tras entrar (Apple con correo oculto: «¿Agregas un correo?»). El enlace solo sirve en el WebView de la app (User-Agent con la marca): lo manda el servidor, nadie más puede abrirlo. Limitación: dentro de la app «Ya tengo cuenta» solo prueba la cuenta vieja con código por correo (Google no deja entrar desde un WebView).
- Push: `POST/DELETE dispositivo`. Android: `{token_fcm, plataforma: "android"}`. iOS (APNs directo, sin Firebase): `{token_apns (hex), plataforma: "ios", entorno: "production"|"sandbox"}` (sandbox = builds de Debug; el servidor guarda `ios-dev`); el DELETE lleva `{token_apns}`. La app lo manda al iniciar sesión y cuando el token o el entorno cambian, y lo borra al cerrar sesión.
- Monito (S3, `web/app_monito.py`): `GET monito` (cookie `sesion`; 401 `{"error":"sesion"}` sin ella) -> `{hash}` barato (sin bytes de la foto). Con `?bajar=1` ->
  `{hash, archivos: {nombre: texto}, foto: data URL|null, reloj: bool, zonas: [{id, nombre, viste: [ids de cosa]}], zona_inicial: id|null}`. `archivos` = `monito_salida.html`,
  `monito_salida.js`, `corredor.js`, `vestuario.js`, `tokens.css` (los mismos de `site/`) y `monito_datos.js` (generado: `window.AHI_MONITO_DATA = {foto, reloj, zonas, zona_inicial};`).
  `zonas` = las zonas con algo ganado o con un viaje en curso, con lo puesto como «Mi monito»; `zona_inicial` = la del viaje personal; si no, la del primer viaje de grupo; si no, la primera zona.
  El `hash` cambia al ganar o elegir una cosa, cambiar la foto o cambiar un dibujo. Solo datos de la propia persona.
- Salidas: `POST salida` (puntos; el servidor calcula los números; lleva `rules_version`), `PATCH salida/{id}` (tipo), `DELETE salida/{id}`.
- Actividades de Health Connect / Salud: `POST /api/app/actividades` (misma sesión, límite de tamaño y de frecuencia que `POST salida`). Cuerpo: `{fuente: "hc"|"apple", actividades: [{id, inicio, fin (ISO con zona), zona (IANA), tipo (clave de `manual.TIPOS`), distancia_m, duracion_s, app, fc_prom, fc_max, fc: [[segundos, bpm]]}], borradas: [id], reposo: [{fecha, bpm}], diagnostico: {...}}` (`web/sources/standard.py`; un solo elemento inválido rechaza el lote con 422 `{error: código}`). Respuesta: `{nuevas, actualizadas, iguales, borradas, reposo, avisar}`; `avisar` = `[{tipo: "correr"|"caminar", km}]`, solo las actividades **nuevas de este lote que quedaron visibles** tras quitar duplicados (nunca una reescritura ni un duplicado oculto). La app muestra una notificación local por elemento («Llegó tu corrida: 5.2 km» / «Llegó tu caminata: …») y al tocarla abre la app. Android: Health Connect por changes token solo desde que la persona conecta (`apps/android` paquete `sources`, `Sources.connect/disconnect/isConnected`); el token solo avanza tras un 2xx. iOS usa el mismo endpoint con `fuente: "apple"` (HealthKit en `apps/ios`: `AhiCore/.../Sources/` + `AhiLaLlevas/Sources/`, `Sources.connect/disconnect/isConnected/status`): `id` = UUID del `HKWorkout`, anclas de `HKAnchoredObjectQuery` en lugar del token (solo avanzan tras un 2xx), `zona` = zona del teléfono; el diagnóstico trae `ios` en lugar de `android`. Misma autenticación (cookie `sesion` del Keychain) y misma respuesta `avisar`.
- Números del GPS (`docs/PLAN_GPS.md` §7, `web/gps_reglas.py`): `GET gps` (pública, sin sesión) -> `{version, rules: {clave: número}}`, las claves de `apps/shared/gps_rules.json`
  (fuente única; `scripts/gps_rules.py` genera los defaults compilados `OutingRules`). La app lo pide al abrir y lo guarda; sin red o con error usa lo guardado o los defaults.
  Un valor fuera de su `min`/`max` (los de su copia compilada, no los que mande el servidor) se ignora y se queda el default. `EARTH_RADIUS_M` y `SPLIT_M` son fijos y no se sirven.
  Cada salida **congela** sus números al empezar (se guardan con la salida, también para recuperarla) y `POST salida` manda `rules_version` (entero). Hoy el servidor lo ignora:
  guardarlo y recalcular con esa versión es trabajo de G6. **iOS debe hacer lo mismo** (pedir al abrir, guardar, validar rangos, congelar por salida, mandar `rules_version`).

### Página local del monito (pantalla de salida sin red)

La app guarda TODOS los `archivos` del paquete en una misma carpeta (tal cual, con esos nombres; reemplazo de un jalón) y carga `monito_salida.html` desde ahí con
WebViewAssetLoader (mismo origen para todos; sin red). La página carga en orden `monito_datos.js` (define `window.AHI_MONITO_DATA`), `vestuario.js`, `corredor.js`,
`monito_salida.js`; fondo transparente, sin scripts en línea. Sin más datos que mandar: la app no inyecta nada.
`window.AhiMonito.poner({zona, pose, lado})`: `zona` = id de `zonas` (omitida = la última o `zona_inicial`; una desconocida = monito sin cosas), `pose` = `"quieto"|"camina"|"corre"`
(`camina` = la carrera más lenta; con «reducir movimiento» todo queda `quieto`), `lado` = `"izq"|"der"` (espejo). Se puede llamar en cada cambio de pose; solo redibuja al cambiar de zona.
Al cargar ya dibuja el monito quieto en `zona_inicial`.

App use (S4, Android; iOS must mirror): on app open (after session) and when an outing starts it asks `GET monito` and, only if the `hash` differs from the stored one, `?bajar=1`; it writes all `archivos` to a temp folder and renames it over `monito/` (`.hash` inside; the old one stays on any failure; errors silent; the outing never waits). The outing screen puts a fixed-size transparent WebView over the runner's position on the caminito, sends `poner({zona, pose, lado})` only on change (pose from pace/pause, lado from east-west heading), and falls back to the native monito without a package. Tapping it lists the package `zonas` (only with 2 or more); the choice is remembered on the device (default `zona_inicial`).

## 4. Servidor → app

- Update prompt: `GET /api/app/version?plataforma=ios|android&build=N` (public, no session; `web/app_version.py`) -> `{"accion": "nada"|"opcional"|"obligatorio", "build": latest, "url": store url}`; `Cache-Control: max-age=60`; unknown platform or non-numeric build = 400. `N` = CFBundleVersion (iOS) / versionCode (Android). The data is `web/versiones_app.json`, written by `scripts/version_app.py` (see `docs/PUBLICAR_APPS.md`). `accion` is `nada` when `N >= build` or the mode is `nada`. `url`: Play page (Android); App Store page (iOS; empty until `IOS_APP_STORE_ID` is set). Apps ask on launch and on return to foreground (at most every 10 min). `obligatorio` = blocking full screen with only «Actualizar» (over everything, sign-in included); `opcional` = dismissible prompt, «Ahora no» remembers that build (never shown again until a newer build). Any failure (offline, error, unknown value) = show nothing, never block. iOS opens `itms-beta://` when running from TestFlight (`sandboxReceipt`), else `url`; Android opens `market://details?id=com.ahilallevas.app`, falling back to `url`.

- Push FCM (Android): `notification {title, body}` + `data {url, tipo, tag}`; al tocarlo la app abre `url` en el WebView.
- Push APNs (iOS, `web/push.py`; secretos `APNS_KEY`, `APNS_KEY_ID`, `APNS_TEAM_ID`, vacíos = sin APNs): `{aps: {alert: {title, body}, sound, thread-id: tag}, url, tipo, tag}`, topic `com.ahilallevas.app`, JWT ES256. La app abre `url` en el WebView (solo rutas del sitio, `PushRules.destination`) y muestra el aviso también con la app abierta. Un token muerto (410, `BadDeviceToken`, `Unregistered`) borra la fila.
- Enlaces compartidos (Universal Links iOS / App Links Android): `GET /.well-known/apple-app-site-association` y `/.well-known/assetlinks.json` (`web/enlaces.py`, públicos). Solo `/grupos/unirse/*` abre la app; la app carga ese camino y query sobre su base en el WebView (pendiente hasta tener sesión, como un aviso tocado). Nunca `/entrar`, `/oauth`, `/mcp`, `/admin`, `/api`. La lista vive en `enlaces.py`, `AppLinks.swift` y `EnlacesApp.kt`.

## 5. No es contrato, pero la app debe cumplirlo (si no, la web se ve mal)

Son reglas del contenedor nativo, no funciones. iOS debe hacer lo mismo:
- **Todo** WebView (el principal y la ventanita del monito) ocupa todo su espacio con tamaño fijo (Android: `MATCH_PARENT`; iOS: frame/constraints fijos). Con `WRAP_CONTENT` el alto de la página vale 0: el chat se encogió y el monito no se veía. `tests/test_android_webview.py` lo vigila.
- El WebView va debajo de la barra de estado y arriba de la barra de gestos y del teclado (Android: `systemBarsPadding` + `imePadding`; iOS: safe area). La web no lee ni recibe el alto de la pantalla: lo da el propio navegador.
- Atrás de Android = atrás de la web; ligas fuera de ahilallevas.com en el navegador; elegir foto, descargar.
- Icon: generated from the same source as the PWA (`scripts/iconos_pwa.py`, `--variant app`); the app variant adds a gold ring; never hand-drawn.
- Outing map: street map (Android: Google Maps) is a passive background under our own drawing; camera set from our framing (same center and metres per point), all map gestures off, dark muted style, transparent until tiles load. iOS: same, with Google Maps or MapKit. App only; nothing on the server.
