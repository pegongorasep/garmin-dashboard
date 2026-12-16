"""U1: guardar el uso (`web/uso.py`, `site/uso.js`, toque de notificación en `site/sw.js`)."""
import json
import subprocess
from datetime import date, timedelta
from pathlib import Path

import pytest
import sqlalchemy as sa

from ayudas import listo, sesion_grupos
from web import cuenta, uso
from web.modelos import UsoDiario, Usuario

RAIZ = Path(__file__).resolve().parent.parent


@pytest.fixture(autouse=True)
def _limpio():
    uso._ventanas.clear()
    uso._limpiado.clear()
    yield
    uso._ventanas.clear()
    uso._limpiado.clear()


def _filas(web_ctx):
    db = web_ctx.sesiones()
    try:
        return {(f.evento): f.veces for f in db.scalars(sa.select(UsoDiario))}
    finally:
        db.close()


def _entrar(web_ctx):
    return sesion_grupos(web_ctx, "a@x.com")


def _mandar(c, cuerpo):
    return c.post("/api/uso", content=cuerpo if isinstance(cuerpo, bytes) else json.dumps(cuerpo))


def test_evento_valido():
    for e in ("abrir", "app", "p:hoy", "p:chat", "p:pasaporte", "push:chat", "push:prueba", "push:domingo"):
        assert uso.evento_valido(e), e
    for e in ("", "p:", "p:otra", "push:x", "abrir ", "ABRIR", "p:hoy\n", None, 3, "p:hoy;drop"):
        assert not uso.evento_valido(e), e


def test_evento_valido_suma_y_se_acumula(web_ctx):
    c = _entrar(web_ctx)
    assert _mandar(c, {"e": "abrir"}).status_code == 204
    _mandar(c, {"e": "abrir"})
    _mandar(c, {"e": "app"})
    _mandar(c, {"e": "p:plan"})
    _mandar(c, {"e": "push:chat"})
    assert _filas(web_ctx) == {"abrir": 2, "app": 1, "p:plan": 1, "push:chat": 1}


def test_invalido_se_ignora(web_ctx):
    c = _entrar(web_ctx)
    for cuerpo in ({"e": "p:secreto"}, {"e": 5}, {"x": "abrir"}, [1], b"no es json", b""):
        assert _mandar(c, cuerpo).status_code == 204
    assert _filas(web_ctx) == {}


def test_sin_sesion_no_guarda(web_ctx):
    assert _mandar(web_ctx.cliente(), {"e": "abrir"}).status_code == 204
    assert _filas(web_ctx) == {}


def test_cuerpo_grande(web_ctx):
    c = _entrar(web_ctx)
    assert _mandar(c, json.dumps({"e": "abrir", "relleno": "x" * 1000}).encode()).status_code == 204
    assert _filas(web_ctx) == {}


def test_tope_por_persona(web_ctx):
    c = _entrar(web_ctx)
    for _ in range(uso.POR_MINUTO + 10):
        _mandar(c, {"e": "abrir"})
    assert _filas(web_ctx)["abrir"] == uso.POR_MINUTO
    t = [0.0]
    for _ in range(uso.POR_MINUTO):
        assert uso.dentro_del_tope(-1, lambda: t[0])
    assert not uso.dentro_del_tope(-1, lambda: t[0])
    t[0] = 61.0
    assert uso.dentro_del_tope(-1, lambda: t[0])


def test_push_lleva_tipo():
    from web import push
    p = push.con_tipo(push.armar_payload("t", "c", "/", "tag"), "chat")
    assert json.loads(p)["tipo"] == "chat"
    assert len(push.con_tipo(b"no json", "chat")) == len(b"no json")
    sw = (RAIZ / "site/sw.js").read_text()
    assert '"/api/uso"' in sw and 'keepalive: true' in sw and '"push:" + tipo' in sw


def test_limpieza_de_90_dias(web_ctx):
    c = _entrar(web_ctx)
    db = web_ctx.sesiones()
    uid = db.scalar(sa.select(Usuario.id))
    viejo = date.today() - timedelta(days=uso.DIAS_GUARDADO + 5)
    db.add(UsoDiario(usuario_id=uid, dia=viejo, evento="abrir", veces=3))
    db.commit()
    db.close()
    _mandar(c, {"e": "abrir"})
    db = web_ctx.sesiones()
    try:
        assert db.scalar(sa.select(sa.func.count()).select_from(UsoDiario).where(UsoDiario.dia == viejo)) == 0
        assert db.scalar(sa.select(sa.func.count()).select_from(UsoDiario)) == 1
    finally:
        db.close()


