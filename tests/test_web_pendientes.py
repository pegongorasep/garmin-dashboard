"""`ui.pendiente` (web/pendientes.py): the one thing waiting on Hoy, by priority; nothing when there is nothing."""
from datetime import date

from test_web_premios import HOY, grupo, usuario
from web import pendientes
from web.modelos import Premio, Usuario


def _ana(db, uid):
    return db.get(Usuario, uid)


def test_nothing_waiting_gives_none(web_ctx):
    with web_ctx.sesiones() as db:
        ana = usuario(db)
        assert pendientes.de(db, _ana(db, ana), HOY, "es", None, {"viajes": []}) is None
        assert pendientes.de(db, _ana(db, ana), HOY, "es", {"estado": "en_camino"}, None) is None


def test_pet_first_then_own_arrival_then_group_without_route(web_ctx):
    with web_ctx.sesiones() as db:
        ana = usuario(db)
        g, _ = grupo(db, [ana], "yucatan", "cancun", date(2026, 11, 1))
        sencillo = {"viajes": [{"tipo": "grupo", "grupo_id": g.id, "estado": "sin_ruta", "puede_elegir": True}]}
        u = _ana(db, ana)
        p = pendientes.de(db, u, HOY, "es", {"estado": "llego"}, sencillo)
        assert p["tipo"] == "viaje" and p["href"] == "#viaje/mio"   # arrival wins over the group
        p = pendientes.de(db, u, HOY, "es", {"estado": "en_camino"}, sencillo)
        assert p == {"tipo": "grupo", "texto": "G no tiene ruta: elige una", "href": f"#juntos/{g.id}/viaje"}
        sencillo["viajes"][0]["puede_elegir"] = False   # a member who may not choose is not nagged
        assert pendientes.de(db, u, HOY, "es", {"estado": "en_camino"}, sencillo) is None
        db.add(Premio(usuario_id=ana, zona="yucatan", clave="mascota", fecha=HOY, avisado=True))
        db.commit()
        p = pendientes.de(db, u, HOY, "es", {"estado": "llego"}, sencillo)
        assert p["tipo"] == "mascota" and p["href"] == "#monito/yucatan" and "Yucatán" in p["texto"]
        db.query(Premio).update({"eleccion": "jaguar"})
        db.commit()
        assert pendientes.de(db, u, HOY, "es", {"estado": "llego"}, sencillo)["tipo"] == "viaje"   # a chosen pet no longer waits


def test_arrival_says_the_saved_km(monkeypatch, web_ctx):
    with web_ctx.sesiones() as db:
        ana = usuario(db)
        monkeypatch.setattr(pendientes.viaje_estado, "sobrante", lambda db_, u: 21.9)
        p = pendientes.de(db, _ana(db, ana), HOY, "es", {"estado": "llego"}, None)
        assert p["texto"] == "Tienes 21.9 km guardados: elige tu siguiente viaje"
