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

## Capturas del App Store (iOS)
Desde la raíz del repo:

```sh
cd apps/ios
BUNDLE_GEMFILE=../Gemfile bundle exec fastlane capturas
```

El carril prepara y limpia su propia base local con datos ficticios. Revisa los PNG en `apps/ios/screenshots/` antes de usar el carril aparte `subir_capturas`. Si App Store Connect no tiene la localización es-MX, sube solo los idiomas que existan. [Cómo cambiar las pantallas y los idiomas](../apps/screenshots/README.md).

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

## Aviso de actualización (opcional / obligatoria)
Las apps preguntan al servidor (`GET /api/app/version`) si hay un build más nuevo. Lo que responde sale de `web/versiones_app.json`
(`{"ios": {"build": N, "modo": ...}, "android": {...}}`; `modo` = `nada` | `opcional` | `obligatorio`). No hay pantalla de admin: se decide **al publicar**.
- Pídele a Claude «sube iOS, obligatoria» (o `opcional`). Por debajo: `scripts/subir_ios.sh --actualizacion obligatoria "notas"` / `scripts/subir_android.sh --actualizacion opcional "notas"`
  (o `actualizacion:obligatoria` en la lane `beta` / `interna`). Sin `--actualizacion` el archivo no se toca (no avisa a nadie).
- iOS espera a que Apple termine de procesar el build antes de tocar el archivo; Android lo toca al subir. Luego la lane imprime «Falta: commit + push + gh workflow run web.yml»:
  el archivo viaja con el deploy de la web (Claude lo hace). Mientras no se despliegue, nadie ve el aviso.
- A mano: `scripts/version_app.py <ios|android> <build> <nada|opcional|obligatorio>` (nunca baja el build). `nada` apaga el aviso.
- ⚠️ Tienda pública (App Store / producción de Play): `obligatoria` solo cuando la tienda **ya aprobó y publicó** ese build; corre `scripts/version_app.py` entonces, no al subir. Si no, la gente queda bloqueada sin nada que instalar.
  En TestFlight / prueba interna sí es seguro al subir (el build ya está disponible para testers; quien no es tester de ese build no podrá actualizar: úsalo solo si todos lo son).
- Ya con la app en App Store: pon `IOS_APP_STORE_ID` (el número de la URL de la tienda) en las variables de Cloud Run; sin él, iOS manda a TestFlight.

## Capturas de Play (Android)

- `cd apps/android && BUNDLE_GEMFILE=../Gemfile bundle exec fastlane android capturas`: levanta el emulador `Pixel_9_API_35` (solo `emulator-5554`; lo apaga si lo prendió), compila el debug apuntando a `10.0.2.2:8001`, arranca el servidor desechable de `apps/screenshots/server.py` (el mismo de iOS) y corre `apps/screenshots/android/capture.py`.
- Entra como `alex@example.invalid` con el código del registro del servidor, navega con CDP (`#hoy`, `#viaje/mio`…, las rutas de `apps/screenshots/ios/screens.json`), usa el modo demo de SystemUI (9:41) y `wm size 1080x2160` (Play pide ≤ 2:1; se restaura al final). Salen `apps/android/screenshots/{es-419,en-US}/NN_nombre.png` (ignorado por git).
- Solo se sube con `fastlane android subir_capturas` (supply, solo capturas, pista interna); necesita que la app ya exista en Play Console. Nunca se corrió.
- Gradle 8.13 no corre con el JBR 25 de Android Studio: el Fastfile prefiere `~/Library/Java/JavaVirtualMachines/jbr-21*`.
