# Capturas para las tiendas

Desde la raíz del repo, con `.venv`, Bundler y XcodeGen instalados y un simulador iPhone 17 Pro Max disponible:

```sh
cd apps/ios
BUNDLE_GEMFILE=../Gemfile bundle exec fastlane capturas
```

Fastlane levanta el servidor en `127.0.0.1:8001` con un SQLite nuevo y fotos temporales. La app Debug entra como `alex@example.invalid` mediante un código que el servidor imprime en un registro temporal. Al salir, Fastlane detiene su servidor y se descartan la base, las fotos y el registro.

El comando genera las series es-MX y en-US. Abre `apps/ios/screenshots/screenshots.html` para revisar el encuadre y el contenido. Las capturas anteriores se reemplazan cuando la prueba termina bien y están todos los PNG. La subida a App Store Connect usa el carril aparte `subir_capturas`.

## Si cambia la app

- Edita [screens.json](ios/screens.json) para añadir, quitar o cambiar una pantalla. Cada entrada contiene el nombre del PNG, la ruta de la vista y un texto accesible que solo aparezca en esa vista una vez cargada, con su versión en cada idioma. El error de XCTest indica qué texto y ruta fallaron.
- Si cambia el tamaño de pantalla o los idiomas, edita [Snapfile](../ios/fastlane/Snapfile). Agrega al JSON el texto de comprobación de cualquier idioma nuevo.
- Si cambia el inicio de sesión nativo, actualiza el paso de entrada en [ScreenshotTests.swift](ios/ScreenshotTests.swift). Para cambiar los datos del perfil, edita [server.py](server.py), que reutiliza el generador de datos de demostración.

El emulador Android puede reutilizar los datos con `.venv/bin/python -m apps.screenshots.server` desde la raíz y un build Debug con `assembleDebug -PbaseUrl=http://10.0.2.2:8001`. El servidor muestra el código de entrada en la consola y se detiene con Ctrl-C. La captura automática está configurada para iOS.

## Tema y orden

Las capturas salen en el tema claro «Arena»: los carriles fuerzan el modo claro del simulador / emulador y lo restauran al terminar (`AHI_APPEARANCE=dark` en el carril de iOS saca la serie oscura). El orden va de viajes a entreno: Tu viaje (mapa), Viajes (`#viaje/tu`), grupo, Hoy y Plan. En el primer inicio de sesión las pruebas contestan «No tengo» a «¿Tienes un reloj inteligente?».

## Revisiones de pulido (iOS)

`ios/PolishChecks.swift` no es parte de las capturas: comprueba en el simulador lo que solo se ve en la app real (arranque sin destello,
jalar para actualizar sin recargar, desplegables, tema elegido a mano tras relanzar, puente háptico). Se corre con el servidor
desechable en el puerto 8001 y su registro en `AHI_LOG`:

```sh
cd apps/ios && xcodegen generate
TEST_RUNNER_AHI_LOG=/ruta/server.log xcodebuild test -project AhiLaLlevas.xcodeproj -scheme AhiLaLlevas \
  -destination 'id=<UDID del iPhone 17 Pro Max>' -parallel-testing-enabled NO -test-timeouts-enabled YES \
  -default-test-execution-time-allowance 150 -maximum-test-execution-time-allowance 200 \
  -only-testing:AhiLaLlevasUITests/PolishChecks
```

La página se lee con la sonda de Debug `-AHI_PROBE_JS` (`AppConfig.probeScript`): un elemento accesible `probe:<resultado>` dentro de la
página; una recarga lo borra y un refresco en sitio lo conserva. Con `TEST_RUNNER_AHI_SHOTS=<carpeta>` guarda cada captura.

## Simulador de iOS y emojis

El simulador de iOS 26.3 no trae la fuente de emojis: reacciones del chat, «⋯» y demás salen como cuadros `[?]` hasta en Safari
(es del simulador, no del sitio; en un teléfono real y en el simulador de iOS 18.1 se ven bien). Para capturas con emojis, usa
`ios/capture_simctl.sh` con un iPhone 16 Pro Max (iOS 18.1, misma pantalla de 1320x2868): ahí el árbol de accesibilidad de la web no
sale, así que las anclas de `fastlane capturas` no se pueden comprobar y el script toma las capturas con `simctl` tras una espera fija.
En iOS 26.3 el `--time` de `simctl status_bar` solo acepta `9:41` (no una fecha ISO con zona).
