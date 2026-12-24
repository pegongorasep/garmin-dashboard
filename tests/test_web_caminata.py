"""S3: anotar caminata (`/caminata/nueva`)."""
import json
import re
from datetime import date, timedelta
from pathlib import Path

import pytest

from ayudas import csrf_de, listo
from test_sitio_arte import con_node
from web import manual, viaje_km
from web.modelos import Grupo, MiembroGrupo

ROOT = Path(__file__).resolve().parent.parent
HOY = date(2026, 11, 25)   # el reloj de `listo`


def enviar(cl, **campos):
    r = cl.get("/caminata/nueva")
    return cl.post("/caminata/nueva", data={"csrf": csrf_de(r.text), **campos}, follow_redirects=False)


def filas(web_ctx, uid):
    with web_ctx.sesiones() as db:
        return [(f.tipo, f.fecha, f.distancia_m, f.duracion_s) for f in manual.de_persona(db, uid)]


def test_get_con_y_sin_sesion(web_ctx):
    uid, cl = listo(web_ctx)
    r = cl.get("/caminata/nueva")
    assert r.status_code == 200 and "Registrar caminata" in r.text and 'max="2026-11-25"' in r.text and "data-un-envio" in r.text
    assert "Tu monito avanza en el mapa" in r.text and "Tu grupo verá" not in r.text
    with web_ctx.sesiones() as db:
        g = Grupo(nombre="G", creado_por=uid)
        db.add(g)
        db.commit()
        db.add(MiembroGrupo(grupo_id=g.id, usuario_id=uid))
        db.commit()
    assert "Tu grupo verá" in cl.get("/caminata/nueva").text
    from fastapi.testclient import TestClient
    anon = TestClient(web_ctx.app)
    r = anon.get("/caminata/nueva", follow_redirects=False)
    assert r.status_code == 303 and r.headers["location"] == "/entrar"


@pytest.mark.parametrize("campos,fecha", [({"dia": "hoy"}, HOY), ({"dia": "ayer"}, HOY - timedelta(days=1)),
                                          ({"dia": "otro", "fecha": "2026-11-10"}, date(2026, 11, 10))])
def test_guarda_y_cuenta_para_el_viaje(web_ctx, campos, fecha):
    uid, cl = listo(web_ctx)
    r = enviar(cl, km="3,2", h="1", min="5", **campos)
    assert r.status_code == 303 and r.headers["location"] == "/#viaje"
    assert filas(web_ctx, uid) == [("caminar", fecha, 3200, 3900)]
    with web_ctx.sesiones() as db:
        assert viaje_km.de_persona(db, uid, date(2026, 11, 1)) == [(fecha, 3.2)]


def test_punto_decimal_y_solo_minutos(web_ctx):
    uid, cl = listo(web_ctx)
    assert enviar(cl, dia="hoy", km="2.5", h="", min="40").status_code == 303
    assert filas(web_ctx, uid)[0][2:] == (2500, 2400)


@pytest.mark.parametrize("campos,clave,donde", [
    ({"km": ""}, "Escribe la distancia", "km"), ({"km": "0"}, "La distancia no es válida", "km"),
    ({"km": "101"}, "máximo 100", "km"), ({"min": "0", "h": "0"}, "mayor a cero", "tiempo"),
    ({"min": "", "h": ""}, "Escribe el tiempo", "tiempo"), ({"h": "25"}, "24 horas", "tiempo"),
    ({"dia": "otro", "fecha": "2026-11-26"}, "no puede ser futura", "fecha"),
    ({"dia": "otro", "fecha": "ayer"}, "fecha válida", "fecha")])
def test_errores_regresan_el_formulario(web_ctx, campos, clave, donde):
    uid, cl = listo(web_ctx)
    base = {"dia": "hoy", "km": "3", "h": "0", "min": "30", "fecha": ""}
    r = enviar(cl, **{**base, **campos})
    assert r.status_code == 400 and clave in r.text and filas(web_ctx, uid) == []
    if "km" not in campos:
        assert 'value="3"' in r.text   # lo escrito se conserva


