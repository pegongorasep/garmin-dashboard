# Publicar en Google Play: el día que aprueben la cuenta

Paquete: `com.ahilallevas.app`. Proyecto de Google Cloud / Firebase: `ahilallevas`. Textos de la ficha, Data safety completo, clasificación y declaraciones: `docs/PLAY_FICHA.md` (esta guía solo los resume y dice el orden).

## 0. Antes de empezar (ya listo)

- Llave de subida fuera del repo (`~/.ahilallevas-keys`, referida por `RELEASE_SIGNING` en `apps/android/local.properties`). Nunca la copies ni la imprimas.
- `.aab` de prueba: `cd apps/android && ./gradlew bundleRelease -PversionCode=N -PversionName=X.Y.Z` -> `app/build/outputs/bundle/release/app-release.aab`. Cada subida necesita un `versionCode` mayor al anterior (el último generado: 3, versión 0.3.0, con R8; sube con él `app/build/outputs/mapping/release/mapping.txt` como archivo de desofuscación).
- Pendientes de `PLAY_FICHA.md` sección 5: cuenta de prueba (registro abierto, basta un correo nuevo), video del servicio en primer plano, mínimo 2 capturas de teléfono, y que `https://ahilallevas.com/privacidad` y `/borrar-cuenta` carguen.

## 1. Crear la app

Play Console -> Crear app: nombre «Ahí la Llevas», idioma es-419, App (no juego), Gratis, aceptar declaraciones. Después, en «Configuración de la app»: acceso restringido (instrucciones + cuenta de prueba), anuncios: No, clasificación de contenido, público objetivo 18+, categoría Salud y bienestar, política de privacidad `https://ahilallevas.com/privacidad`, Data safety y servicios en primer plano (ver abajo).

## 2. Prueba interna

Pruebas -> Prueba interna -> Crear versión. Deja que Play administre la firma (Play App Signing; sube con la llave de subida). Sube el `.aab`, notas de la versión (`PLAY_FICHA.md` sección 1), crea la lista de testers (correos) y copia la liga de instalación. Primera subida: Play tarda en procesar; la prueba interna no pasa revisión larga.

## 3. SHA-1 de Play App Signing (importante, o Google y los mapas fallan)

Play Console -> Integridad de la app -> Firma de apps: copia el **SHA-1 del certificado de firma de la app** (distinto al de la llave de subida). Agrégalo en Google Cloud Console, proyecto `ahilallevas`:

1. APIs y servicios -> Credenciales -> el cliente OAuth tipo **Android** de `com.ahilallevas.app`: agrega una huella (o crea otro cliente Android con ese SHA-1). El cliente **Web** (`GOOGLE_CLIENT_ID` de la web, que la app recibe como `-PgoogleWebClientId`) no cambia.
2. Credenciales -> la API key de Maps SDK for Android (la de `MAPS_API_KEY` en `local.properties`): Restricciones de aplicación = Apps de Android; agrega `com.ahilallevas.app` + el SHA-1 de Play (conserva el de la llave de subida y el de debug si los usas).
3. Firebase (proyecto `ahilallevas`) -> Configuración -> la app Android: agrega el mismo SHA-1. Si cambia `google-services.json`, bájalo de nuevo a `apps/android/app/` y compila otra versión.

## 4. Cuenta de servicio para publicar desde la terminal

**Hecho (2026-12-21):** cuenta `play-publisher@ahilallevas.iam.gserviceaccount.com` (API de Google Play activa en `ahilallevas`; en Play Console solo para «Ahí la Llevas»: ver info, publicar y administrar pistas de prueba). Llave en `secretos/play-service-account.json` (la crea Pedro con gcloud; nunca se lee). Subir: `cd apps/android && fastlane cerrada version_code:N version_name:X.Y.Z notas:"..."` (Alpha, pasa por revisión) o `fastlane interna ...`; sube también el `mapping.txt`.

(Notas originales:) (recomendado: `gradle-play-publisher`)

Recomiendo el plugin Gradle Play Publisher (`com.github.triplet.play`): vive en el mismo Gradle que ya compila el bundle (`./gradlew publishReleaseBundle --track internal`) y no necesita Ruby; Fastlane (`supply`) agrega Ruby y Bundler sin ganar nada aquí. No se instala todavía.

Pasos: Play Console -> Usuarios y permisos / Acceso a la API -> vincular al proyecto `ahilallevas`; Google Cloud -> IAM -> Cuentas de servicio -> crear `play-publisher`, llave JSON (queda **fuera del repo**, por ejemplo `~/.ahilallevas-keys/play-publisher.json`, `chmod 600`); en Play Console invita ese correo de servicio con permiso «Publicar versiones de prueba / producción» solo para esta app. La primera subida hay que hacerla a mano en la consola; las demás pueden ser por plugin.

## 5. Data safety (resumen; tabla con evidencias en `PLAY_FICHA.md` sección 2)

- ¿Recopila datos? Sí. ¿Cifrados en tránsito? Sí (HTTPS, sin tráfico en claro). ¿Pueden pedir que se borren? Sí: `https://ahilallevas.com/borrar-cuenta` y dentro de la app (cuenta -> borrar). No hay anuncios; no se venden datos; no se comparten con terceros (Google Cloud, Neon, Resend y Firebase procesan por nosotros).
- Recopilados: ubicación precisa (opcional, solo al usar «Salir», funcionalidad); nombre y correo (cuenta); foto (opcional: perfil y chat); salud (frecuencia cardiaca y reposo) y condición física (actividades, InBody), opcionales, de Health Connect o Garmin, para funcionalidad; mensajes del chat (opcional); interacciones con la app (solo conteos diarios propios, analítica); ID de dispositivo (token de avisos push).
- No recopilados: ubicación aproximada, contactos, finanzas, calendario, historial web, audio, archivos, fallos (sin Crashlytics).
- Health Connect: la declaración de permisos de salud (READ_EXERCISE, READ_DISTANCE, READ_HEART_RATE, READ_RESTING_HEART_RATE, READ_HEALTH_DATA_IN_BACKGROUND) pide el uso y la política de privacidad; el manifiesto ya tiene la pantalla de uso. Texto de justificación: leer entrenos y FC solo después de que la persona toca «Conectar», solo para mostrarlos en su progreso y plan; nada se vende ni se usa para anuncios.

## 6. Clasificación, público y declaraciones

- Clasificación IARC: violencia, sexo, lenguaje, drogas, apuestas = No; comunicación entre usuarios = Sí (chat de grupos privados); compartir ubicación = No; compras digitales = No.
- Público objetivo: 18 años o más; app de fitness, no médica.
- Servicios en primer plano (`ServicioSalida`, tipo ubicación): texto y video en `PLAY_FICHA.md` sección 4. No declares ubicación en segundo plano (no se usa).
- Política de privacidad: `https://ahilallevas.com/privacidad` (debe mencionar ubicación, fotos, salud, mensajes y token de avisos).

## 7. Después de subir

Instala desde la liga de prueba interna en un teléfono distinto al de desarrollo y revisa: entrar con correo y con Google, Salir con mapa, Health Connect, avisos. Para el siguiente `.aab`, sube `versionCode`.
