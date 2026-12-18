# Ahí la Llevas: app de Android

Envoltura nativa (Kotlin + Compose) de https://ahilallevas.com. Plan: `docs/PLAN_NATIVA.md`.

## Abrir
Android Studio: File > Open > carpeta `apps/android`. Usa el JDK incluido.

## Compilar y probar
```sh
cd apps/android
export JAVA_HOME="/Applications/Android Studio.app/Contents/jbr/Contents/Home"
./gradlew assembleDebug testDebugUnitTest lint
```
Necesita `local.properties` con `sdk.dir=...` (Android Studio lo crea) y la plataforma `android-36`.

## Instalar en un celular
Con depuración USB activa:
```sh
adb install -r app/build/outputs/apk/debug/app-debug.apk
```

## Web local
`./gradlew assembleDebug -PbaseUrl=http://10.0.2.2:8000` (el emulador ve la compu como 10.0.2.2; debug permite http).

## Login (A2)
Entrada nativa: Google (Credential Manager) y correo con código; la sesión se guarda cifrada (Keystore + AES/GCM) y se pone como cookie `sesion` del WebView.
Para que salga el botón de Google hace falta el id del cliente OAuth **Web** (el mismo `GOOGLE_CLIENT_ID` de la web):
```sh
./gradlew assembleDebug -PgoogleWebClientId=XXXX.apps.googleusercontent.com
```
(o ponlo en `~/.gradle/gradle.properties` como `googleWebClientId=...`). Vacío = sin botón de Google, solo correo.
Además, en Google Cloud Console hay que crear un cliente OAuth de tipo **Android** con el paquete `com.ahilallevas.app` y el SHA-1 de la llave
de firma (debug: `./gradlew signingReport`; release: el de la llave de Play). Sin él, Google rechaza el inicio de sesión.
