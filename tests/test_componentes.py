"""Sistema de diseño en código (D2): componentes.css sin valores sueltos, cada componente con su bloque y su ejemplo
en el catálogo, y /diseno solo para el admin."""
import json
import re
import subprocess
from html import unescape
from pathlib import Path

import pytest

import viaje
from web import oauth
from web.sitio import ESTATICOS_SITE
from web.modelos import Usuario
from ayudas import codigo_de, con_codigo, crear_usuario, entrar, post
from test_sitio_arte import con_node

ROOT = Path(__file__).resolve().parent.parent
CSS = (ROOT / "site" / "componentes.css").read_text()
CATALOGO = (ROOT / "site" / "catalogo.html").read_text() + (ROOT / "site" / "catalogo.js").read_text()   # página + su código
COMPONENTES_JS = "".join((ROOT / "site" / f"componentes{part}.js").read_text() for part in ("", "_nav", "_datos", "_grupo", "_chat"))

# Componentes del sistema: carpeta del diseño -> (clase CSS de su bloque, función de DS que lo arma)
COMPONENTES = {
    "BannerCambio": ("banner-cambio", "bannerCambio"),
    "BarraTroteCaminata": ("barra-rw", "barraTroteCaminata"),
    "Avatar": ("avatar", "avatar"),
    "Boton": ("boton", "boton"),
    "BotonDespliega": ("despliega", "botonDespliega"),
    "Campo": ("campo", "campo"),
    "Casilla": ("opcion", "opciones"),
    "Chip": ("chip", "chip"),
    "Confirmacion": ("confirmacion", "confirmacion"),
    "Copiar": ("copiar", "copiar"),
    "Desplegable": ("desplegable", "desplegable"),
    "Encabezado": ("encabezado", "encabezado"),
    "ErrorCarga": ("error-carga", "errorCarga"),
    "EstadoVacio": ("vacio", "estadoVacio"),
    "FilaHistorial": ("historial", "filaHistorial"),
    "FilaSesion": ("fila-ses", "filaSesion"),
    "Formulario": ("formulario", "formulario"),
    "GraficaBarras": ("graf", "graficaBarras"),
    "GraficaLinea": ("graf", "graficaLinea"),
    "HojaInBody": ("ib-grupo", "hojaInBody"),
    "Menu": ("menu", "menu"),
    "MenuChico": ("mchico", "menuChico"),
    "Pasos": ("pasos", "pasos"),
    "Pestanas": ("segmento", "segmento"),
    "Pie": ("pie", "pie"),
    "PrimerosPasos": ("pi-tarjeta", "primerosPasos"),
    "FilaActividad": ("act-fila", "filaActividad"),
    "CabeceraPersona": ("pers-cab", "cabeceraPersona"),
    "SelectorUnidad": ("unidad", "selectorUnidad"),
    "Semana de una tarjeta de miembro": ("mini-semana", "miniSemana"),
    "PanelComentarios": ("coments", "panelComentarios"),
    "BotonComentarios": ("reac-com", "botonComentarios"),
    "Ranking": ("marca-t", "ranking"),
    "Silueta": ("slt", "silueta"),
    "Tabla": ("tabla", "tabla"),
    # Piezas de Hoy que no tenían preview propio (se agregaron en D3a)
    "SelectorSemana": ("sel", "selectorSemana"),
    "AnilloPlan": ("plan", "anilloPlan"),
    "Calendario": ("cal", "calendario"),
    "Numeros": ("tiles", "tiles"),
    "BarraZonas": ("zbar-w", "barraZonas"),
    "Pestanas inferiores": ("tabs", "tabs"),
}

# Únicos valores crudos que se permiten en componentes.css (decisión explícita; todo lo demás va con var(--token))
COLORES_PERMITIDOS = {("rgba(0, 0, 0, .28)", ".menu"), ("rgba(0, 0, 0, .9)", ".vf"), ("rgba(0, 0, 0, .55)", ".vf-cerrar"), ("#fff", ".vf-cerrar")}   # el visor de fotos es oscuro en ambos temas
RADIOS_PX_PERMITIDOS = {"3px", "8px", "3px 3px 0 0"}   # chip de leyenda, tooltip y corchete de la silueta
NOMBRES_DE_COLOR = ("white|black|red|green|blue|gray|grey|yellow|orange|purple|pink|brown|silver|navy|teal|aqua|lime|"
                    "maroon|olive|fuchsia|cyan|magenta|gold|crimson|coral|salmon|tomato|violet|indigo|ivory|beige")


