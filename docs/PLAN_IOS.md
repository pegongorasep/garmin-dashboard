# Plan: app de iOS (espejo de la app de Android)

Borrador para Pedro (2026-12-18). Requisitos: `REQUISITOS_NATIVA.md`; frontera única app ↔ web: `CONTRATO_APP.md` (iOS la sigue
al pie de la letra; si algo nuevo cruza la frontera, se anota ahí y se hace igual en Android); salida 2: `PLAN_SALIDA2.md`.
Reemplaza el bosquejo I1–I5 de `PLAN_NATIVA.md`. Código, nombres y comentarios en inglés; textos de pantalla en es/en.

## Dónde vive y cómo se prueba sin capturas

- `apps/ios/project.yml` (XcodeGen; el `.xcodeproj` se genera y no se versiona), app `AhiLaLlevas` (bundle `com.ahilallevas.app`),
  y el paquete Swift `apps/ios/AhiCore/` con toda la lógica pura (sin UIKit), que se prueba con `swift test` en la Mac, sin simulador.
- Web local: `./run_web.sh --temporal` + `scripts/seed_local.py` (códigos de entrada en `/tmp/ahi_web.log`). El simulador ve
  `http://localhost:8000` directo; el build Debug apunta ahí (`NSAllowsLocalNetworking` solo en Debug). `scripts/simulador.sh` = el `emulador.sh` de iOS.
- Revisión de un agente, nunca con capturas ni `simctl io screenshot`:
  1. `swift test` (lógica) y `xcodebuild test -scheme AhiLaLlevas -destination 'platform=iOS Simulator,name=iPhone 16,OS=18.1'` (XCUITest).
  2. XCUITest consulta la accesibilidad: cada control tiene `accessibilityIdentifier` (`outing.start`, `outing.time`, `outing.distance`…);
     se leen `label`, `exists` y `frame` (p. ej. `app.webViews.firstMatch.frame` = el área segura completa).
  3. Autorrevisión en Debug: con el argumento `-AHI_SELF_CHECK` cada WKWebView, al cargar, corre `evaluateJavaScript` con
     `{w: innerWidth, h: innerHeight, puente: !!window.AhiApp}` y lo escribe con `Logger(subsystem: "com.ahilallevas.app", category: "check")`;
     se lee con `xcrun simctl spawn booted log show --last 2m --predicate 'subsystem == "com.ahilallevas.app"'`. Alto 0 = falla (la lección de `MATCH_PARENT`).
  4. GPS falso: `xcrun simctl location booted start --speed 3 <lat,lon> <lat,lon> …`; push falso: `xcrun simctl push booted com.ahilallevas.app tests/ios/push.apns`.
  5. Guardias en pytest: `tests/test_ios_webview.py` (todo WKWebView con marco fijo o pegado al área segura), `tests/test_icono_ios.py`,
     `tests/test_ios_paridad.py` (cada `*Test.kt` de Android tiene su `*Tests.swift` con los mismos casos).
- `webView.isInspectable = true` solo en Debug (para que Pedro use el Web Inspector de Safari si quiere; los agentes no).

## 1. Paridad Android → iOS

«1:1» = lógica pura que se porta a `AhiCore` línea por línea, con las mismas pruebas (mismos números de entrada y salida que el `*Test.kt`).

