# Plan: menú ☰ y barra de Ajustes más claros

Fecha: 2026-11-28. Aprobado por Pedro. **Se ejecuta cuando termine `PLAN_NOTIFICACIONES.md`** (toca los mismos archivos).
Un commit local por fase; Opus revisa, hace push y despliega.
Reglas: AGENTS.md (Python decide, i18n es/en, altura fija, solo variables de `tokens.css`, VERSION del SW). No se toca nada de `stable`.
Marcas: **[P]** decidido por Pedro, **[S]** detalle que fijó Claude.

## M1. Menú ☰

- [P] Para todos, solo: Ajustes, Aprende, Salir. Salen Historial, InBody, Coach y Privacidad (esta sigue en el pie).
- [P] Solo admin, aparte al final: línea separadora, letrero «Solo admin», Admin y Sistema de diseño.
- [S] `web/calculo.py` › `menu_de` devuelve las tres ligas. El bloque de admin es `ui.menu_admin = {titulo, items:[{texto, url}]}`, lo agrega
  `web/sitio.py` › `data_de` según **quien mira** (no el atleta), después de `calcular` (no entra a la caché). Ausente = no se pinta.
- [S] Coach viendo a su atleta: Ajustes lleva `/a/<id>`, Aprende y Salir igual; el bloque de admin sale si el coach es admin.
- `DS.menu` acepta un letrero de grupo; estilo en `componentes.css`; ejemplo en el catálogo. Íconos para `/aprende` y `/admin` en `ICONO_MENU`.
- Corregir: `/diseno` usa `admin.es_admin(usuario, settings)`, la misma regla que `/admin`.
- Claves nuevas es/en: `web.menu.solo_admin`, `web.menu.admin`, `web.menu.diseno`; se borran las `web.menu.*` que queden sin uso.

## M2. Barra de arriba

- [P] Se queda, más clara. «← Inicio» (antes «← Dashboard») en su propio renglón; debajo, las secciones:
  General, Plan, InBody, Historial, Coach, Conectar IA, Notificaciones, Mis datos.
  [S] Notificaciones entra porque `PLAN_NOTIFICACIONES` le pone liga en Ajustes; al estar en la barra, esa liga suelta se quita.
- La sección actual va resaltada (fondo y color, `aria-current="page"`, sin cambiar el grosor de letra). Caben en varios renglones; sin scroll lateral.
- [S] Cada plantilla dice su sección (`{% set seccion = "..." %}` antes del include): `ajustes`, `ajustes_sin_plan`, `perfil` → General;
  `plan`, `plan_nuevo`, `sesion` → Plan; `cuerpo`, `cuerpo_form` → InBody; `historial`; `coach`; `conexiones`, `conector` → Conectar IA;
  `notificaciones`; `mis_datos`.
- [P] Salen de la barra Aprende, Admin y Sistema de diseño (están en el ☰) y Grupos (es pestaña del inicio). Sin `seccion`, solo «← Inicio»
  (`aprende`, `aprende_articulo`, `grupos`, `grupo`, `grupo_nuevo`, `actividad_form`, `admin`, `simulador`).
- [S] Modo coach: solo General, Plan, InBody e Historial, con `/a/<id>`.
- [S] «Plan» lleva a `/plan/acciones` (`/plan` redirige a la pestaña Plan del inicio).
- Nombres: `nav.ajustes` → «General» solo en la barra (clave nueva; `nav.ajustes` la usa también `coach.html` y ahí sigue «Ajustes»),
  `nav.cuerpo` → «InBody», `nav.conexiones` → «Conectar IA», `nav.dashboard` → «← Inicio». El título de `/cuerpo` también dice «InBody»
  (la pestaña Progreso › Cuerpo no cambia). Revisar textos que digan «Cuerpo» o «Conexiones» refiriéndose a esas páginas.

## M3. Página General

- [P] «Perfil» y «Cuerpo» se juntan en **«Preferencias»** (título de la página, zona horaria, InBody). Ajustar el texto `aj.rehace`.
- [P] Se quita el selector de idioma de Ajustes: queda el del pie (se manda solo con `actualizar.js`; sin JS, su botón).

## Pruebas

Menú de tres ligas; bloque de admin solo para admin (por marca y por `ADMIN_CORREO`) y 404 de `/diseno` a los demás; barra con la sección
actual en cada página; modo coach; Ajustes sin selector de idioma. Actualizar las que asumen el menú viejo (`test_web_ajustes`,
`test_web_dashboard`, `test_web_coach`, `test_plan_vivo`). `pytest -q -n auto` y `ruff check .`.

## Cierre

`VERSION` de `site/sw.js` y su aserción, `site/i18n/*.json` generados, `docs/README.md`, AGENTS.md si cambia el mapa.

## B1. «Ajustar mi plan»

- [P] El botón de la pestaña Plan abre `/plan/acciones` (antes `/plan`, que regresaba a la misma pestaña). La cuenta regresiva abre `#plan`.
- [P] Se quita «Repetir semana y eventos», que llevaba a la misma página.
