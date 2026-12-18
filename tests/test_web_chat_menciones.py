"""M1 de menciones (docs/PLAN_MENCIONES.md): fichas `@{id}`, lectura con nombres y posiciones UTF-16, push propia que atraviesa el silencio."""
import io
import json
import zipfile

import pytest
import sqlalchemy as sa

from ayudas import csrf_de
from test_web_avisos_grupo import suscribir
from test_web_viaje_grupo import Mundo
from web import push
from web.modelos import ChatMensaje, MiembroGrupo, NotificacionApagada, Usuario, ahora


@pytest.fixture
def m(web_ctx, monkeypatch):
    mu = Mundo(web_ctx)
    mu.textos = []
    real = push.armar_payload
    monkeypatch.setattr(push, "armar_payload", lambda t, c, u, g: (mu.textos.append((t, c, u, g)), real(t, c, u, g))[1])
    for i, n in enumerate(mu.ids):
        suscribir(web_ctx, mu.ids[n], "abc"[i])
    return mu


def escribe(m, quien, texto):
    cl = m.cl[quien]
    r = cl.post(f"/api/grupos/{m.gid}/chat", data={"csrf": csrf_de(cl.get("/grupos/nuevo").text), "texto": texto})
    assert r.status_code == 200
    return r.json()


def a_quienes(m):
    return sorted(e.endpoint[-1] for e in m.ctx.push_enviados)


def guardado(m):
    with m.ctx.sesiones() as db:
        return db.scalars(sa.select(ChatMensaje.texto).order_by(ChatMensaje.id.desc())).first()


def test_ficha_valida_se_guarda_y_se_lee_con_nombre(m):
    b = m.ids["Beto"]
    j = escribe(m, "Ana", f"hola @{{{b}}} ¿corres?")
    assert guardado(m) == f"hola @{{{b}}} ¿corres?"
    assert j["texto"] == "hola @Beto ¿corres?" and j["menciones"] == [[5, 10, False]]
    r = m.cl["Beto"].get(f"/api/grupos/{m.gid}/chat").json()
    assert r["mensajes"][-1]["texto"] == "hola @Beto ¿corres?" and r["mensajes"][-1]["menciones"] == [[5, 10, True]]


def test_sin_menciones_no_manda_la_clave(m):
    assert "menciones" not in escribe(m, "Ana", "hola")


def test_ficha_de_no_miembro_o_inventada_queda_texto(m):
    with m.ctx.sesiones() as db:
        otro = Usuario(correo="z@x.com", nombre="Zeta")
        db.add(otro)
        db.commit()
        oid = otro.id
    j = escribe(m, "Ana", f"hola @{{{oid}}} y @{{99999}}")
    assert guardado(m) == f"hola @{oid} y @99999" and "menciones" not in j
    assert a_quienes(m) == ["b", "c"]   # solo el aviso normal de chat


def test_mas_de_diez_las_de_mas_son_texto(m):
    ids = [m.ids["Beto"], m.ids["Carla"]]
    with m.ctx.sesiones() as db:
        for i in range(10):
            db.add(MiembroGrupo(grupo_id=m.gid, usuario_id=db.scalar(sa.select(Usuario.id).where(Usuario.correo == f"x{i}@x.com")) or _nuevo(db, i), rol="miembro"))
        db.commit()
        extra = list(db.scalars(sa.select(MiembroGrupo.usuario_id).where(MiembroGrupo.grupo_id == m.gid, MiembroGrupo.usuario_id.notin_([m.ids["Ana"], *ids]))))
    todos = [*ids, *extra]   # 12 distintos
    texto = " ".join(f"@{{{i}}}" for i in todos)
    escribe(m, "Ana", texto)
    g = guardado(m)
    assert g.count("@{") == 10 and g.endswith(f"@{todos[-1]}")


def _nuevo(db, i):
    u = Usuario(correo=f"x{i}@x.com", nombre=f"Extra{i}")
    db.add(u)
    db.flush()
    return u.id


def test_tope_cuenta_el_texto_con_fichas(m):
    b = m.ids["Beto"]
    cl = m.cl["Ana"]
    ficha = f"@{{{b}}}"
    r = cl.post(f"/api/grupos/{m.gid}/chat", data={"csrf": csrf_de(cl.get("/grupos/nuevo").text), "texto": ficha + "x" * (500 - len(ficha) + 1)})
    assert r.status_code == 400


