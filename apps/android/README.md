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