def reglas(css: str):
    """[(selector, cuerpo)] de las reglas sin anidar; las @media/@container se aplanan (sus reglas internas cuentan)."""
    sin_comentarios = re.sub(r"/\*.*?\*/", "", css, flags=re.S)
    return [(s.strip(), c) for s, c in re.findall(r"([^{}]+)\{([^{}]*)\}", sin_comentarios)]


def test_sin_colores_ni_radios_sueltos():
    crudos = []
    for selector, cuerpo in reglas(CSS):
        selector = re.sub(r"^@[^{]*\s", "", selector).strip()
        for m in re.finditer(r"#[0-9a-fA-F]{3,8}\b|\b(?:rgba?|hsla?)\([^)]*\)", cuerpo):
            if (m.group(0), selector) not in COLORES_PERMITIDOS:
                crudos.append((selector, m.group(0)))
        for m in re.finditer(rf"(?<![-\w#.])(?:{NOMBRES_DE_COLOR})(?![-\w(])", cuerpo):
            crudos.append((selector, m.group(0)))
        for m in re.finditer(r"border(?:-[a-z]+)*-radius\s*:\s*([^;]+)", cuerpo):
            valor = re.sub(r"var\([^)]*\)", "", m.group(1)).strip()
            if re.search(r"\d+(?:\.\d+)?px", valor) and valor not in RADIOS_PX_PERMITIDOS:
                crudos.append((selector, f"border-radius: {valor}"))
    assert not crudos, crudos
    # y lo permitido sí aparece donde se dijo (si deja de usarse, que se quite de la lista)
    for color, selector in COLORES_PERMITIDOS:
        assert any(color in c and selector == s for s, c in reglas(CSS)), (color, selector)


def test_cada_componente_tiene_bloque_y_ejemplo_en_el_catalogo():
    selectores = " ".join(s for s, _ in reglas(CSS))
    for nombre, (clase, funcion) in COMPONENTES.items():
        assert re.search(rf"\.{re.escape(clase)}(?![\w-])", selectores), f"{nombre}: falta .{clase} en componentes.css"
        assert re.search(rf"\b{funcion}\s*[:=(]|\b{funcion}\s*,", COMPONENTES_JS), f"{nombre}: falta DS.{funcion} en componentes.js"
        assert f"DS.{funcion}(" in CATALOGO, f"{nombre}: falta su ejemplo (DS.{funcion}) en catalogo.html"


def test_catalogo_solo_carga_tokens_y_componentes():
    assert 'href="tokens.css"' in CATALOGO and 'href="componentes.css"' in CATALOGO and "styles.css" not in CATALOGO
    scripts = re.findall(r'<script src="([^"]+)"', CATALOGO)
    assert scripts == ["tema.js", "base.js", "iconos.js", "charts.js", "componentes.js", "componentes_nav.js", "componentes_datos.js", "componentes_grupo.js", "componentes_chat.js", "arte.js", "celebraciones.js",
                       "vestuario.js", "corredor.js", "viaje_dibujos.js", "viaje_hoy.js", "escenas.js", "escenas_yucatan.js", "escenas_holanda.js", "escenas_camino_primitivo.js", "mapa_camara.js", "mapa_vida.js", "mapa_vida_yucatan.js", "mapa_vida_holanda.js", "mapa_vida_camino_primitivo.js", "viaje_mapa.js", "viaje_pasaporte.js", "viaje.js"]   # los nueve últimos: las escenas de Tu viaje
    assert "Sistema de diseño" in CATALOGO and "data-theme" in CATALOGO


def test_diseno_solo_para_admin(web_ctx):
    assert web_ctx.cliente().get("/diseno").status_code == 404      # sin sesión
    crear_usuario(web_ctx, "normal@x.com")
    r = entrar(web_ctx, web_ctx.cliente(), "normal@x.com").get("/diseno")
    assert r.status_code == 404                                       # con sesión, pero no admin
    admin = crear_usuario(web_ctx, "admin@x.com")
    with web_ctx.sesiones() as db:
        db.get(Usuario, admin).es_admin = True
        db.commit()
    r = entrar(web_ctx, web_ctx.cliente(), "admin@x.com").get("/diseno")
    assert r.status_code == 200 and "Sistema de diseño" in r.text and "catalogo.js" in r.text
    lista = json.loads(unescape(re.search(r'<main id="catalogo" data-ciudades="([^"]*)"', r.text)[1]))   # las escenas de Tu viaje
    assert lista == viaje.ciudades()
    assert "data-objetos" not in r.text   # las estampitas ya no existen


