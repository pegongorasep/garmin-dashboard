"""F4 del chat: la push «chat» (quién la recibe, texto, tope por minuto, idioma). Sin red: `ctx.push_enviados`."""
from datetime import timedelta

import pytest
import sqlalchemy as sa

from ayudas import csrf_de
from test_web_avisos_grupo import suscribir
from test_web_viaje_grupo import Mundo
from web import avisos, push
from web.modelos import ChatLeido, MiembroGrupo, NotificacionApagada, Usuario, ahora


@pytest.fixture
def m(web_ctx, monkeypatch):
    mu = Mundo(web_ctx)
    mu.textos = []
    real = push.armar_payload
    monkeypatch.setattr(push, "armar_payload", lambda t, c, u, g: (mu.textos.append((t, c, u, g)), real(t, c, u, g))[1])
    for i, n in enumerate(mu.ids):
        suscribir(web_ctx, mu.ids[n], "abc"[i])
    return mu


def escribe(m, quien, texto="hola"):
    cl = m.cl[quien]
    r = cl.post(f"/api/grupos/{m.gid}/chat", data={"csrf": csrf_de(cl.get("/grupos/nuevo").text), "texto": texto})
    assert r.status_code == 200
    return r


def a_quienes(m):
    return sorted(e.endpoint[-1] for e in m.ctx.push_enviados)


def test_avisa_a_los_demas_con_texto_url_y_tag(m):
    escribe(m, "Ana", "¿Salimos mañana?")
    assert a_quienes(m) == ["b", "c"]   # no a Ana
    t = m.textos[-1]
    assert t[0] == "Ahí la Llevas" and t[1] == "Ana en Los Fieras: ¿Salimos mañana?"
    assert t[2] == f"/#juntos/{m.gid}/chat" and t[3] == f"chat-{m.gid}"


def test_texto_recortado(m):
    escribe(m, "Ana", "palabra " * 40)
    cuerpo = m.textos[-1][1]
    assert cuerpo.startswith("Ana en Los Fieras: palabra ") and cuerpo.endswith("…")
    assert len(cuerpo) == len("Ana en Los Fieras: ") + avisos.CHAT_TEXTO


def test_no_a_silenciado_presente_ni_apagado(m):
    with m.ctx.sesiones() as db:
        db.execute(sa.update(MiembroGrupo).where(MiembroGrupo.usuario_id == m.ids["Beto"]).values(chat_silenciado=True))
        db.add(ChatLeido(grupo_id=m.gid, usuario_id=m.ids["Carla"], visto=ahora() - timedelta(seconds=10)))
        db.commit()
    escribe(m, "Ana")
    assert a_quienes(m) == []
    with m.ctx.sesiones() as db:   # con el chat abierto hace más de 30 s sí llega; y con el tipo apagado no
        db.execute(sa.update(ChatLeido).values(visto=ahora() - timedelta(seconds=40)))
        db.commit()
    escribe(m, "Ana")
    assert a_quienes(m) == ["c"]
    m.ctx.push_enviados.clear()
    with m.ctx.sesiones() as db:
        db.add(NotificacionApagada(usuario_id=m.ids["Carla"], tipo="chat"))
        db.commit()
    escribe(m, "Ana")
    assert a_quienes(m) == []


def test_no_con_notificaciones_apagadas_y_pausado_si_recibe(m):
    with m.ctx.sesiones() as db:
        db.get(Usuario, m.ids["Beto"]).notificaciones = False
        db.execute(sa.update(MiembroGrupo).where(MiembroGrupo.usuario_id == m.ids["Carla"]).values(pausado=True))
        db.commit()
    escribe(m, "Ana")
    assert a_quienes(m) == ["c"]


def test_cada_mensaje_manda_su_push_urgente(m):
    escribe(m, "Ana", "uno")
    escribe(m, "Ana", "dos")
    escribe(m, "Beto", "tres")
    assert a_quienes(m) == ["a", "b", "b", "c", "c", "c"]   # sin tope por minuto
    assert {e.cabeceras["Urgency"] for e in m.ctx.push_enviados} == {"high"}
    assert {e.cabeceras["TTL"] for e in m.ctx.push_enviados} == {str(push.TTL_URGENTE_S)}


def test_lo_demas_sigue_normal(m):
    with m.ctx.sesiones() as db:
        push.notificar(db, m.ctx.settings, db.get(Usuario, m.ids["Ana"]), "prueba", lambda i: ("t", "c"), "/", "x", mandar=m.ctx.app.state.mandar_push)
    assert m.ctx.push_enviados[-1].cabeceras["Urgency"] == "normal"
    assert m.ctx.push_enviados[-1].cabeceras["TTL"] == str(push.TTL_S)


def test_fuera_quita_la_presencia_y_vuelve_a_avisar(m):
    cl = m.cl["Carla"]
    cl.get(f"/api/grupos/{m.gid}/chat")   # el sondeo: presencia
    escribe(m, "Ana", "uno")
    assert a_quienes(m) == ["b"]   # Carla lo tiene abierto
    m.ctx.push_enviados.clear()
    r = cl.post(f"/api/grupos/{m.gid}/chat/leido", data={"csrf": csrf_de(cl.get("/grupos/nuevo").text), "fuera": "1"})
    assert r.status_code == 200
    with m.ctx.sesiones() as db:
        assert db.scalar(sa.select(ChatLeido.visto).where(ChatLeido.usuario_id == m.ids["Carla"])) is None
    escribe(m, "Ana", "dos")
    assert a_quienes(m) == ["b", "c"]
    cl.get(f"/api/grupos/{m.gid}/chat?despues=0")   # vuelve: la primera pregunta escribe `visto` de inmediato
    with m.ctx.sesiones() as db:
        assert db.scalar(sa.select(ChatLeido.visto).where(ChatLeido.usuario_id == m.ids["Carla"])) is not None


def test_previa_no_toca_visto(m):
    m.cl["Carla"].get(f"/api/grupos/{m.gid}/chat?previa=1")
    with m.ctx.sesiones() as db:
        assert db.scalar(sa.select(ChatLeido.visto).where(ChatLeido.usuario_id == m.ids["Carla"])) is None


def test_en_ingles_y_modo_sencillo(m):
    with m.ctx.sesiones() as db:
        db.get(Usuario, m.ids["Carla"]).idioma = "en"
        db.get(Usuario, m.ids["Beto"]).uso = "sencillo"
        db.commit()
    escribe(m, "Ana", "hi")
    assert sorted((t[1], t[2]) for t in m.textos) == [("Ana en Los Fieras: hi", f"/#juntos/{m.gid}/chat"),
                                                     ("Ana in Los Fieras: hi", f"/#juntos/{m.gid}/chat")]   # sencillo también abre el chat


def test_si_el_push_truena_el_mensaje_se_guarda(m, monkeypatch):
    def truena(*a, **k):
        raise RuntimeError("x")
    monkeypatch.setattr(push, "notificar_varios", truena)
    assert escribe(m, "Ana", "sigo").json()["texto"] == "sigo"