def test_csrf_falla(web_ctx):
    uid, cl = listo(web_ctx)
    cl.get("/caminata/nueva")
    r = cl.post("/caminata/nueva", data={"csrf": "mal", "dia": "hoy", "km": "3", "min": "30"}, follow_redirects=False)
    assert r.status_code == 403 and filas(web_ctx, uid) == []


def test_impossible_walk_is_refused_naming_the_pace_and_unusual_asks_once(web_ctx):
    """J: 52 km in 62 min (1:12 per km) is a hard stop with the pace named, values kept, no confirm; 10 km in 37:30 (3:45/km) asks once."""
    uid, cl = listo(web_ctx)
    r = enviar(cl, dia="hoy", km="52", h="1", min="2")
    assert r.status_code == 400 and "52 km en 1 h 02 min es demasiado rápido para ser real. Revisa los kilómetros o el tiempo." in r.text
    assert 'name="confirmar"' not in r.text and 'value="52"' in r.text and filas(web_ctx, uid) == []
    assert "serían" not in r.text   # plain words, no pace per km
    r = enviar(cl, dia="hoy", km="10", h="0", min="38")   # 3:48/km: unusual
    assert r.status_code == 200 and "Eso sería 3:48 por km caminando. ¿Seguro?" in r.text and "Sí, guardar así" in r.text
    assert filas(web_ctx, uid) == []
    firma = re.search(r'name="confirmar" value="([^"]+)"', r.text).group(1)
    assert enviar(cl, dia="hoy", km="10", h="0", min="38", confirmar=firma).status_code == 303 and len(filas(web_ctx, uid)) == 1
    r = enviar(cl, dia="hoy", km="11", h="0", min="42", confirmar=firma)   # the confirmation is tied to the values
    assert r.status_code == 200 and "¿Seguro?" in r.text
    assert enviar(cl, dia="hoy", km="3.2", h="0", min="40").status_code == 303   # a normal walk is not asked


def test_editing_a_walk_corrects_it_in_place_without_a_duplicate(web_ctx):
    """J: a walk is edited in place (same row, no duplicate) and the edit refuses an impossible pace."""
    uid, cl = listo(web_ctx)
    enviar(cl, dia="hoy", km="5", h="1", min="2")
    with web_ctx.sesiones() as db:
        fila_id = manual.de_persona(db, uid)[0].id
    r = cl.get(f"/actividad/{fila_id}")
    assert r.status_code == 200
    r = cl.post(f"/actividad/{fila_id}", data={"csrf": csrf_de(r.text), "tipo": "caminar", "fecha": "2026-11-25", "distancia": "52", "tiempo": "1:02:00"})
    assert r.status_code == 400 and "es demasiado rápido para ser real" in r.text
    r = cl.post(f"/actividad/{fila_id}", data={"csrf": csrf_de(r.text), "tipo": "caminar", "fecha": "2026-11-25", "distancia": "5.2", "tiempo": "1:02:00"})
    assert r.status_code == 303
    assert filas(web_ctx, uid) == [("caminar", HOY, 5200, 3720)]


def test_group_sample_text_follows_the_typed_km(web_ctx):
    """J: «Tú caminaste 3.2 km» is a sample: it shows the typed km (server side on a re-render, caminata.js while typing)."""
    uid, cl = listo(web_ctx)
    with web_ctx.sesiones() as db:
        g = Grupo(nombre="G", creado_por=uid)
        db.add(g)
        db.commit()
        db.add(MiembroGrupo(grupo_id=g.id, usuario_id=uid))
        db.commit()
    r = cl.get("/caminata/nueva")
    assert 'data-plantilla="Tu grupo verá: “Tú caminaste {km} km”' in r.text and 'style="visibility:hidden"' in r.text   # nothing typed: hidden
    r = enviar(cl, dia="hoy", km="4,5", h="", min="0")   # a wrong time: the page comes back with what was typed
    assert "Tú caminaste 4.5 km" in r.text