def test_la_liga_compartida_del_diseno_pide_entrar_y_regresa(web_ctx):
    uid = crear_usuario(web_ctx, "amiga@x.com", con_ajustes=True)
    cl = web_ctx.cliente()
    r = cl.get("/diseno?abre=tu-viaje", follow_redirects=False)
    assert r.status_code == 303 and r.headers["location"] == "/entrar" and "oauth_volver" in r.headers["set-cookie"]
    post(cl, "/entrar", correo="amiga@x.com")
    r = con_codigo(cl, "amiga@x.com", codigo_de(web_ctx))
    assert r.headers["location"] == "/diseno?abre=tu-viaje"
    assert cl.get("/diseno?abre=tu-viaje").status_code == 404        # entrar no da el permiso
    with web_ctx.sesiones() as db:
        db.get(Usuario, uid).ve_diseno = True
        db.commit()
    assert cl.get("/diseno?abre=tu-viaje").status_code == 200
    for mala in ("/diseno", "/diseno?abre=", "/diseno?abre=A%0d", "/diseno?abre=tu-viaje%26x=1"):
        assert web_ctx.cliente().get(mala, follow_redirects=False).status_code == 404, mala
    for mala in ("/diseno", "/diseno?abre=tu-viaje&x=//otro.com", "//otro.com/diseno?abre=tu-viaje"):
        assert oauth.volver_seguro(mala) == "/", mala


def test_catalogo_no_es_estatico_y_los_nuevos_si():
    assert "catalogo.html" not in ESTATICOS_SITE
    for nombre in ("base.js", "componentes.js", "componentes.css"):
        assert nombre in ESTATICOS_SITE


@con_node
@pytest.mark.parametrize("pedido", ["", "?abre=tu-viaje", "?abre=marca", "?abre=c-ds-cinco", "?abre=otra-cosa"])
def test_catalogo_abre_los_tres_primeros_y_la_liga_pedida(pedido):
    codigo = (ROOT / "site" / "catalogo.js").read_text(encoding="utf-8")
    armado = codigo[codigo.index("const GRUPOS ="):codigo.index("// Marca\n")]
    final = codigo[codigo.index("const raiz ="):]
    js = """
const todos = (n) => (n && n.hijos ? n.hijos.flatMap((x) => (x && x.tag ? [x, ...todos(x)] : [])) : []);
const a_la_vista = [], copiadas = [];
const h = (tag, attrs, ...hijos) => {
  const n = { tag, ...attrs, hijos: hijos.flat(), addEventListener() {}, scrollIntoView() { a_la_vista.push(n.id || n.hijos[0].hijos[0].hijos[0]); },
    setAttribute(k, v) { n[k] = v; }, replaceChildren(...x) { n.hijos = x; }, classList: { add() {} } };
  n.querySelectorAll = () => todos(n).filter((y) => y.class === "comp");
  return n;
};
const DS = { ico: (nombre) => h("svg", { nombre }), botonIco: (nombre, etiqueta, o) => h("button", { nombre, etiqueta, onclick: o.onclick }) };
const location = { origin: "https://x.test", search: """ + json.dumps(pedido) + """ };
Object.defineProperty(globalThis, "navigator", { value: { clipboard: { writeText: async (t) => copiadas.push(t) } } });
globalThis.setTimeout = () => 0;
const main = h("main", {});
main.append = (n) => main.hijos.push(n);
const document = { getElementById: () => main };
""" + armado + """
def("Marca", "Uno", "DS.uno()", "q", "ej");
def("Marca", "Dos", "DS.dos()", "q", "ej");
for (const n of ["uno", "dos", "tres", "cuatro", "cinco"]) def("Datos", n, "DS." + n + "()", "q", "ej");
def("Tu viaje", "Escenas", "ESCENAS.abrir()", "q", "ej");
""" + final + """
const grupos = main.hijos.filter((g) => g.hijos[1].hijos.length);
const ve = (g) => [!!g.open, g.hijos[0].hijos[1].hijos[0], g.hijos[1].hijos.map((b) => (b.tag === "details" ? !!b.open : b.tag))];
const botones = todos(main).filter((n) => n.nombre === "liga" && n.tag === "button");
let frenado = 0;
(async () => {
  const toque = { preventDefault: () => frenado++, stopPropagation: () => frenado++ };
  await botones[0].onclick(toque);
  await grupos[1].hijos[1].hijos[1].hijos[0].hijos[0].hijos.at(-1).onclick(toque);   // el de un bloque, junto a su título
  console.log(JSON.stringify({ grupos: grupos.map(ve), a_la_vista, copiadas, frenado, botones: botones.length, tras: botones[0].hijos[0].nombre }));
})();
"""
    r = json.loads(subprocess.run(["node"], input=js, capture_output=True, text=True, check=True).stdout)
    abre = pedido.removeprefix("?abre=")
    assert r["grupos"] == [[abre == "tu-viaje", 1, ["section"]], [abre == "marca", 2, [True, True]],
                           [abre == "c-ds-cinco", 5, [True, True, True, False, abre == "c-ds-cinco"]]]
    assert r["a_la_vista"] == {"tu-viaje": ["Tu viaje"], "marca": ["Marca"], "c-ds-cinco": ["c-ds-cinco"]}.get(abre, [])
    grupos = len(re.findall(r'"[^"]+": \[\]', armado[:armado.index("};")]))
    assert r["botones"] == 8 + grupos   # uno junto a cada título: los bloques y los grupos
    assert r["copiadas"] == ["https://x.test/diseno?abre=tu-viaje", "https://x.test/diseno?abre=c-ds-dos"]
    assert r["frenado"] == 4 and r["tras"] == "check"   # el toque no abre ni cierra; el icono cambia a ✓


