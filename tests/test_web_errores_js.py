"""D1: errores de JS de los teléfonos -> un renglón en el log (`web/errores_js.py`, `site/errores.js`)."""
import json
import subprocess
from pathlib import Path

import pytest

from web import errores_js

RAIZ = Path(__file__).resolve().parent.parent


@pytest.fixture(autouse=True)
def _limpio():
    errores_js._ventanas.clear()
    yield
    errores_js._ventanas.clear()


def _renglones(capsys):
    return [json.loads(x) for x in capsys.readouterr().out.splitlines() if x.startswith("{")]


def _mandar(c, cuerpo, **kw):
    return c.post("/api/error", content=cuerpo if isinstance(cuerpo, bytes) else json.dumps(cuerpo), **kw)


def test_renglon_correcto_sin_sesion(web_ctx, capsys):
    c = web_ctx.cliente()
    r = _mandar(c, {"archivo": "app.js", "linea": 120, "columna": 7, "pantalla": "hoy", "mensaje": "x is not a function"})
    assert r.status_code == 204
    (n,) = _renglones(capsys)
    t = n["tubo"]
    assert n["severity"] == "WARNING" and t["evento"] == "js" and t["usuario"] is None
    assert (t["archivo"], t["linea"], t["columna"], t["pantalla"]) == ("app.js", 120, 7, "hoy")
    assert t["version"].startswith("v") and t["mensaje"] == "x is not a function"


def test_campos_raros_se_descartan(web_ctx, capsys):
    c = web_ctx.cliente()
    _mandar(c, {"archivo": "../../etc/passwd", "linea": "12", "columna": 10 ** 9, "pantalla": "<script>", "mensaje": "ok", "extra": "yo@x.com"})
    (n,) = _renglones(capsys)
    t = n["tubo"]
    assert t["archivo"] == "otro" and t["pantalla"] == "otra"
    assert "linea" not in t and "columna" not in t and "extra" not in t


def test_mensaje_sanea_digitos_y_caracteres(web_ctx, capsys):
    c = web_ctx.cliente()
    _mandar(c, {"archivo": "app.js", "mensaje": "Falla 12345 de ñandú @ana\n#x " + "a" * 400})
    (n,) = _renglones(capsys)
    m = n["tubo"]["mensaje"]
    assert m.startswith("Falla N de and anax ") and len(m) <= 160 and not any(ch.isdigit() for ch in m)
    assert "@" not in m and "#" not in m and "\n" not in m


def test_con_sesion_pone_el_usuario(web_ctx, capsys):
    from web import auth
    from web.modelos import Usuario
    with web_ctx.sesiones() as db:
        u = Usuario(correo="ana@example.com")
        db.add(u)
        db.commit()
        token = auth.crear_sesion(db, u)
        uid = u.id
    c = web_ctx.cliente()
    c.cookies.set(auth.COOKIE_SESION, token)
    _mandar(c, {"archivo": "app.js", "mensaje": "boom"})
    (n,) = _renglones(capsys)
    assert n["tubo"]["usuario"] == uid


@pytest.mark.parametrize("cuerpo", [b"no es json", b"[1,2]", b"", b"x" * 5000, b'{"mensaje":"' + b"a" * 3000 + b'"}'])
def test_cuerpo_malo_o_grande_204_sin_renglon(web_ctx, capsys, cuerpo):
    assert _mandar(web_ctx.cliente(), cuerpo).status_code == 204
    assert _renglones(capsys) == []


def test_tope_por_minuto(web_ctx, capsys):
    c = web_ctx.cliente()
    for _ in range(errores_js.POR_MINUTO + 5):
        assert _mandar(c, {"archivo": "app.js", "mensaje": "otra vez"}).status_code == 204
    assert len(_renglones(capsys)) == errores_js.POR_MINUTO


def test_tope_se_libera_con_el_reloj():
    t = [0.0]
    for _ in range(errores_js.POR_MINUTO):
        assert errores_js.dentro_del_tope("x", lambda: t[0])
    assert not errores_js.dentro_del_tope("x", lambda: t[0])
    t[0] = 61
    assert errores_js.dentro_del_tope("x", lambda: t[0])


def test_campos_de_registro_aceptan_y_rechazan():
    from web import registro as reg
    assert reg.limpiar({"version": "v242", "archivo": "app.js", "pantalla": "otra", "linea": 3}) == \
        {"version": "v242", "archivo": "app.js", "pantalla": "otra", "linea": 3}
    assert reg.limpiar({"version": "242", "archivo": "a/b.js", "pantalla": "x", "mensaje": "<a>\n", "linea": -1}) == {}


def test_errores_js_dedupe_tope_y_origen():
    guion = """
const fs = require('fs'); const oyentes = {}; const enviados = [];
global.window = { addEventListener: (t, f) => { oyentes[t] = f; } };
global.location = { href: 'https://ahilallevas.test/#plan/3', origin: 'https://ahilallevas.test', hash: '#plan/3' };
Object.defineProperty(global, 'navigator', { value: { sendBeacon: (u, b) => { enviados.push([u, b]); return true; } }, configurable: true });
global.Blob = class { constructor(p) { this.t = p.join(''); } };
eval(fs.readFileSync('site/errores.js', 'utf8'));
const e = (f, l, m) => oyentes.error({ filename: f, lineno: l, colno: 1, message: m });
e('https://ahilallevas.test/app.js?v=abc', 5, 'a'); e('https://ahilallevas.test/app.js?v=abc', 5, 'a');   // repetido
e('https://otro.com/x.js', 1, 'b');                                                                     // ajeno
e('', 1, 'c');                                                                                          // sin archivo
for (let i = 0; i < 10; i++) e('https://ahilallevas.test/viaje.js', i, 'm' + i);
oyentes.unhandledrejection({ reason: new Error('sin pila nuestra') });
const primero = JSON.parse(enviados[0][1].t);
console.log(JSON.stringify({ n: enviados.length, url: enviados[0][0], primero }));
"""
    r = subprocess.run(["node", "-"], input=guion, capture_output=True, text=True, cwd=RAIZ, timeout=30)
    assert r.returncode == 0, r.stderr
    o = json.loads(r.stdout)
    assert o["n"] == 5 and o["url"] == "/api/error"
    assert o["primero"] == {"archivo": "app.js", "linea": 5, "columna": 1, "pantalla": "plan", "mensaje": "a"}