def test_aprende_y_ajustes_cuentan_en_el_servidor(web_ctx):
    _, c = listo(web_ctx)
    c.get("/aprende")
    c.get("/ajustes")
    f = _filas(web_ctx)
    assert f.get("p:aprende") == 1 and f.get("p:ajustes") == 1


def test_cuenta_borrada_y_descarga(web_ctx):
    c = _entrar(web_ctx)
    _mandar(c, {"e": "abrir"})
    db = web_ctx.sesiones()
    try:
        u = db.scalar(sa.select(Usuario))
        (fila,) = cuenta.datos_de(db, u)["uso.json"]
        assert fila["evento"] == "abrir" and fila["veces"] == 1 and set(fila) == {"dia", "evento", "veces"}
        cuenta.borrar_cuenta(db, u)
        assert db.scalar(sa.select(sa.func.count()).select_from(UsoDiario)) == 0
    finally:
        db.close()


def test_uso_js_en_node():
    guion = (RAIZ / "site/uso.js").read_text()
    prueba = """
const enviados = [];
globalThis.window = globalThis; globalThis.location = { hash: "#progreso/viaje" };
Object.defineProperty(globalThis, "navigator", { value: { sendBeacon: (u, b) => { enviados.push([u, b]); return true; }, standalone: true }, configurable: true });
globalThis.Blob = class { constructor(p) { this.t = p.join(""); } };
const oyentes = {}; globalThis.addEventListener = (n, f) => { oyentes[n] = f; };
globalThis.matchMedia = () => ({ matches: false });
eval(process.argv[1]);
oyentes.hashchange(); oyentes.hashchange(); window.usoPantalla("chat"); window.usoPantalla("chat");
location.hash = "#juntos/3"; oyentes.hashchange();
console.log(JSON.stringify(enviados.map((x) => JSON.parse(x[1].t).e)));
delete navigator.sendBeacon; location.hash = "#plan"; oyentes.hashchange(); console.log("ok");
"""
    r = subprocess.run(["node", "-e", prueba, guion], capture_output=True, text=True)
    assert r.returncode == 0, r.stderr
    lineas = r.stdout.split("\n")
    assert json.loads(lineas[0]) == ["abrir", "app", "p:viaje", "p:chat", "p:grupo"]
    assert lineas[1] == "ok"


def test_uso_js_vuelve_a_contar_tras_30_minutos_oculta():
    guion = (RAIZ / "site/uso.js").read_text()
    prueba = """
const enviados = [];
globalThis.window = globalThis; globalThis.location = { hash: "#plan" };
Object.defineProperty(globalThis, "navigator", { value: { sendBeacon: (u, b) => { enviados.push(JSON.parse(b.t).e); return true; }, standalone: true }, configurable: true });
globalThis.Blob = class { constructor(p) { this.t = p.join(""); } };
const oyentes = {}; globalThis.addEventListener = (n, f) => { oyentes[n] = f; };
globalThis.document = { visibilityState: "visible", addEventListener: (n, f) => { oyentes[n] = f; } };
globalThis.matchMedia = () => ({ matches: false });
let t = 1000000; Date.now = () => t;
eval(process.argv[1]);
oyentes.hashchange();
const cambiar = (v, min) => { t += min * 60000; document.visibilityState = v; oyentes.visibilitychange(); };
cambiar("hidden", 0); cambiar("visible", 10);   // 10 min: nada
const a = enviados.length;
cambiar("hidden", 0); cambiar("visible", 31);   // 31 min: abrir, app y la pantalla otra vez
console.log(JSON.stringify([a, enviados.slice(a)]));
"""
    r = subprocess.run(["node", "-e", prueba, guion], capture_output=True, text=True)
    assert r.returncode == 0, r.stderr
    antes, nuevos = json.loads(r.stdout)
    assert antes == 3 and nuevos == ["abrir", "app", "p:plan"]