def test_catalogo_ensena_los_botones_grandes_sin_la_clase_js():
    html = (ROOT / "site" / "catalogo.html").read_text(encoding="utf-8")
    assert "html:not(.js) .muestra .botones-grandes { display: grid; }" in html


def test_orden_de_scripts_del_sitio():
    html = (ROOT / "site" / "index.html").read_text()
    assert re.findall(r'<script src="([^"]+)"', html) == ["pronto.js", "errores.js", "uso.js", "tema.js", "detalles.js", "base.js", "iconos.js", "charts.js", "componentes.js", "componentes_nav.js", "componentes_datos.js", "componentes_grupo.js", "componentes_chat.js", "arte.js", "celebraciones.js", "celebra_hoy.js", "notif.js", "app.js", "vista_semanas.js", "vista_comun.js", "vista_plan.js", "vista_progreso.js", "vista_grupo.js", "vista_chat.js", "vista_feed.js", "vista_actividades.js", "vista_sueno.js", "vista_viajes.js", "vistas.js"]


def test_filas_de_botones_y_textos_largos_no_desbordan():
    cuerpo = dict(reglas(CSS))
    assert "flex-wrap: wrap" in cuerpo[".botones"] and "flex-wrap: wrap" in cuerpo[".banner-cambio .bc-acc"]
    assert "overflow-wrap: anywhere" in cuerpo[".error-carga .ec-t, .error-carga .ec-x, .confirmacion p, .confirmacion li, .vacio .vc-t, .vacio .vc-x"]


def _clases_usadas():
    """Clases que arman app.js, vistas.js, componentes.js y charts.js (class: "a b", plantillas con ${}, classList.add) y index.html."""
    usadas = set()
    for nombre in ("app.js", "vista_semanas.js", "vista_comun.js", "vista_plan.js", "vista_progreso.js", "vista_grupo.js", "vista_chat.js", "vista_feed.js", "vista_actividades.js", "vista_sueno.js", "vista_viajes.js", "vista_monito.js", "vistas.js", "componentes.js", "componentes_nav.js", "componentes_datos.js", "componentes_grupo.js", "componentes_chat.js", "arte.js", "celebraciones.js", "celebra_hoy.js", "charts.js", "iconos.js"):
        texto = (ROOT / "site" / nombre).read_text()
        for m in re.finditer(r'class(?:Name)?\s*[:=]\s*("([^"]*)"|`([^`]*)`)', texto):
            crudo = m.group(2) if m.group(2) is not None else m.group(3)
            usadas |= {t for t in re.sub(r"\$\{[^}]*\}", " ", crudo).split() if re.fullmatch(r"[A-Za-z][\w-]*", t)}
        usadas |= set(re.findall(r'classList\.add\("([^"]+)"\)', texto))
    for m in re.finditer(r'class="([^"]+)"', (ROOT / "site" / "index.html").read_text()):
        usadas |= set(m.group(1).split())
    return usadas


def _clases_de(css: str):
    return set(re.findall(r"\.([A-Za-z_][\w-]*)", re.sub(r"/\*.*?\*/", "", css, flags=re.S)))


def test_toda_clase_usada_por_el_sitio_tiene_regla():
    reglas = _clases_de(CSS) | _clases_de((ROOT / "site" / "styles.css").read_text())
    assert not sorted(_clases_usadas() - reglas)