@con_node
def test_caminata_js_sample_follows_typing_and_the_date_picks_otro():
    import subprocess
    js = (ROOT / "web" / "estaticos" / "caminata.js").read_text(encoding="utf-8")
    prueba = """
const mk = () => { const l = {}; return { dataset: {}, classList: { toggle() {} }, addEventListener(e, f) { l[e] = f; }, l }; };
const km = Object.assign(mk(), { value: "" }), aviso = Object.assign(mk(), { textContent: "", style: {} });
aviso.dataset = { plantilla: "Tú caminaste {km} km", ejemplo: "3.2" };
const otro = { checked: false }, fecha = mk(), cam = { classList: { toggle() {} }, querySelector: () => fecha };
globalThis.document = { getElementById: (id) => ({ "cam-fecha": cam, "cam-aviso": aviso })[id], querySelector: (q) => (q.startsWith('input[name="km"]') ? km : q.includes('[value="otro"]') ? otro : null),
  querySelectorAll: () => [] };
""" + js + """
const res = [aviso.textContent, aviso.style.visibility];
km.value = "5,2"; km.l.input(); res.push(aviso.textContent);
km.value = "abc"; km.l.input(); res.push(aviso.textContent, aviso.style.visibility);
fecha.l.change(); res.push(otro.checked);
console.log(JSON.stringify(res));
"""
    r = subprocess.run(["node"], input=prueba, capture_output=True, text=True)
    assert r.returncode == 0, r.stderr[-800:]
    assert json.loads(r.stdout) == ["Tú caminaste 3.2 km", "hidden", "Tú caminaste 5.2 km", "Tú caminaste 3.2 km", "hidden", True]


@con_node
def test_zonas_js_max_and_resting_hr_are_one_value_across_both_forms():
    """U: the max / resting HR typed in the top form shows in the method panels below (and the other way round)."""
    import subprocess
    js = (ROOT / "web" / "estaticos" / "zonas.js").read_text(encoding="utf-8")
    prueba = """
const campo = (name, form, value = "") => { const l = {}; return { name, form, value, addEventListener(e, f) { l[e] = f; }, l }; };
const top = { fc_max: campo("fc_max", "top"), fc_reposo: campo("fc_reposo", "top") };
const below = { fc_max: campo("fc_max", "z"), fc_max_m: campo("fc_max_m", "z"), fc_reposo: campo("fc_reposo", "z") };
const todos = [...Object.values(top), ...Object.values(below)];
const oyentes = {};
const zonas = { dataset: { previa: "/p", vacia: "" }, addEventListener(e, f) { oyentes[e] = f; },
  querySelector: () => null, querySelectorAll: () => [] };
const arriba = { addEventListener(e, f) { oyentes["top" + e] = f; }, querySelectorAll: () => Object.values(top) };
globalThis.window = globalThis;
globalThis.fetch = () => new Promise(() => {});
globalThis.document = { getElementById: (id) => ({ "zonas-form": zonas, "fc-form": arriba, "zonas-nota": { textContent: "" } })[id],
  querySelectorAll: (q) => (/fc_max|fc_reposo/.test(q) ? todos.filter((c) => q.includes(c.name)) : []) };
""" + js + """
top.fc_max.value = "188"; oyentes.topinput({ target: top.fc_max });
top.fc_reposo.value = "52"; oyentes.topinput({ target: top.fc_reposo });
const res = [below.fc_max.value, below.fc_max_m.value, below.fc_reposo.value];
below.fc_max.value = "190"; oyentes.input({ target: below.fc_max });
res.push(top.fc_max.value, below.fc_max_m.value);
console.log(JSON.stringify(res));
"""
    r = subprocess.run(["node"], input=prueba, capture_output=True, text=True)
    assert r.returncode == 0, r.stderr[-800:]
    assert json.loads(r.stdout) == ["188", "188", "52", "190", "190"]


