"""Dances B2: km per zone, stored prizes, silent backfill, gold stamp, account deletion (web/premios.py)."""
from datetime import date, datetime

import sqlalchemy as sa

from dashboard import premios as motor
from web import cli, cuenta, premios
from web import grupos
from web.modelos import DatoGarmin, Grupo, MiembroGrupo, PasoLugar, Premio, PremioKm, Sello, Usuario, Viaje, ViajeTramo

HOY = date(2026, 12, 1)
from test_web_viaje_grupo import viajes_redondos  # noqa: E402,F401 - autouse fixture: round trips


def usuario(db, nombre="Ana"):
    u = Usuario(correo=f"{nombre.lower()}@x.com", nombre=nombre, apellido="P")
    db.add(u)
    db.flush()
    return u.id


def corre(db, uid, dia, km, n=[0]):
    n[0] += 1
    db.add(DatoGarmin(usuario_id=uid, tipo="actividad", clave=f"a{n[0]}",
                      contenido={"startTimeLocal": f"{dia}T07:00:00", "activityType": {"typeKey": "running"}, "distance": km * 1000}))


def viaje_personal(db, uid, pais, ruta, desde, **tramo):
    v = Viaje(usuario_id=uid, pais=pais, ruta=ruta, desde=desde)
    db.add(v)
    db.flush()
    t = ViajeTramo(viaje_id=v.id, ruta=ruta, usuario_id=uid, desde=desde, **tramo)
    db.add(t)
    return v, t


def grupo(db, miembros, pais, ruta, desde, unidos=None):
    """A group with a viaje on `ruta` (a group route) and one open tramo per member (from the day they joined)."""
    g = Grupo(nombre="G")
    db.add(g)
    db.flush()
    v = Viaje(grupo_id=g.id, pais=pais, ruta=ruta, desde=desde)
    db.add(v)
    db.flush()
    for uid in miembros:
        unido = (unidos or {}).get(uid, datetime(desde.year, desde.month, desde.day))
        db.add(MiembroGrupo(grupo_id=g.id, usuario_id=uid, unido=unido))
        db.add(ViajeTramo(viaje_id=v.id, ruta=ruta, usuario_id=uid, desde=unido.date()))
    db.flush()
    return g, v


def llega(db, uid, ruta, clave="p", pais="yucatan", idas=1, fecha=HOY):
    """A stamp: the person finished `ruta` (personal «p» or group «g<id>») on `fecha`."""
    db.add(Sello(usuario_id=uid, pais=pais, ruta=ruta, clave=clave, fecha=fecha, idas=idas))
    db.commit()


def km(db, uid):
    """km per zone after refreshing the receipts (what `revisar` does before reading them)."""
    premios.refrescar_recibos(db, uid)
    db.commit()
    return premios.km_por_zona(db, uid)


def test_personal_km_per_zone_keeps_old_tramos(web_ctx):
    with web_ctx.sesiones() as db:
        a = usuario(db)
        v, t = viaje_personal(db, a, "yucatan", "progreso", date(2026, 11, 1), km_fijo=35.0, cerrado=True)
        v.pais = "holanda"   # cambiar_pais: the old tramo stays
        db.add(ViajeTramo(viaje_id=v.id, ruta="keukenhof", usuario_id=a, desde=date(2026, 11, 1), descuento_km=35.0))
        corre(db, a, "2026-11-05", 35)
        corre(db, a, "2026-11-06", 12)
        db.commit()
        assert km(db, a) == {"yucatan": 35.0, "holanda": 12.0}


def test_group_km_only_since_joined_and_any_member(web_ctx):
    with web_ctx.sesiones() as db:
        ana, beto, carla = usuario(db, "Ana"), usuario(db, "Beto"), usuario(db, "Carla")
        corre(db, ana, "2026-11-03", 100)   # before Beto joined
        corre(db, ana, "2026-11-17", 30)
        corre(db, beto, "2026-11-16", 20)
        g, v = grupo(db, [ana], "yucatan", "cancun", date(2026, 11, 1))
        db.add(MiembroGrupo(grupo_id=g.id, usuario_id=beto, unido=datetime(2026, 11, 15, 10)))
        db.add(ViajeTramo(viaje_id=v.id, ruta="cancun", usuario_id=beto, desde=date(2026, 11, 15)))
        # Carla's tramo began before Beto joined and closed after: 40 fixed km, 30 of them run on Nov 2
        corre(db, carla, "2026-11-02", 30)
        corre(db, carla, "2026-11-20", 10)
        db.add(ViajeTramo(viaje_id=v.id, ruta="cancun", usuario_id=carla, desde=date(2026, 11, 1), km_fijo=40.0, cerrado=True))
        db.commit()
        assert km(db, ana)["yucatan"] == 100 + 30 + 20 + 40
        assert km(db, beto)["yucatan"] == 30 + 20 + 10   # Ana's 100 and Carla's Nov 2 run do not count
        assert km(db, carla) == {}