| Android | iOS | 1:1 |
|---|---|---|
| WebView a pantalla completa, `systemBarsPadding`/`imePadding` | `WKWebView` en `UIViewRepresentable`, pegado al área segura y al teclado; fondo de marca | |
| UA `… AhiLaLlevasApp/<v> (android)` (`Urls.userAgent`) | `applicationNameForUserAgent = "AhiLaLlevasApp/<v> (ios)"`; mismo UA en `URLSession` | `Urls` → `AppURLs` |
| Cookie `ahi_app=android/<v>` y `sesion` (`Inicio.cookieApp`/`cookie`) | `ahi_app=ios/<v>` y `sesion` en `WKHTTPCookieStore` antes de cargar (HttpOnly, Secure, Lax, mismas edades) | `Inicio` → `Startup` |
| Service worker de la web | `WKAppBoundDomains` = ahilallevas.com (+ localhost en Debug): sin eso WKWebView no corre service workers | |
| Puente `AhiApp` (`PuenteJs`: `salir`, `sesionCerrada`, `idioma`, `compartir`), solo en el sitio | `WKScriptMessageHandler` + script de usuario que define `window.AhiApp` con las mismas 4 funciones; solo en el origen base | `puedeUsarPuente` |
| Atrás de Android = atrás de la web | `allowsBackForwardNavigationGestures` (deslizar desde la orilla) | |
| Ligas externas al navegador | `decidePolicyFor` → `UIApplication.open` (Safari) | `esInterna` |
| Elegir foto (galería/cámara) | nativo de WKWebView en `<input type=file>`; requiere `NSCameraUsageDescription` | |
| Descargas (mis datos) | `WKDownloadDelegate` → archivo temporal → hoja de compartir («Guardar en Archivos») | |
| `AhiApp.compartir` | `UIActivityViewController` | |
| `esEntrar` / 401 / `sesionCerrada` → pantalla de entrada | igual (navegación a `/entrar` o 401 → borra sesión y vuelve a entrada) | `esEntrar` |
| Login: Google (Credential Manager), correo → código | Google con `GoogleSignIn` (`serverClientID` = cliente web, así `aud` es el de siempre; con `nonce`), correo → código, **Sign in with Apple** (`ASAuthorizationAppleIDProvider`) | `correoValido`, `soloCodigo`, `ApiApp` |
| Sesión cifrada (Keystore + AES/GCM) | Keychain (`kSecAttrAccessibleAfterFirstUnlockThisDeviceOnly`) | |
| Idioma (`IdiomaApp`) | `AppLanguage`: guarda el código en `UserDefaults` y carga textos del `.lproj` elegido al momento (sin reiniciar) | `IdiomaApp.decidir` |
| Pantalla de salida Compose, estado Listo directo | SwiftUI; Listo al abrir, pide «Al usar la app», GPS calentando sin guardar, ▶ siempre activo con «Buscando GPS…» | |
| Servicio en primer plano `location` + notificación fija | `CLLocationManager` (`kCLLocationAccuracyBest`, `activityType = .fitness`, `allowsBackgroundLocationUpdates`, `showsBackgroundLocationIndicator`, sin pausa automática) + modo de fondo `location` + `CLBackgroundActivitySession`; sin permiso «Siempre». La notificación fija no existe en iOS: la píldora azul la reemplaza (Live Activity después) | |
| Precisión aproximada | si la persona apagó «Ubicación exacta»: `requestTemporaryFullAccuracyAuthorization` | |
| Pantallita de batería (marcas Android) | no aplica; en su lugar aviso chico si está en «Modo de bajo consumo» | |
| Cálculo en vivo, km, ritmo (`SalidaEnVivo`, `RitmoYMonito`) | `LiveOuting`, `Splits`, `Gait`, `Pose` | sí |
| Archivo de la salida y recuperación (`CarpetaSalida`, `EstadoSalida`) | `OutingFolder` (`estado.json` + `puntos.csv` en Application Support, se recupera al reabrir) | sí |
| JSON de `POST /api/app/salida` (`ContratoSalida`) | `OutingPayload` | sí |
| Caminito en Canvas, ritmo por color, tramos sin señal punteados, semáforo, escala | SwiftUI `Canvas` con `Trail`, `OutingMapOverlays` | sí (`Caminito`, `MapaSalida`) |
| Pellizco, arrastre, «Centrar», doble toque, «Ver todo» | `MagnifyGesture` + `DragGesture` sobre `MapZoom`/`MapView` | sí (`ZoomMapa`) |
| Fondo Google Maps pasivo (`MapaFondo`, `MapCamera`) | `MKMapView` pasivo (gestos apagados, oscuro apagado, transparente hasta cargar), región desde nuestro encuadre | `MapCamera`: `latOf`, `lonOf`, `metersPerDp` iguales; `zoomFor` → `regionSpan` (MapKit pide metros, no nivel de zoom) |
| Franja «Salida en curso» sobre la web (`FranjaSalida`) y «← Ir a la app» | igual en SwiftUI; `AhiApp.salir()` con salida en curso la abre | sí |
| Monito sin red (`MonitoLocal`, `MonitoSuperpuesto`) | `MonitoStore` (carpeta temporal → reemplazo de un jalón, `.hash`), WKWebView chico **de marco fijo** y transparente que carga por `WKURLSchemeHandler` (`ahimonito://local/…`, mismo origen, sin red), `poner` solo al cambiar, lista de zonas (con 2 o más) | sí (`ReglasMonito`) |
| Cola de subida con reintentos (`SubidaSalida`, WorkManager) | `UploadQueue`: reintento con espera creciente al abrir la app, al volver a primer plano, con `NWPathMonitor` y `BGAppRefreshTask`; «por subir» | |
| Push FCM (`ServicioPush`, `RegistroPush`, `PermisoAvisos`) | Firebase Messaging + APNs; mismo registro/borrado en `/api/app/dispositivo` con `plataforma: "ios"`; tocar abre `url`; pantalla previa al permiso | sí (`Push.destino`, `textoDe`) |
| Ícono `--variant app` | `--variant ios`: un PNG 1024 opaco con la geometría del ícono de Play (iOS pone la máscara) + `Contents.json` | |