def test_silenciado_recibe_la_mencion_y_una_sola_push(m):
    b, c = m.ids["Beto"], m.ids["Carla"]
    with m.ctx.sesiones() as db:
        db.execute(sa.update(MiembroGrupo).where(MiembroGrupo.usuario_id.in_([b, c])).values(chat_silenciado=True))
        db.commit()
    j = escribe(m, "Ana", f"@{{{b}}} ven")
    assert a_quienes(m) == ["b"]   # Beto, silenciado, sí; Carla, silenciada, no
    t = m.textos[-1]
    assert t[1] == "Ana te mencionó en Los Fieras: @Beto ven" and "{" not in t[1]
    assert t[3] == f"mencion-{m.gid}-{j['id']}" and t[2] == f"/#juntos/{m.gid}/chat"
    assert {e.cabeceras["Urgency"] for e in m.ctx.push_enviados} == {"high"}


def test_mencionado_no_recibe_ademas_el_de_chat(m):
    j = escribe(m, "Ana", f"@{{{m.ids['Beto']}}} ven")
    assert a_quienes(m) == ["b", "c"]   # una por persona
    assert sorted(t[3] for t in m.textos) == sorted([f"chat-{m.gid}", f"mencion-{m.gid}-{j['id']}"])


def test_mencion_apagada_recibe_el_de_chat(m):
    b = m.ids["Beto"]
    with m.ctx.sesiones() as db:
        db.add(NotificacionApagada(usuario_id=b, tipo="mencion"))
        db.commit()
    escribe(m, "Ana", f"@{{{b}}} ven")
    assert a_quienes(m) == ["b", "c"] and {t[3] for t in m.textos} == {f"chat-{m.gid}"}


def test_mencion_apagada_y_silenciado_no_recibe_nada(m):
    b = m.ids["Beto"]
    with m.ctx.sesiones() as db:
        db.add(NotificacionApagada(usuario_id=b, tipo="mencion"))
        db.execute(sa.update(MiembroGrupo).where(MiembroGrupo.usuario_id == b).values(chat_silenciado=True))
        db.commit()
    escribe(m, "Ana", f"@{{{b}}} ven")
    assert a_quienes(m) == ["c"]


def test_chat_abierto_no_la_recibe(m):
    b = m.ids["Beto"]
    m.cl["Beto"].get(f"/api/grupos/{m.gid}/chat")
    escribe(m, "Ana", f"@{{{b}}} ven")
    assert a_quienes(m) == ["c"]


def test_cuenta_borrada_es_alguien(m):
    b = m.ids["Beto"]
    escribe(m, "Ana", f"hola @{{{b}}}")
    with m.ctx.sesiones() as db:
        db.get(Usuario, b).borrado = ahora()
        db.commit()
    j = m.cl["Ana"].get(f"/api/grupos/{m.gid}/chat").json()["mensajes"][-1]
    assert j["texto"] == "hola @alguien" and j["menciones"] == [[5, 13, False]]


def test_posiciones_utf16_con_emoji(m):
    b = m.ids["Beto"]
    j = escribe(m, "Ana", f"😀😀 @{{{b}}} ok")
    assert j["texto"] == "😀😀 @Beto ok"
    ini, fin, _ = j["menciones"][0]
    utf16 = j["texto"].encode("utf-16-le")
    assert utf16[ini * 2:fin * 2].decode("utf-16-le") == "@Beto" and ini == 5


def test_get_trae_miembros_sin_uno_mismo(m):
    r = m.cl["Ana"].get(f"/api/grupos/{m.gid}/chat").json()
    assert [x["nombre"] for x in r["miembros"]] == ["Beto", "Carla"] and set(r["miembros"][0]) == {"id", "nombre", "foto"}


def test_ultimos_trae_menciones(m):
    from web import chat
    escribe(m, "Ana", f"@{{{m.ids['Beto']}}} hola")
    with m.ctx.sesiones() as db:
        class R:
            class state:
                idioma = "es"
        out = chat.ultimos(db, R, db.get(Usuario, m.ids["Beto"]), [m.gid])
    assert out[m.gid][-1]["texto"] == "@Beto hola" and out[m.gid][-1]["menciones"] == [[0, 5, True]]


def test_descarga_sin_fichas(m):
    b = m.ids["Beto"]
    escribe(m, "Ana", f"hola @{{{b}}}")
    z = zipfile.ZipFile(io.BytesIO(m.cl["Ana"].get("/privacidad/mis-datos/descargar").content))
    chat = json.loads(z.read("chat.json"))
    assert chat["mensajes"][-1]["texto"] == "hola @Beto" and "@{" not in z.read("chat.json").decode()