def test_three_groups_in_a_zone_count_three_times(web_ctx):
    with web_ctx.sesiones() as db:
        a = usuario(db)
        corre(db, a, "2026-11-05", 10)
        for _ in range(3):
            grupo(db, [a], "yucatan", "cancun", date(2026, 11, 1))
        db.commit()
        assert km(db, a) == {"yucatan": 30.0}


def test_prizes_are_kept_after_leaving_the_group(web_ctx):
    with web_ctx.sesiones() as db:
        a = usuario(db)
        premios.revisar(db, a, HOY)   # first revision: the mark
        g, _ = grupo(db, [a], "yucatan", "cancun", date(2026, 11, 1))
        llega(db, a, "cancun", clave=f"g{g.id}")
        assert [p.clave for p in premios.revisar(db, a, HOY)] == ["baile1"]
        db.execute(sa.delete(MiembroGrupo).where(MiembroGrupo.grupo_id == g.id))
        db.commit()
        assert premios.puntos_de(db, a, "yucatan") == 1   # the group stamp stays
        assert premios.revisar(db, a, HOY) == []
        assert set(premios.ganados_de(db, a, "yucatan")) == {"baile1"}


def test_leaving_a_group_keeps_its_km(web_ctx):
    with web_ctx.sesiones() as db:
        a, b = usuario(db, "Ana"), usuario(db, "Beto")
        corre(db, a, "2026-11-05", 10)
        corre(db, b, "2026-11-06", 5)
        g, _ = grupo(db, [a, b], "yucatan", "cancun", date(2026, 11, 1))
        db.commit()
        assert km(db, a) == {"yucatan": 15.0}
        grupos._salir(db, g.id, a)
        db.commit()
        assert premios.km_por_zona(db, a) == {"yucatan": 15.0}
        assert km(db, a) == {"yucatan": 15.0}   # refreshing never touches the frozen receipt
        assert km(db, b) == {"yucatan": 15.0}


def test_deleting_a_group_keeps_km_for_the_member(web_ctx):
    with web_ctx.sesiones() as db:
        a = usuario(db)
        corre(db, a, "2026-11-05", 12)
        g, _ = grupo(db, [a], "yucatan", "cancun", date(2026, 11, 1))
        db.commit()
        assert km(db, a) == {"yucatan": 12.0}
        grupos._salir(db, g.id, a)   # last member: the group and its tramos go
        db.commit()
        assert db.scalar(sa.select(sa.func.count()).select_from(ViajeTramo)) == 0
        assert premios.km_por_zona(db, a) == {"yucatan": 12.0}


def test_leaving_without_a_prior_refresh_still_freezes_the_km(web_ctx):
    with web_ctx.sesiones() as db:
        a = usuario(db)
        corre(db, a, "2026-11-05", 7)
        g, _ = grupo(db, [a], "yucatan", "cancun", date(2026, 11, 1))
        db.commit()
        assert premios.km_por_zona(db, a) == {}
        grupos._salir(db, g.id, a)
        db.commit()
        assert premios.km_por_zona(db, a) == {"yucatan": 7.0}


def test_a_deleted_activity_lowers_the_receipt_of_a_current_group(web_ctx):
    with web_ctx.sesiones() as db:
        a = usuario(db)
        corre(db, a, "2026-11-05", 10)
        corre(db, a, "2026-11-06", 5)
        grupo(db, [a], "yucatan", "cancun", date(2026, 11, 1))
        db.commit()
        assert km(db, a) == {"yucatan": 15.0}
        db.execute(sa.delete(DatoGarmin).where(DatoGarmin.usuario_id == a, DatoGarmin.clave == "a" + str(db.scalar(sa.select(sa.func.max(sa.cast(sa.func.substr(DatoGarmin.clave, 2), sa.Integer)))))))
        db.commit()
        assert km(db, a) == {"yucatan": 10.0}