def test_styles_css_no_tiene_reglas_muertas():
    codigo = "".join((ROOT / "site" / n).read_text() for n in ("app.js", "vista_semanas.js", "vista_comun.js", "vista_plan.js", "vista_progreso.js", "vista_grupo.js", "vista_chat.js", "vista_feed.js", "vista_actividades.js", "vista_sueno.js", "vista_viajes.js", "vista_monito.js", "vistas.js", "componentes.js", "componentes_nav.js", "componentes_datos.js", "componentes_grupo.js", "componentes_chat.js", "arte.js", "celebraciones.js", "celebra_hoy.js", "viaje_hoy.js", "charts.js", "iconos.js", "index.html"))
    dinamicas = {"g0", "g1", "g2", "g3", "g4", "g5", "z1", "z2", "z3", "z4", "z5", "s1", "s2", "walk", "azul", "aqua", "violeta", "amarillo"}   # se arman con ${…}
    propias = _clases_de((ROOT / "site" / "styles.css").read_text())
    muertas = {c for c in propias if c not in dinamicas and not re.search(rf"(?<![\w-]){re.escape(c)}(?![\w-])", codigo)}
    assert not muertas, muertas


def test_simulador_solo_admin_y_completo(web_ctx):
    from plan import simulador
    assert web_ctx.cliente().get("/admin/simulador").status_code == 404      # sin sesión
    crear_usuario(web_ctx, "normal@x.com")
    assert entrar(web_ctx, web_ctx.cliente(), "normal@x.com").get("/admin/simulador").status_code == 404
    admin = crear_usuario(web_ctx, "admin@x.com")
    with web_ctx.sesiones() as db:
        db.get(Usuario, admin).es_admin = True
        db.commit()
    c = entrar(web_ctx, web_ctx.cliente(), "admin@x.com")
    r = c.get("/admin/simulador")
    assert r.status_code == 200 and "sim-matriz" in r.text and "Umbrales" in r.text
    for p in simulador.cargar_personas():
        assert p["nombre"].replace("'", "&#39;") in r.text
    assert "progresion_pct" in r.text and "<option" not in r.text.split("sim-matriz")[0].split("<h1")[-1]   # umbrales del motor v6 a la vista, sin selector de motor
    assert "/admin/simulador" in c.get("/admin").text


def _args_replace_children(src):
    """Argumentos (texto) de cada `.replaceChildren(...)` con paréntesis balanceados."""
    for m in re.finditer(r"replaceChildren\(", src):
        i, nivel = m.end(), 1
        while i < len(src) and nivel:
            nivel += {"(": 1, ")": -1}.get(src[i], 0)
            i += 1
        yield src[m.end():i - 1]


def test_replacechildren_no_recibe_null_sin_filtrar():
    """`replaceChildren(null)` escribe «null» en la página: si un hijo puede ser null, se filtra."""
    malos = []
    for js in sorted((ROOT / "site").glob("*.js")):
        for args in _args_replace_children(js.read_text()):
            plano, nivel = "", 0   # solo lo que está fuera de (...) y {...}: los hijos directos
            for c in args:
                if c in "({":
                    nivel += 1
                if nivel == 0:
                    plano += c
                if c in ")}":
                    nivel -= 1
            tern_null = re.search(r"\?\s*null\s*:|\?[^?:]*:\s*null\s*[,)\]]", plano)
            if tern_null and ".filter(" not in args:
                malos.append(f"{js.name}: {args[:60]!r}")
    assert not malos, malos


def test_toda_animacion_usada_tiene_sus_keyframes():
    css = "".join((ROOT / "site" / n).read_text() for n in ("componentes.css", "styles.css"))
    definidas = re.findall(r"@keyframes\s+([\w-]+)", css)
    usadas = set(re.findall(r"\b(ahi-[\w-]+)", "".join(re.findall(r"animation(?:-name)?:([^;}]+)", css))))
    assert usadas <= set(definidas), usadas - set(definidas)
    assert len(definidas) == len(set(definidas))   # sin nombres repetidos: la segunda definición ganaría en silencio


def test_chat_chico_se_abre_suave_y_suelta_el_scroll():
    reglas = re.findall(r"\.(?:chat-chico[^{]*)?chc-lista[^{]*\{[^}]*\}", CSS)
    texto = " ".join(reglas)
    assert re.search(r"\.chc-lista\s*\{[^}]*transition:\s*height\s+var\(--dur-normal\)\s+var\(--ease-suave\)", CSS)
    assert re.search(r"@media \(prefers-reduced-motion: reduce\)\s*\{\s*\.chc-lista\s*\{\s*transition:\s*none", CSS)
    assert "overscroll-behavior" not in texto