## 2. Servidor

- **`POST /api/app/apple`** `{id_token, code, nonce, nombre?}` en `web/app_nativa.py` (hoy solo existen `nonce`, `codigo`, `entrar`, `google`):
  verificar el JWT con las llaves de `https://appleid.apple.com/auth/keys` (`iss` = appleid.apple.com, `aud` = `com.ahilallevas.app`, vigencia,
  `nonce` = SHA-256 del nonce que dio `/api/app/nonce`, gastado una vez). Ligar como `google.usuario_de_google`: por `apple_sub`, si no por correo
  verificado (un correo `@privaterelay.appleid.com` crea cuenta nueva), si no registro abierto. `nombre` (Apple lo da solo la primera vez) prellena el onboarding.
  Canjear `code` en `https://appleid.apple.com/auth/token` (client secret = JWT ES256 firmado con la llave `.p8`) y guardar el `refresh_token` cifrado.
- **Revocar al borrar la cuenta** (regla 5.1.1(v)): `cuenta.borrar_cuenta` hoy no sabe nada de Apple. Agregar `POST https://appleid.apple.com/auth/revoke`
  con ese `refresh_token`, después de `db.commit()` (no frenar con la base abierta); si Apple falla se registra y el borrado sigue.
- Migración `00NN_apple` (siguiente número): `Usuario.apple_sub` (único, nullable) y `apple_refresh` (nullable, cifrado). No entra en la descarga de datos.
- Secretos en Secret Manager: `APPLE_TEAM_ID`, `APPLE_KEY_ID`, `APPLE_PRIVATE_KEY`. Pruebas con llaves y endpoints falsos (`tests/test_web_app_apple.py`).
- Push: nada nuevo; `push.py` ya manda `apns` con prioridad y `apns-collapse-id` = `tag`, y `PLATAFORMAS` ya acepta `"ios"`.
- `CONTRATO_APP.md`: anotar `POST apple`, `ahi_app=ios/<v>` y el puente vía `WKScriptMessageHandler` (ya previstos; confirmar al terminar).

## 3. Fases (un commit local por fase; Sonnet ejecuta, Opus revisa)