def test_estrenar_runs_once_and_is_silent_without_inicio_mark(web_ctx):
    with web_ctx.sesiones() as db:
        a = usuario(db)
        llega(db, a, "progreso")
        premios.estrenar(db, [a], HOY)
        assert (a, "_", "recibos") in {(p.usuario_id, p.zona, p.clave) for p in db.scalars(sa.select(Premio))}
        assert premios.ganados_de(db, a, "yucatan")["baile1"].avisado   # no «inicio» mark before: silent
        llega(db, a, "izamal")
        premios.estrenar(db, [a], HOY)   # already done: no recount
        assert set(premios.ganados_de(db, a, "yucatan")) == {"baile1"}


def test_first_revision_is_silent_later_ones_are_not(web_ctx):
    with web_ctx.sesiones() as db:
        a = usuario(db)
        llega(db, a, "progreso")
        llega(db, a, "izamal")
        nuevos = premios.revisar(db, a, HOY)
        assert [p.clave for p in nuevos] == ["baile1", "baile2"] and all(p.avisado for p in nuevos)
        llega(db, a, "chichen")
        nuevos = premios.revisar(db, a, HOY)
        assert [p.clave for p in nuevos] == ["baile3"] and not nuevos[0].avisado and nuevos[0].fecha == HOY
        assert premios.revisar(db, a, HOY) == []
        assert premios.ganados_de(db, a, "yucatan")["baile1"].avisado


def test_a_person_with_nothing_is_marked_so_the_next_prize_is_not_silent(web_ctx):
    with web_ctx.sesiones() as db:
        a = usuario(db)
        assert premios.revisar(db, a, HOY) == []
        llega(db, a, "progreso")
        assert [(p.clave, p.avisado) for p in premios.revisar(db, a, HOY)] == [("baile1", False)]


def test_gold_when_every_destination_was_reached(web_ctx):
    with web_ctx.sesiones() as db:
        a = usuario(db)
        premios.revisar(db, a, HOY)
        destinos = sorted(motor.destinos("yucatan"))
        assert destinos[-1] == "progreso"
        for lugar in destinos[:-1]:
            db.add(PasoLugar(usuario_id=a, pais="yucatan", ruta="cancun", clave="p", lugar=lugar, fecha=HOY))
        db.commit()
        assert "oro" not in premios.ganados_de(db, a, "yucatan") and premios.revisar(db, a, HOY) == []
        # the last destination arrives through the stamp of its route
        db.add(Sello(usuario_id=a, pais="yucatan", ruta="progreso", clave="p", fecha=HOY, idas=1))
        db.commit()
        assert premios.alcanzados(db, a, "yucatan") == set(destinos)
        assert [p.clave for p in premios.revisar(db, a, HOY)] == ["baile1", "oro"]   # the stamp is also the person's first point


def test_concurrent_insert_is_tolerated(web_ctx):
    with web_ctx.sesiones() as db:
        a = usuario(db)
        assert premios._insertar(db, a, "yucatan", "baile1", HOY, False) is not None
        assert premios._insertar(db, a, "yucatan", "baile1", HOY, False) is None
        assert db.scalar(sa.select(sa.func.count()).select_from(Premio)) == 1


def test_account_download_and_deletion(web_ctx):
    with web_ctx.sesiones() as db:
        a = usuario(db)
        llega(db, a, "progreso")
        premios.revisar(db, a, HOY)
        db.add(PremioKm(usuario_id=a, tramo_id=1, zona="yucatan", grupo_id=None, km=36.0, actualizado=datetime(2026, 12, 1)))   # an old receipt, unused now
        db.commit()
        u = db.get(Usuario, a)
        assert cuenta.datos_de(db, u)["viaje.json"]["premios"] == [{"zona": "yucatan", "clave": "baile1", "fecha": "2026-12-01", "eleccion": None}]
        assert cuenta.datos_de(db, u)["viaje.json"]["premios_km"] == [{"zona": "yucatan", "grupo": False, "km": 36.0}]
        cuenta.borrar_cuenta(db, u)
        assert db.scalar(sa.select(sa.func.count()).select_from(Premio)) == 0
        assert db.scalar(sa.select(sa.func.count()).select_from(PremioKm)) == 0


