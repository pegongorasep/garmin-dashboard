# Carga más rápida y una sola pantalla de carga (2026-11-29)

**Problema (medido en producción).** El middleware de idioma (`web/app.py`) es `async` y consulta la base de forma síncrona en cada
petición con cookie de sesión, también en los estáticos: bloquea el servidor y los ~19 archivos de un refresh se atienden en fila
(0.36 s sin cookie contra 2.6–2.9 s con cookie). Además nada va comprimido (~400 KB de código y ~170 KB de `data.json`) y al
refrescar se ven varias pantallas de carga seguidas.

Decidido con Pedro: V1, V2 y la opción A. No se toca el arranque en frío. Pintar lo último visto al abrir (opción B) se decide después.

## V1. Servidor
1. Idioma: los estáticos (`ESTATICOS_SITE`, `/estaticos/`, `/fuentes/`, `/i18n/`, `/a/<id>/i18n/`, `/salud`) nunca tocan la base: solo
   cookie `idioma` > Accept-Language > es. En las demás, la consulta corre en un hilo (`run_in_threadpool`); la prioridad no cambia.
2. Gzip solo en los estáticos de texto, `/i18n/*.json` y `data.json` (propio y `/a/<id>/data.json`). Nunca en páginas HTML (llevan el token CSRF: BREACH),
   `/mcp`, `/oauth`, `/api`, fuentes ni PNG. Con `Vary: Accept-Encoding`.
3. Pruebas: con cookie de sesión un estático no abre sesión de base; una página sí respeta el idioma de la cuenta; gzip donde va y donde no.

## V2. Una sola pantalla de carga (opción A)
1. El logo viene escrito en `site/index.html` dentro de `#carga` (mismas clases que `DS.cargando(..., {pagina: true})`), así sale en el
   primer pintado; el JS no lo vuelve a crear (no reinicia la animación): solo escribe la frase en su ranura.
2. Hasta que la app esté pintada (o salga el error) solo se ve `#carga`: encabezado, pestañas, pie y barras, invisibles. Los `<dialog>` no se esconden.
3. El logo aparece con 0.3 s de retraso (CSS): en una carga rápida no se ve.
4. `data.json` se pide al mismo tiempo que los textos (hoy espera a que lleguen).
5. Todo camino de error (sin textos, sin data.json, 401, excepción al pintar) quita el estado de carga.

## V3. Publicar y medir
Opus revisa, publica, repite la medición con cookie falsa y revisa los registros. `stable` no se mueve (no cambian sus archivos).

Publicado el 2026-11-29 (v104). 19 archivos con cookie: de 2.6–2.9 s a 0.31–0.40 s; de 400 KB a 126 KB. Pendiente: probar en el teléfono y decidir la opción B.