Gratis = simulador (no pide firma) y el iPhone de Pedro con Apple ID gratis (firma de 7 días; el modo de fondo `location` sí se permite
en equipo personal). De pago ($99) = Sign in with Apple, push (llave APNs), TestFlight y App Store.

| Fase | Qué | Revisión | Cuenta |
|---|---|---|---|
| I1 Proyecto | `project.yml`, `AhiCore` con `AppURLs`, `Startup`, `PushRules` y sus pruebas; `--variant ios` del ícono; pantalla de arranque; `simulador.sh` | `swift test`, `xcodebuild build`, `test_icono_ios.py` | gratis |
| I2 Contenedor | WKWebView en área segura, UA, cookie `ahi_app`, app-bound domains, puente (4 funciones), ligas, foto, descargas, compartir, deslizar atrás; entrar por correo dentro de la web (provisional) | XCUITest + autorrevisión (alto > 0, `puente: true`), `test_ios_webview.py` | gratis |
| I3 Login nativo | correo → código y Google; Keychain; cookie `sesion`; 401/`/entrar`/`sesionCerrada` → entrada | XCUITest con el código de `/tmp/ahi_web.log` | gratis |
| I4 Idioma y tema | `AhiApp.idioma`, `AppLanguage`, String Catalog es/en de lo nativo; `AhiApp.tema` (claro/oscuro: `overrideUserInterfaceStyle` y paleta única de `diseno/tokens.json` en AhiCore para login, salida y franja) | `swift test` (casos de `IdiomaAppTest`) + XCUITest lee textos | gratis |
| I5 Núcleo de la salida | `LiveOuting`, `OutingState`/`OutingFolder`, `OutingPayload`, `Splits`, `OutingStrip`, `AppAPI` | `swift test` con los casos de los `*Test.kt` | gratis |
| I6 Núcleo del mapa | `Trail`, `MapZoom`, `MapCamera`, `OutingMapOverlays`, `Pose`, `MonitoRules` | `swift test`, `test_ios_paridad.py` | gratis |
| I7 Pantalla de salida | Listo directo, permisos, GPS en fondo, Pausa/Seguir/Terminar, recuperación, resumen Guardar/Descartar/«cambiar», franja, «Ir a la app» | XCUITest + `simctl location` (km y tiempo crecen; pausa los congela) | gratis |
| I8 Caminito | Canvas, colores por ritmo, punteado, semáforo, escala, gestos, Centrar, Ver todo | XCUITest (pellizco/arrastre sintéticos; aparece `outing.center`) | gratis |
| I9 Fondo de mapa | `MKMapView` pasivo, oscuro apagado, región por cuadro | autorrevisión registra centro/span = los de `MapCamera` | gratis |
| I10 Monito sin red | bajar paquete por hash, reemplazo atómico, WKWebView de marco fijo, `poner`, zonas | autorrevisión (alto > 0, `AhiMonito` existe, sin peticiones de red) | gratis |
| I11 Cola de subida | reintentos, «por subir», borrar carpeta al subir | XCUITest sin red (`localhost` apagado) y luego con red | gratis |
| I12 Servidor Apple | sección 2 completa | `pytest` | gratis |
| I13 Apple en la app | botón «Continuar con Apple», capacidad, `/api/app/apple` | en el iPhone de Pedro (el simulador sirve con cuenta Apple iniciada) | **pago** |
| I14 Push | Firebase + APNs, permiso, registro/borrado, tocar abre `url` | `simctl push` (tocar, gratis); token real en iPhone | **pago** |
| I15 Tienda | firma de distribución, TestFlight, ficha, etiquetas de privacidad, cuenta de prueba | Pedro en TestFlight | **pago** |
| I17 Salud (HealthKit) | `HealthKitSource` (anclas, observador + entrega en segundo plano, `BGAppRefreshTask`, subida al abrir), lógica pura en `AhiCore/Sources` (espejo de `sources` de Android), `Sources.connect/disconnect/isConnected/status`, aviso local «Llegó tu corrida»; la pantalla de conexión viene después (F6b, igual que la de Android) | `swift test` (`SourcesTests`, `SubirActividadesTests`), `xcodebuild build`, `test_ios_paridad.py` | gratis (lectura real: **pago**, ver sección 6) |
| I16 (después) Live Activity | tiempo y km en la pantalla bloqueada y la Isla Dinámica | XCUITest + iPhone | gratis/pago |

