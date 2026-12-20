# Publicar las apps desde la terminal

Una orden por app (fastlane; versión fija en `apps/Gemfile`; `bundle exec` ya va dentro de los scripts).

## Dónde están las llaves
Todo en `secretos/` (raíz del repo): **ignorado por git y Docker**, nunca se sube. Como no está en GitHub,
**haz una copia de respaldo** (1Password, iCloud...): si se pierde la Mac, se pierden la llave de subida de Android y la de App Store Connect.
- `asc_api_key.json` + `AuthKey_H23L2647Y9.p8`: App Store Connect (iOS). La otra llave `.p8` no tiene acceso.
- `upload.jks` + `upload.properties`: llave de subida de Android (en `apps/android/local.properties`: `RELEASE_SIGNING=<repo>/secretos/upload.properties`).
- `play-service-account.json`: cuenta de servicio de Play (paso de abajo).

## iOS (TestFlight) — ya funciona
Una sola vez, en developer.apple.com › Identifiers › `com.ahilallevas.app`: activa la capacidad **Associated Domains** si la app ya trae `applinks`
(con firma automática y la llave API se actualiza el perfil solo; si el export se queja de eso, es este paso).

Cada vez:
```sh
scripts/subir_ios.sh "qué cambió"          # número de build = el último de TestFlight + 1; compila y sube
scripts/subir_ios.sh --lane check          # solo lee el último build (prueba la llave)
scripts/subir_ios.sh --lane build          # compila el .ipa sin subir (apps/ios/build/)
```
El script cambia `CURRENT_PROJECT_VERSION` en `apps/ios/project.yml`: haz commit de ese cambio. Apple procesa el build unos minutos; luego sale en TestFlight (tester interno / Friends and Family).

## Android (Play, prueba interna = Friends and Family)
Una sola vez, cuando Play apruebe la cuenta:
1. Play Console: crear la app `com.ahilallevas.app` y subir **a mano el primer `.aab`** (`scripts/subir_android.sh --lane aab`; la API no puede crear la app). Prueba interna › crea la lista de testers (correos).
2. Google Cloud: crear una cuenta de servicio y una llave JSON; en Play Console › Usuarios y permisos, invita ese correo con permiso para publicar en pruebas.
3. Guarda el JSON como `secretos/play-service-account.json`.

Cada vez:
```sh
scripts/subir_android.sh "qué cambió"      # versionCode = max(Play interna, último local) + 1; compila y sube
scripts/subir_android.sh --lane interna draft:true    # si la app nunca ha tenido una versión publicada (Play exige borrador)
scripts/subir_android.sh --lane aab        # solo el .aab
scripts/subir_android.sh --lane apk        # APK firmado para el Pixel: adb install -r <ruta que imprime>
```
Si la API de Play aún no responde: `version_code:N` a mano.
