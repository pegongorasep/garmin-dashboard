# PLAN CARGA 2: archivos con versión, datos antes y menos consultas

Medido el 2026-11-29 (registros): un refresh tarda ~2.3 s: `/` 0.4 s (7 consultas), 19 archivos que se vuelven a bajar 0.5 s, `data.json`
1.0–1.5 s (26 consultas con caché, 36 sin ella, ~30 ms cada viaje a la base) y feed y grupos 2–3 s.
Decidido con Pedro: W1 a W4. Luego (no ahora): cambiar la región. Todavía no: opción B (pintar lo último visto).

## Reglas de caché (para que nunca salga algo viejo)
1. El HTML, `data.json`, `/api/*` y `sw.js` siguen sin guardarse (`no-store`).
2. La versión de un archivo es el hash de SU contenido (no la del deploy): `/app.js?v=<10 hex>`. La calcula el servidor al pintar el HTML; con
   memoria por (ruta, mtime_ns, tamaño), así en local un archivo editado cambia de versión sin reiniciar.
3. Solo si `v` es igual al hash actual, se responde `public, max-age=31536000, immutable`. Sin `v` o con otro `v` (deploy a medias,
   página vieja), `no-store`: nunca se guarda contenido con un nombre que no es el suyo.
4. Un solo caché por archivo: el service worker NO intercepta nada con `?v=`; lo guarda el navegador. Su lista `ESTATICOS` queda solo con lo
   que no lleva versión (textos i18n, fuente, íconos, dibujo). Así no baja dos veces el código.
5. Los que no llevan versión: `sw.js` (debe tener URL fija), manifest, íconos, textos i18n. `data.json` nunca.
6. Revalidar (Safari al refrescar) responde 304 con `ETag` en los archivos con versión.

## W1. Archivos con versión
- `web/version.py`: `version_de(ruta) -> str | None` (`/x.js` de `site/`, `/estaticos/x` de `web/estaticos/`; solo .js y .css y solo lo que ya se
  sirve) y `con_version(ruta) -> str`. Sin `..` ni rutas fuera de la lista.
- Un solo punto que reescribe el HTML de `site/index.html` (`/`, `/a/<id>/`, con rutas absolutas en ambos) y un filtro/función Jinja
  `est("/base.js")` para TODAS las plantillas (también las que arman la lista en un `for`) y `pie_sitio`. `catalogo.html` igual.
- Servir: `/{archivo}` y `/estaticos/*` aplican las reglas 3 y 6 (304 también conserva cabeceras). `es_estatico` y `es_comprimible` usan la ruta, sin cambio.
- `site/sw.js`: reglas 4 y 5; VERSION v105 y sus pruebas. `AGENTS.md` (recetas «Archivo nuevo de site/» y mapa).
- Prueba: toda página y plantilla usa versión en cada .js/.css (recorrer las plantillas y el HTML servido); `v` buena, mala y sin `v`;
  el hash cambia al cambiar el archivo; 304; gzip se conserva; `sw.js` sin versión y `no-store`.

## W2. `data.json` desde el inicio, una sola vez
- `site/pronto.js` (primer `<script>` de `index.html`, solo ahí): `window.PEDIDO_DATOS = fetch("data.json", {cache: "no-cache"})` con `.catch` vacío.
- `iniciar()` toma ese pedido una sola vez (lo pone en null) o, si no existe, hace el suyo. `franja:lista` sigue haciendo su propio pedido.
- Ninguna otra página lo carga. Prueba: exactamente un pedido de `data.json` por carga; ninguna plantilla carga `pronto.js`.

## W3. Menos consultas en toda petición y en `data.json`
- Idioma: memoria en `app.state` (hash del token -> usuario e idioma, 5 min, máximo 500), solo para el idioma y nunca para autorizar. `POST /idioma` la
  olvida para esa persona; salir y borrar la cuenta también. Un token sin sesión no se guarda.
- `usuario_de_sesion`: una sola consulta (sesión + usuario).
- `huella`: una sola consulta con lo mismo que hoy (sin traer el JSON del plan ni de ajustes); el valor puede cambiar de forma una vez (recalcula), nunca dejar
  de reaccionar a lo mismo.
- `calcular`: `config_de` se arma una vez y se pasa; `primer_inicio`, `logros` y `contar_grupos` juntan sus consultas.
- Meta: `data.json` con caché ≤ 11 consultas, `/` ≤ 4, `/api/sync` ≤ 4. Con prueba que ponga el tope.
- `data.json` idéntico al de antes (comparar contra cce25eb..19dd83e con reloj fijo: con plan, sin plan, sin nada, coach, en es y en).

## W4. Grupos y feed
- Fotos en una sola consulta (`perfil.con_foto(db, ids) -> set`); tarjetas y feed usan el cálculo con caché sin los extras de la propia persona si no los leen.
- Meta: las consultas no crecen con el número de publicaciones; por miembro, máximo 4. Respuestas idénticas. Mismos permisos y privacidad.

## W5. Publicar y medir
Opus revisa, prueba en Chrome (primera visita, refresh, deploy simulado, coach), publica y repite la medición.

Hecho (2026-11-29, v105, 33b5c30). `stable` no se movió.
| | Antes | Después |
|---|---|---|
| Peticiones en un refresh | 25 | 6 (ningún .js/.css; solo `sw.js`) |
| Consultas: `/` | 7 | 4 |
| `data.json` con caché / al recalcular | 26 / 36 | 11 / 21 |
| `/api/juntos/feed` (1 persona / grupo de 10) | 48 / 323 | 8 / 37 |
| `/api/grupos/<id>` (grupo de 10) | 198 | 32 |

Probado en Chrome: de v104 a v105, refresh, un archivo que cambia y regresa, otras páginas y sin sesión (sin pedir `data.json`). Respuestas
idénticas a las de antes en 432 casos. En producción: `v` buena `immutable` y 304; mala o sin `v`, `no-store`.

Medido en producción con tráfico real (mediana, en segundos; antes = 3 días previos; después = pocas muestras, 4 a 7 por ruta, sin errores 5xx):
`/` 0.35 → 0.19; `data.json` 1.42 → 0.59; `/api/sync` 0.46 → 0.17; `/api/juntos/feed` 3.10 → 0.78; `/api/grupos/<id>` 2.26 → 0.67;
`/api/juntos/nuevo` 0.77 → 0.28.