## 4. Decisiones para Pedro (con recomendación)

1. **Mapa: MapKit** (recomendado). Gratis y sin llave (Google Maps SDK pide otra llave restringida por bundle y otra dependencia grande).
   `MKStandardMapConfiguration(emphasisStyle: .muted)` + modo oscuro da el «oscuro apagado». Las calles se verán un poco distintas que en Android,
   pero es solo un fondo pasivo: nuestro dibujo, colores y encuadre son los mismos.
2. **iOS mínimo: 17** (recomendado). Trae `CLBackgroundActivitySession`, `MagnifyGesture` y Observation; cubre casi todos los iPhone en uso (XS en adelante).
   En la Mac ya están los simuladores de iOS 17.0 y 18.1.
3. **SwiftUI** con envolturas UIKit chicas (`WKWebView`, `MKMapView`), igual que Compose + `AndroidView` en Android.
4. **XcodeGen** (recomendado): el proyecto es un `project.yml` de texto que un agente edita limpio; el `.xcodeproj` (XML enorme) no se versiona.
   Tuist hace lo mismo pero es más pesado. Requiere `brew install xcodegen` una vez.
5. **Live Activity: después** (I16), cuando ya esté en TestFlight; la píldora azul de ubicación basta para empezar.
6. **Pagar Apple: justo antes de I13**, cuando I1–I12 ya funcionen en el simulador y en tu iPhone con Apple ID gratis. Cuenta individual (como Play);
   la inscripción puede tardar un par de días, así que se paga unos días antes.

Pasos de consola de Pedro: cliente OAuth tipo iOS en Google Cloud (gratis, antes de I3); app iOS en Firebase y `GoogleService-Info.plist` fuera del repo
(I14); en Apple (de pago): App ID con Sign in with Apple, llave `.p8` de Sign in with Apple (a Secret Manager), llave APNs `.p8` (a Firebase), app en App Store Connect.

## 5. Requisitos de la App Store

- **4.2 (no es solo una web empaquetada)**: login nativo con Apple/Google/correo, pantalla de salida nativa con GPS en fondo, mapa y caminito propios,
  monito que funciona sin red, push nativo, hoja de compartir, sin barras de navegador. En las notas para revisión se explica la salida GPS.
- **4.8**: como se ofrece Google, va Sign in with Apple (I13). **5.1.1(v)**: borrar cuenta dentro de la app (ya está en Cuenta) + revocar el token de Apple (I12).
  Cuenta de prueba en «App Review Information». **2.5.4**: la ubicación en fondo solo mientras hay una salida que la persona empezó.
- **Etiquetas de privacidad** (espejo de `PLAY_FICHA.md` §2; todo «ligado a la persona», nada de rastreo): Ubicación precisa, Nombre, Correo,
  Fotos, Salud, Fitness, Otro contenido del usuario (chat), Interacción con el producto (analítica propia, `web/uso.py`), ID de dispositivo (token push).
  Sin datos de fallos. `PrivacyInfo.xcprivacy` con las razones de APIs usadas (`UserDefaults`, fechas de archivos).