def test_chat_chico_tres_cerrado_y_botones_en_el_encabezado():
    js = COMPONENTES_JS
    assert "msgs.slice(-5)" in js and "msgs.slice(-3)" not in js
    assert re.search(r'class: "chc-btn chc-abrir", "aria-label"', js)
    assert re.search(r'class: "chc-btn chc-ver", "aria-label": verMas, "aria-expanded": "false"', js)
    assert re.search(r"\.chc-lista\s*\{[^}]*flex-direction:\s*column;\s*justify-content:\s*flex-end;\s*height:\s*calc\(10\.5em \+ 2 \* var\(--space-4\)\)", CSS)
    assert re.search(r"\.chc-fila\.chc-aviso\s*\{\s*min-height:\s*2\.25em", CSS) and re.search(r"\.chc-fila\s*\{[^}]*min-height:\s*3\.5em", CSS)
    assert "chc-aviso" in js and "chc-sigue" in js and re.search(r"\.chc-fila\.chc-sigue\s*\{\s*min-height:\s*2\.5em", CSS) and "dataset.autor" in js and re.search(r"chc-abierto\) \.chc-lista\s*\{[^}]*mask-image", CSS)
    assert re.search(r"\.cb-lado\s*\{[^}]*width:\s*28px", CSS) and re.search(r"\.cb-lado \.avatar\.xs\s*\{\s*width:\s*28px;\s*height:\s*28px", CSS)
    assert re.search(r"\.chc-btn\s*\{[^}]*width:\s*44px;\s*height:\s*44px", CSS)
    assert re.search(r"\.chc-nuevos\s*\{[^}]*width:\s*22px;\s*height:\s*22px", CSS)
    assert re.search(r"chc-abierto \.chc-ver \.ico\s*\{\s*transform:\s*rotate\(180deg\)", CSS)


def test_chat_completo_solo_traba_scroll_a_la_vista():
    """Regresar de chat completo a Viajes deja #vista-grupo oculto con su panel de chat sin ocultar:
    las reglas que traban el scroll de la página deben exigir que #vista-grupo esté a la vista."""
    css = (ROOT / "site" / "styles.css").read_text(encoding="utf-8")
    reglas = [l for l in css.splitlines() if l.startswith("body:has(") and ".grupo-panel.chat" in l]
    assert reglas
    for l in reglas:
        assert "#vista-grupo:not([hidden]) >" in l, l


def test_chat_agrupa_consecutivos_como_whatsapp():
    js = COMPONENTES_JS
    css = (ROOT / "site" / "componentes.css").read_text()
    grupo = "".join((ROOT / "site" / n).read_text() for n in ("vista_grupo.js", "vista_chat.js"))
    assert 'dataset.autor = yo ? "yo"' in js and "clave && clave === ant" in js   # racha sobre lo visible
    assert re.search(r"\.chc-fila\.chc-sigue \.cb-nombre,[^{]*\.cb-lado > \*\s*\{\s*display:\s*none", css)
    assert re.search(r"\.cb\.sigue\s*\{\s*margin-top:\s*var\(--space-2\)", css)
    assert "m.yo ? prev.yo" in grupo and "mostrarAutor: !mismo" in grupo


def test_pastilla_de_caras_y_caja_de_monitos():
    css = (ROOT / "site" / "styles.css").read_text()
    js = (ROOT / "site" / "vista_viajes.js").read_text()
    assert re.search(r"\.sn-pastilla\s*\{[^}]*min-height:\s*44px[^}]*border-radius:\s*var\(--radius-pill\)", css)
    assert re.search(r"\.sn-caras \.sg-cara\s*\{\s*width:\s*32px;\s*height:\s*32px", css)
    assert re.search(r"\.sn-caras \.sg-cara \+ \.sg-cara\s*\{\s*margin-left:\s*calc\(-1 \* var\(--space-2\)\)", css)   # initials stay readable
    assert re.search(r"\.sn-caras \.sg-mas\s*\{[^}]*white-space:\s*nowrap", css)   # «y N más» on one line
    assert re.search(r"\.sn-caja\s*\{[^}]*border-radius:\s*var\(--radius-card\)", css)
    assert re.search(r"\.gm-todos\s*\{\s*display:\s*flex;\s*flex-wrap:\s*wrap;\s*justify-content:\s*center", css)
    assert 'class: "sn-pastilla sn-ver"' in js and 'class: "sn-caja"' in js


def test_tu_viaje_en_viajes_tiene_monito_semana_y_tira_del_pasaporte():
    sen = (ROOT / "site" / "vista_viajes.js").read_text()
    assert "tuMonitoNodo" in sen and "CORREDOR.figura" in sen and "#monito/${v.zona}" in sen
    assert "tuPasaporteNodo" in sen and "#viaje/mio/pasaporte" in sen and "VIAJE.sello" in sen
    css = (ROOT / "site" / "styles.css").read_text()
    for clase in (".tv-mono", ".tv-semana", ".tv-pas", ".tv-sellos"):
        assert clase in css