@con_node
def test_copiar_liga_js_shares_when_it_can_and_otherwise_copies_with_one_label_at_a_time():
    """V: «Compartir invitación» opens the share sheet; without it «Copiar invitación» → «Copiada ✓» (never both)."""
    import subprocess
    js = (ROOT / "web" / "estaticos" / "copiar_liga.js").read_text(encoding="utf-8")

    def correr(con_compartir: bool):
        prueba = f"""
const boton = {{ hidden: true, textContent: "Copiar invitación", dataset: {{ compartir: "Compartir invitación", original: "Copiar invitación",
  copiada: "Copiada ✓", titulo: "Las Canché", mensaje: "Te invito a caminar conmigo en Ahí la Llevas:" }}, closest: (q) => (q === "[data-caja]" ? caja : boton) }};
const code = {{ textContent: " https://x.test/grupos/unirse/abc " }};
const caja = {{ querySelector: (q) => (q === "[data-liga]" ? code : q === "[data-copiar]" ? boton : null) }};
const oyentes = {{}};
const compartidos = [], copiados = [];
globalThis.window = globalThis;
Object.defineProperty(globalThis, "navigator", {{ configurable: true, value: {{ clipboard: {{ writeText: (t) => {{ copiados.push(t); return Promise.resolve(); }} }} }} }});
if ({str(con_compartir).lower()}) navigator.share = (d) => {{ compartidos.push(d); return Promise.resolve(); }};
globalThis.document = {{ addEventListener: (e, f) => {{ oyentes[e] = f; }}, querySelectorAll: () => [caja] }};
""" + js + """
const etiquetas = [boton.textContent];
oyentes.click({ target: { closest: (q) => (q === "[data-copiar]" ? boton : null) } });
await new Promise((r) => setTimeout(r, 10));
etiquetas.push(boton.textContent);
console.log(JSON.stringify({ etiquetas, compartidos, copiados, oculto: boton.hidden }));
"""
        r = subprocess.run(["node", "--input-type=module"], input=prueba, capture_output=True, text=True)
        assert r.returncode == 0, r.stderr[-800:]
        return json.loads(r.stdout)

    con = correr(True)
    assert con["etiquetas"] == ["Compartir invitación", "Compartir invitación"] and con["oculto"] is False
    assert con["compartidos"] == [{"title": "Las Canché", "text": "Te invito a caminar conmigo en Ahí la Llevas: https://x.test/grupos/unirse/abc"}]
    assert con["copiados"] == []   # a short message with the link inside (some apps drop a separate `url`)
    sin = correr(False)
    assert sin["etiquetas"][-1] == "Copiada ✓" and sin["copiados"][0] == "https://x.test/grupos/unirse/abc" and sin["compartidos"] == []


def test_refused_distance_is_not_repeated_in_the_group_preview(web_ctx):
    """The «Tu grupo verá: Tú caminaste 52 km» line stays hidden after the form refused 52 km (the JS keeps it hidden until the number changes)."""
    uid, cl = listo(web_ctx)
    with web_ctx.sesiones() as db:
        g = Grupo(nombre="Las Canché", creado_por=uid)
        db.add(g)
        db.commit()
        db.add(MiembroGrupo(grupo_id=g.id, usuario_id=uid))
        db.commit()
    r = enviar(cl, dia="hoy", km="52", h="1", min="2")
    assert r.status_code == 400 and 'data-rechazado="1"' in r.text and 'style="visibility:hidden"' in r.text


def test_same_walk_twice_the_same_day_asks_once_and_never_blocks(web_ctx):
    """A walk identical (day, km, minutes) to one already logged asks «¿Guardar otra?» once; confirming saves it, a different one does not ask."""
    uid, cl = listo(web_ctx)
    assert enviar(cl, dia="hoy", km="3.2", h="0", min="40").status_code == 303
    r = enviar(cl, dia="hoy", km="3.2", h="0", min="40")
    assert r.status_code == 200 and "Ya anotaste una igual hoy. ¿Guardar otra?" in r.text and "Sí, guardar otra" in r.text
    assert len(filas(web_ctx, uid)) == 1
    firma = re.search(r'name="confirmar_igual" value="([^"]+)"', r.text).group(1)
    assert enviar(cl, dia="hoy", km="3.2", h="0", min="40", confirmar_igual=firma).status_code == 303
    assert len(filas(web_ctx, uid)) == 2
    assert enviar(cl, dia="hoy", km="3.3", h="0", min="40").status_code == 303   # not identical: no question