- **Textos de permisos** (`InfoPlist.xcstrings`):
  - `NSLocationWhenInUseUsageDescription` es: «Ahí la Llevas usa tu ubicación solo mientras registras una salida, para medir distancia, tiempo y ritmo y dibujar tu ruta. La ruta solo la ves tú.»
    en: «Ahí la Llevas uses your location only while you record an outing, to measure distance, time and pace and draw your route. Only you see the route.»
  - `NSLocationTemporaryUsageDescriptionDictionary` (`outing`) es: «Para medir bien tu salida hace falta la ubicación exacta.» en: «Measuring your outing accurately needs your precise location.»
  - `NSCameraUsageDescription` es: «Para tomar una foto para tu perfil o para el chat de tu grupo.» en: «To take a photo for your profile or your group chat.»

## 6. Salud (HealthKit, `docs/PLAN_FUENTES.md` F6a)

Mismo contrato que Android (`POST /api/app/actividades`, `fuente: "apple"`; `docs/CONTRATO_APP.md` sección 3). Código: `apps/ios/AhiCore/Sources/AhiCore/Sources/`
(puro: `StandardConverter`, `ExerciseTypes`, `SourceSync`, `Diagnostics`; probado con `SourcesTests`/`SubirActividadesTests`, espejo de los `*Test.kt`)
y `apps/ios/AhiLaLlevas/Sources/` (`HealthKitSource`, `DefaultsSyncStore`, `ActivityNotifier`, `Sources`).

- **Solo desde que la persona conecta**: la primera corrida toma las anclas de `HKAnchoredObjectQuery` (tipos: entrenamientos, distancia caminar/correr, bici y nado,
  frecuencia cardiaca y en reposo) y manda un diagnóstico; después solo llegan altas y borrados. Las anclas avanzan solo tras un 2xx (el servidor es idempotente).
  Red de seguridad: se ignoran entrenamientos que terminaron más de 2 días antes de conectar.
- **Disparadores**: `HKObserverQuery` + `enableBackgroundDelivery` (entrenamientos inmediato, frecuencia en reposo cada hora), `BGAppRefreshTask`
  (`com.ahilallevas.app.sources.refresh`, cada ~15 min si el sistema quiere) y una corrida al abrir la app. Una sola corrida a la vez.
- **Diferencias con Android**: HealthKit nunca dice qué permisos de lectura se negaron (un tipo negado solo no trae datos; `no_permission` no existe en la práctica);
  no hay token que caduque (`expired` queda sin usar); no hay cinta como tipo propio (`running` cubre cinta); `crossTraining` también es `crossfit`;
  `sessionsModifiedSince` usa la fecha de fin porque HealthKit no guarda fecha de modificación; la distancia sale de las estadísticas del entrenamiento y, si faltan,
  de las muestras de la misma fuente; el diagnóstico trae `ios` en vez de `android`.
- **Aviso local** «Llegó tu corrida: 5.2 km» / «Llegó tu caminata»: se pide el permiso de avisos al conectar; textos en `Localizable.xcstrings` (`sources.arrived_*`).
- **Construcción sin firma**: `project.yml` declara `NSHealthShareUsageDescription` (es/en en `InfoPlist.strings`), `BGTaskSchedulerPermittedIdentifiers`, `UIBackgroundModes: fetch`
  y las capacidades HealthKit + entrega en segundo plano (el `.entitlements` se genera y no se versiona); compila y arranca en el simulador sin firmar.
- **Falta la cuenta de Apple de pago** para: instalar en el iPhone de Pedro con HealthKit y entrega en segundo plano (la entrega en segundo plano de HealthKit exige
  un App ID con esa capacidad, que puede requerir equipo de pago), comprobar que un entrenamiento real del Apple Watch llega solo (entrega en segundo plano, ancla
  después de reiniciar el teléfono, `BGAppRefreshTask`), la hoja real de permisos de Salud (el simulador solo tiene datos falsos) y la etiqueta de privacidad «Salud/Fitness» en App Store Connect.
  El simulador sí sirve para la lógica (`swift test`) y para comprobar que la app arranca; la pantalla de conexión (F6b) y el botón de Ajustes llegan después de la de Android.