def test_esqueleto_suave_es_un_solo_componente_y_respeta_movimiento_reducido():
    css = (ROOT / "site" / "componentes.css").read_text(encoding="utf-8")
    js = COMPONENTES_JS
    assert "const esqueleto = " in js and "const sustituye = " in js and "esqueleto, sustituye," in js
    assert '"aria-hidden": "true"' in js[js.index("const esqueleto"):js.index("const sustituye")]
    assert "@keyframes esq-pasa" in css and "1.4s" in css and ".esq-entra { animation: esq-entra .15s" in css
    assert "prefers-reduced-motion: reduce) { .esq { animation: none; }" in css
    sencillo = (ROOT / "site" / "vista_viajes.js").read_text(encoding="utf-8")
    assert sencillo.count("DS.esqueleto(") >= 5 and "DS.sustituye(" in sencillo


@con_node
def test_menciones_se_resaltan_por_tramos_sin_innerhtml():
    ini = COMPONENTES_JS.index("const textoConMenciones")
    fin = COMPONENTES_JS.index("const burbujaChat")
    js = "const h = (tag, a, ...hijos) => ({ tag, class: a.class, hijos });\n" + COMPONENTES_JS[ini:fin] + """
const t = "@Ana ve <b>@Luis</b> ok";
console.log(JSON.stringify([textoConMenciones(t, [[0, 4, false], [11, 16, true], [99, 120, false]]), textoConMenciones("hola", null)]));
"""
    a, b = json.loads(subprocess.run(["node"], input=js, capture_output=True, text=True, check=True).stdout)
    assert a == ["@", {"tag": "span", "class": "chat-mencion", "hijos": ["Ana"]}, " ve <b>", "@", {"tag": "span", "class": "chat-mencion chat-mencion-tu", "hijos": ["Luis"]}, "</b> ok"]
    assert b == ["hola"]


def test_flotante_empezar_en_la_barra():
    css = (ROOT / "site" / "styles.css").read_text(encoding="utf-8")
    assert ".flotante.en-barra" in css and "con-flotante" not in css
    vistas = (ROOT / "site" / "vistas.js").read_text(encoding="utf-8")
    assert "con-flotante" not in vistas and '"en-barra"' in vistas and "pintarFlotante(vistaActual)" in vistas


def test_chat_chico_reacciona_como_el_completo_y_un_toque_largo_abre_un_solo_menu():
    """Touching the small chat's messages never expands it (only the arrow does); its bubbles get the full chat's menu and chips;
    Android's contextmenu on the same long press must not open a second menu (closing one left the other open)."""
    js = COMPONENTES_JS
    viajes = (ROOT / "site" / "vista_viajes.js").read_text()
    assert 'class: "chc-lista", role: "region"' in js and "nodo.expandir(!abierto); }," not in js.split('class: "chc-lista"')[1].split("\n")[0]
    assert re.search(r'"contextmenu", \(e\) => \{ e\.preventDefault\(\); if \(menuAbierto\) return;', js)
    assert "onMenu: S ? () => chatMenu(S, m) : null" in viajes and "chatReaccionar(S, m, emoji)" in viajes
    assert re.search(r"\.v-chips > \.vr-rep svg\s*\{\s*width:\s*18px;\s*height:\s*18px", (ROOT / "site" / "viaje.css").read_text())


