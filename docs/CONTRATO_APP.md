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
| `AhiApp.salir()` | abre la pantalla nativa de salida (GPS) |
| `AhiApp.sesionCerrada()` | la web cerró sesión: la app vuelve a su pantalla de entrada |
| `AhiApp.compartir(texto, url)` | hoja de compartir del sistema (hoy la web no la usa) |

Android: `PuenteJs.kt`. iOS: mismo nombre y mismas funciones (`WKScriptMessageHandler`).

## 3. App → servidor (API JSON en `/api/app/`, `web/app_nativa.py`)

- Entrada: `GET nonce`, `POST codigo`, `POST entrar`, `POST google` (`POST apple` en iOS) → `{sesion, nuevo}`.
- Push: `POST/DELETE dispositivo` (token FCM).
- Salidas: `POST salida` (puntos; el servidor calcula los números), `PATCH salida/{id}` (tipo), `DELETE salida/{id}`.

## 4. Servidor → app

- Push FCM: `notification {title, body}` + `data {url, tipo, tag}`; al tocarlo la app abre `url` en el WebView.

## 5. No es contrato, pero la app debe cumplirlo (si no, la web se ve mal)

Son reglas del contenedor nativo, no funciones. iOS debe hacer lo mismo:
- El WebView ocupa todo el espacio disponible con tamaño fijo (Android: `MATCH_PARENT`). Con `WRAP_CONTENT` el CSS `vh` vale 0 y el chat se encoge.
- El WebView va debajo de la barra de estado y arriba de la barra de gestos y del teclado (Android: `systemBarsPadding` + `imePadding`; iOS: safe area). La web no lee ni recibe el alto de la pantalla: lo da el propio navegador.
- Atrás de Android = atrás de la web; ligas fuera de ahilallevas.com en el navegador; elegir foto, descargar.
- Icon: generated from the same source as the PWA (`scripts/iconos_pwa.py`, `--variant app`); the app variant adds a gold ring; never hand-drawn.