def test_activity_hook_never_raises_and_revises_the_whole_group(web_ctx, monkeypatch):
    with web_ctx.sesiones() as db:
        ana, beto = usuario(db, "Ana"), usuario(db, "Beto")
        premios.revisar(db, beto, HOY)
        g, _ = grupo(db, [ana, beto], "yucatan", "cancun", date(2026, 11, 1))
        llega(db, beto, "cancun", clave=f"g{g.id}")   # the group arrived
        corre(db, ana, "2026-11-05", 4)
        db.commit()
        premios.revisar_tras_actividad(db, ana, HOY)
        assert set(premios.ganados_de(db, beto, "yucatan")) == {"baile1"}   # Ana's activity revises Beto too
        monkeypatch.setattr(premios, "revisar", lambda *a: 1 / 0)
        premios.revisar_tras_actividad(db, ana, HOY)   # logs, does not raise


def test_report_counts_only(web_ctx):
    with web_ctx.sesiones() as db:
        a = usuario(db)
        for r in ("progreso", "izamal"):
            llega(db, a, r)
        txt = premios.reporte(db)
        assert "yucatan" in txt and "personas: 1" in txt
        assert [ln.split() for ln in txt.splitlines() if ln.startswith("yucatan")] == [["yucatan", "1", "1", "0", "0", "0", "0", "0", "0", "0", "0"]]   # dances, pet, gold, then the clothes of Baja
        assert "personas: 1" in txt and "x.com" not in txt
        assert db.scalar(sa.select(sa.func.count()).select_from(Premio)) == 0
    assert callable(cli.main)


def test_group_monitos_give_a_silent_first_revision_to_members_who_never_had_one(web_ctx):
    """A member with km who saved nothing and never opened Mi monito since the launch still shows their dance in the group (silently, no notice)."""
    from web import viaje_grupo
    with web_ctx.sesiones() as db:
        ana, beto = usuario(db, "Ana"), usuario(db, "Beto")
        g, _ = grupo(db, [ana, beto], "yucatan", "cancun", date(2026, 11, 1))
        llega(db, beto, "progreso")
        bailes = {m["nombre"]: m.get("baile") for m in viaje_grupo.monitos(db, g.id, ana, HOY)}
        assert bailes == {"Ana": None, "Beto": {"zona": "yucatan", "nivel": 1}}
        assert db.scalar(sa.select(sa.func.count()).select_from(Premio).where(Premio.avisado.is_(False))) == 0   # backfill: no notices
        premios.estrenar(db, [ana, beto], HOY)   # second time: nothing to do


def test_grupos_reporte_counts_only(web_ctx):
    with web_ctx.sesiones() as db:
        ana, beto, carla = usuario(db, "Ana"), usuario(db, "Beto"), usuario(db, "Carla")
        grupo(db, [ana, beto], "yucatan", "vuelta", date(2026, 11, 1))
        grupo(db, [carla], "holanda", "vuelta_holanda", date(2026, 11, 1))
        grupo(db, [ana, beto, carla], "yucatan", "progreso", date(2026, 11, 1))
        corre(db, ana, "2026-11-05", 12.5)
        corre(db, beto, "2026-11-06", 7.5)
        db.commit()
        from web import viaje_grupo
        txt = viaje_grupo.reporte(db)
    lineas = txt.splitlines()
    assert "grupos: 3" in lineas and "  1: 1" in lineas and "  2: 1" in lineas and "  3: 1" in lineas
    assert "vuelta: 1 grupos con viaje en curso" in lineas and "  km avanzados: 20.0" in lineas
    assert "vuelta_holanda: 1 grupos con viaje en curso" in lineas and "  km avanzados: 0.0" in lineas
    assert "x.com" not in txt and "Ana" not in txt


def test_grupos_reporte_subcommand_prints_and_writes_nothing(web_ctx, capsys):
    with web_ctx.sesiones() as db:
        grupo(db, [usuario(db, "Ana")], "yucatan", "vuelta", date(2026, 11, 1))
        db.commit()
    assert cli.main(["grupos-reporte"], web_ctx.settings, web_ctx.motor) == 0
    out = capsys.readouterr().out
    assert "grupos: 1" in out and "vuelta: 1 grupos" in out and "ana" not in out.lower()