@con_node
def test_globo_uno_tocarlo_no_sigue_la_liga_de_la_tarjeta_y_tocar_fuera_solo_lo_cierra():
    ini = COMPONENTES_JS.index("  let globoAbierto = null;")
    fin = COMPONENTES_JS.index("  /** El globito de una ciudad")
    js = """
const oyentes = {}, ligas = new Set();
globalThis.document = { addEventListener: (t, f) => { oyentes[t] = f; }, removeEventListener: (t) => { delete oyentes[t]; } };
globalThis.setTimeout = (f) => { f(); return 0; };
""" + COMPONENTES_JS[ini:fin].replace("let globoAbierto", "var globoAbierto") + """
const nodo = (padre) => ({ padre, parentNode: padre, hijos: [], clicks: [], classList: { add() {} }, remove() {}, closest(s) { return s === "a" && ligas.has(this) ? this : null; },
  addEventListener(t, f) { this.clicks.push(f); }, contains(x) { return x === this || this.hijos.some((h) => h.contains(x)); } });
const dibujo = nodo(null), globo = nodo(dibujo), otro = nodo(dibujo), ver = nodo(globo), fuera = nodo(null);
dibujo.hijos.push(globo, otro); globo.hijos.push(ver); ligas.add(ver);
dibujo.contains = (x) => x === dibujo || [globo, otro, ver].includes(x);
const toque = (objetivo, f) => { let frenos = 0; f({ target: objetivo, preventDefault: () => frenos++, stopPropagation() {} }); return frenos; };
const sale = [];
const abre = () => { const cierres = []; const cierra = DS_globoUno(globo, () => cierres.push(1)); return { cierres, cierra }; };
let a = abre();
const sobre_globito = [toque(globo, globo.clicks[0]), a.cierres.length];
globo.clicks.length = 0; a = abre();
const su_liga = [toque(ver, globo.clicks[0]), a.cierres.length];
globo.clicks.length = 0; a = abre();
const mismo_dibujo = [toque(otro, oyentes.click), a.cierres.length];
globo.clicks.length = 0; a = abre();
const afuera = [toque(fuera, oyentes.click), a.cierres.length];
console.log(JSON.stringify({ sobre_globito, su_liga, mismo_dibujo, afuera }));
""".replace("DS_globoUno", "globoUno")
    r = json.loads(subprocess.run(["node", "-"], input=js, capture_output=True, text=True, check=True).stdout)
    assert r["sobre_globito"] == [1, 1]   # tocar el globito: no sigue la liga de la tarjeta, y se cierra
    assert r["su_liga"] == [0, 0]   # su «Verla en grande ›» sí navega y no lo cierra a la fuerza
    assert r["mismo_dibujo"] == [1, 1]   # tocar otra parte del dibujo: solo lo cierra
    assert r["afuera"] == [0, 1]   # tocar fuera de la tarjeta: lo cierra sin frenar la liga


def test_tanda2_layout_rules_long_route_strip_bottom_bars_and_faces():
    """L: the trip card's column never grows past the card; O: the page's bottom padding is the measured height of the fixed bars;
    Q: the tile's faces sit side by side (initials stay readable); N: the «+ Registrar» pill is only drawn with training (one primary action)."""
    assert re.search(r"\.viaje-ruta\s*\{[^}]*grid-template-columns:\s*minmax\(0,\s*1fr\)", CSS)
    assert re.search(r"body:has\(#barras-fijas\)\s*\{[^}]*padding-bottom:\s*calc\(var\(--barra-inferior\)", CSS)
    assert re.search(r"#barras-fijas\s*\{[^}]*position:\s*fixed", CSS)
    assert re.search(r"\.sg-cara \+ \.sg-cara\s*\{\s*margin-left:\s*var\(--space-4\)", CSS)
    viajes = (ROOT / "site" / "vista_viajes.js").read_text()
    assert 'const reg = hayEntreno() ? (ui().primer_inicio || {}).registrar : null' in viajes
    assert '--barra-inferior' in viajes and "medirBarraInferior();" in viajes
    assert 'new ResizeObserver(medirBarraInferior).observe($("barras-fijas"))' in viajes
    nav = (ROOT / "site" / "componentes_nav.js").read_text()
    assert "quienes.slice(0, 2)" in nav


def test_route_picker_is_a_wrapping_grid_not_a_sideways_strip():
    """R: every route is in view at once (two columns), nothing scrolls sideways, so a tap on a route always selects it."""
    viaje = (ROOT / "site" / "viaje.css").read_text()
    row = re.search(r"\.v-fila-rutas\s*\{([^}]*)\}", viaje).group(1)
    assert "display: grid" in row and "repeat(2, minmax(0, 1fr))" in row and "overflow-x" not in row
    assert "flex: 0 0 8.75rem" not in viaje


def test_own_labels_are_not_third_person_and_the_own_message_sheet_is_named_by_what_it_does():
    """T: «Ver tu perfil» (not «Ver el perfil de Tú»); the sheet of one's own message is «Tu mensaje» with «Borrar mi mensaje»."""
    grupo = (ROOT / "site" / "vista_grupo.js").read_text()
    chat = (ROOT / "site" / "vista_chat.js").read_text()
    assert 'it.mia ? T("sitio.gr.corr_ver_mio") : T("sitio.gr.corr_ver"' in grupo
    assert 'T(m.yo ? "sitio.chat.borrar_mio" : "sitio.chat.borrar")' in chat and 'T(m.yo ? "sitio.chat.menu_mio" : "sitio.chat.reaccionar")' in chat
    es = (ROOT / "i18n" / "es.yaml").read_text()
    assert 'sitio.gr.corr_ver_mio: "Ver tu perfil"' in es and 'sitio.chat.borrar_mio: "Borrar mi mensaje"' in es
