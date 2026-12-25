"""Sim6 B3: a pet won through a group trip where the member put in 0 km is neither announced in the chat nor offered as a pending notice."""
from test_web_avisos_grupo import camina, m  # noqa: F401 - the fixture
from test_web_viaje_grupo import viajes_redondos  # noqa: F401 - autouse fixture: round trips
from datetime import date

import sqlalchemy as sa

from web import chat, pendientes, premios
from web.modelos import ChatMensaje, MiembroGrupo, Premio

MUDOS = ({("yucatan", "mascota")}, set())


def _gana_mascota(m, quien):  # noqa: F811
    with m.ctx.sesiones() as db:
        db.add(Premio(usuario_id=m.ids[quien], zona="yucatan", clave="mascota", fecha=date(2027, 1, 21), avisado=False))
        db.commit()


def _lineas(m):  # noqa: F811
    with m.ctx.sesiones() as db:
        return db.scalars(sa.select(ChatMensaje).where(ChatMensaje.tipo == "auto")).all()


def test_silenced_pet_is_not_announced_in_the_chat(m, monkeypatch):  # noqa: F811
    _gana_mascota(m, "Carla")
    monkeypatch.setattr(premios, "silenciados", lambda db, uid: MUDOS)
    with m.ctx.sesiones() as db:
        premios.avisar(db, m.ids["Carla"])
        assert not [x for x in _lineas(m) if (x.dato or {}).get("clave") == "mascota"]
        assert db.scalars(sa.select(Premio.avisado).where(Premio.usuario_id == m.ids["Carla"], Premio.clave == "mascota")).one() is True


def test_old_pet_line_of_a_silenced_member_is_hidden_on_render(m, monkeypatch):  # noqa: F811
    _gana_mascota(m, "Carla")
    with m.ctx.sesiones() as db:
        gid = db.scalar(sa.select(MiembroGrupo.grupo_id).where(MiembroGrupo.usuario_id == m.ids["Carla"]))
        monkeypatch.setattr(premios, "origenes_de_premios", lambda db, uid: {("yucatan", "mascota"): f"g{gid}"})   # earned through that group
        premios.avisar(db, m.ids["Carla"])   # unsilenced: the line is written (a line from before this rule)
        filas = [x for x in _lineas(m) if (x.dato or {}).get("clave") == "mascota"]
        assert filas
        monkeypatch.setattr(premios, "silenciados", lambda db, uid: MUDOS)
        salida = chat.juntar_bailes(db, filas[0].grupo_id, filas, "es")
        assert salida.get(filas[0].id, "visible") is None


def test_pending_pet_notice_skips_a_silenced_pet(m):  # noqa: F811
    _gana_mascota(m, "Carla")
    with m.ctx.sesiones() as db:
        usuario = db.get(chat.Usuario, m.ids["Carla"])
        hoy = date(2027, 1, 22)
        assert pendientes.de(db, usuario, hoy, "es", None, None)["tipo"] == "mascota"
        assert pendientes.de(db, usuario, hoy, "es", None, None, mudos=MUDOS[0]) is None


def test_group_page_heading_line_uses_miles_for_a_miles_reader(m):  # noqa: F811
    from web.modelos import Usuario
    assert m.elegir("progreso").status_code in (200, 303)
    with m.ctx.sesiones() as db:
        u = db.get(Usuario, m.ids["Ana"])
        u.unidades, u.idioma = "mi", "en"
        db.commit()
    m.cl["Ana"].cookies.set("idioma", "en")
    html = m.cl["Ana"].get(f"/grupos/{m.gid}").text
    rumbo = html.split("Heading to", 1)[1].split("</a>", 1)[0]
    assert " km" not in rumbo and " mi" in rumbo