# --- R3: prizes by points -------------------------------------------------------------------------------------------------------

def test_region_points_are_distinct_routes_from_any_source_counted_once(web_ctx):
    with web_ctx.sesiones() as db:
        a = usuario(db)
        assert premios.puntos_de(db, a, "yucatan") == 0
        llega(db, a, "progreso")                      # personal
        llega(db, a, "progreso", clave="g7")          # the same route with a group: still one point
        llega(db, a, "cancun", clave="g7")            # a group route that is also a personal route id
        db.add(Sello(usuario_id=a, pais="yucatan", ruta="izamal", clave="p", fecha=HOY, idas=1, de_paso=True))   # «de paso» counts
        db.add(Sello(usuario_id=a, pais="yucatan", ruta="chichen", clave="g7", fecha=HOY, idas=0, regresos=1))   # return only: no
        db.add(Sello(usuario_id=a, pais="holanda", ruta="keukenhof", clave="p", fecha=HOY, idas=1))             # another zone
        db.commit()
        assert premios.puntos_de(db, a, "yucatan") == 3 and premios.puntos_de(db, a, "holanda") == 1
        assert premios.calificados(db, a)["yucatan"] == ["baile1", "baile2", "baile3"]
        llega(db, a, "campeche")
        assert premios.calificados(db, a)["yucatan"] == ["baile1", "baile2", "baile3", "mascota"]   # the 4th point is the pet
        assert premios.calificados(db, a)["holanda"] == ["baile1"]


def test_camino_points_are_the_zone_puntos_reached(web_ctx):
    with web_ctx.sesiones() as db:
        a = usuario(db)
        for lugar in ("salas", "grandas", "lugo"):   # «grandas» is not one of the 4 points
            db.add(PasoLugar(usuario_id=a, pais="camino_primitivo", ruta="santiago", clave="p", lugar=lugar, fecha=HOY))
        db.add(PasoLugar(usuario_id=a, pais="camino_primitivo", ruta="santiago", clave="g3", lugar="lugo", fecha=HOY))   # unique per clave, same place
        db.commit()
        assert premios.puntos_de(db, a, "camino_primitivo") == 2 and premios.calificados(db, a)["camino_primitivo"] == ["baile1", "baile2"]
        db.add_all([PasoLugar(usuario_id=a, pais="camino_primitivo", ruta="santiago", clave="g3", lugar=x, fecha=HOY) for x in ("pola_allande", "santiago")])
        db.commit()
        assert premios.puntos_de(db, a, "camino_primitivo") == 4
        assert premios.calificados(db, a)["camino_primitivo"] == ["baile1", "baile2", "baile3", "mascota"]


def test_joining_a_group_counts_its_arrival_only_if_it_comes_after(web_ctx):
    """A member who joined before the group arrived gets the point (even with 0 km); one who joined after does not."""
    from test_web_viaje_grupo import Mundo
    from web import viaje_grupo
    m = Mundo(web_ctx)
    m.elegir("progreso")   # 35 km
    with web_ctx.sesiones() as db:
        tarde = m.nuevo(db, "Tarde", unir=False)
        medio = m.nuevo(db, "Medio", unir=False)
        db.commit()
    m.corre("Ana", 21, 20.0)
    m.ver()
    with web_ctx.sesiones() as db:   # joins mid-route, through the real flow (opens his tramo)
        db.add(MiembroGrupo(grupo_id=m.gid, usuario_id=medio, unido=datetime(2026, 11, 21, 12)))
        viaje_grupo.entra(db, m.gid, medio, date(2026, 11, 21))
        db.commit()
    m.corre("Ana", 22, 16.0)
    assert m.ver().json()["estado"] == "llego"
    with web_ctx.sesiones() as db:
        db.add(MiembroGrupo(grupo_id=m.gid, usuario_id=tarde))   # joins after the arrival
        db.commit()
        assert premios.puntos_de(db, m.ids["Carla"], "yucatan") == 1   # 0 km, was there
        assert premios.puntos_de(db, m.ids["Ana"], "yucatan") == 1
        assert premios.puntos_de(db, tarde, "yucatan") == 0
        assert premios.puntos_de(db, medio, "yucatan") == 1   # joined mid-route: counts when the group arrives
        assert premios.revisar(db, m.ids["Carla"], HOY)[0].clave == "baile1"
