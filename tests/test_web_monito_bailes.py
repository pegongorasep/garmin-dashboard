"""Dances B4: `GET /api/monito` brings bailes/baile/mascota; `POST /api/monito/baile` (only won levels) and `POST /api/monito/mascota` (final: 409 on the second choice)."""
from datetime import date

import sqlalchemy as sa

from ayudas import listo
from test_web_monito import api
from test_web_viaje_hoy import token
from web import premios
from web.modelos import PasoLugar, Premio, Sello, VestuarioPuesto


def gana(ctx, uid, zona, *claves, eleccion=None):
    with ctx.sesiones() as db:
        db.add_all(Premio(usuario_id=uid, zona=zona, clave=c, fecha=date(2026, 12, 1), avisado=True, eleccion=eleccion if c == "mascota" else None) for c in claves)
        db.add(PasoLugar(usuario_id=uid, pais=zona, ruta="x", clave="p", lugar="hopelchen" if zona == "yucatan" else "x", fecha=date(2026, 12, 1)))
        db.commit()


def baile(cl, zona, nivel, csrf=True):
    return cl.post("/api/monito/baile", data={"zona": zona, "nivel": nivel, **({"csrf": token(cl)} if csrf else {})})


def mascota(cl, zona, opcion, csrf=True):
    return cl.post("/api/monito/mascota", data={"zona": zona, "opcion": opcion, **({"csrf": token(cl)} if csrf else {})})


def test_sin_premios_todo_candado_y_sin_baile_ni_mascota(web_ctx):
    uid, cl = listo(web_ctx)
    gana(web_ctx, uid, "yucatan")
    d = api(cl, "yucatan").json()
    assert [b["estado"] for b in d["bailes"]] == ["candado"] * 3 and d["baile"] is None and "mascota" not in d
    assert [b["nombre"] for b in d["bailes"]] == ["Jarana 1", "Jarana 2", "Jarana 3"]
    assert "falta" in d["bailes"][0] and d["bailes"][0]["falta"] == "Te falta 1 ruta en Yucatán"
    assert "falta" not in d["bailes"][1] and "falta" not in d["bailes"][2]   # solo el siguiente


def test_sin_eleccion_baila_el_mas_alto_ganado_y_elegir_lo_cambia(web_ctx):
    uid, cl = listo(web_ctx)
    gana(web_ctx, uid, "yucatan", "baile1", "baile2")
    d = api(cl, "yucatan").json()
    assert d["baile"] == 2 and [b["estado"] for b in d["bailes"]] == ["libre", "elegido", "candado"] and "falta" in d["bailes"][2]
    r = baile(cl, "yucatan", "1")
    assert r.status_code == 200 and r.json() == api(cl, "yucatan").json()
    assert r.json()["baile"] == 1 and [b["estado"] for b in r.json()["bailes"]] == ["elegido", "libre", "candado"]
    assert baile(cl, "yucatan", "2").json()["baile"] == 2   # cambiar se vale (upsert)
    with web_ctx.sesiones() as db:
        assert db.execute(sa.select(VestuarioPuesto.zona, VestuarioPuesto.ranura, VestuarioPuesto.cosa)).all() == [("yucatan", "baile", "baile2")]
    assert estados_vestuario_intactos(cl)


def estados_vestuario_intactos(cl):
    d = api(cl, "yucatan").json()
    return all(x["estado"] in ("candado", "puesta", "guardada") for x in d["cosas"]) and "baile" not in d["viste"]


def test_baile_no_ganado_o_raro_da_400_y_no_guarda(web_ctx):
    uid, cl = listo(web_ctx)
    gana(web_ctx, uid, "yucatan", "baile1")
    for zona, nivel in [("yucatan", "2"), ("yucatan", "3"), ("yucatan", "0"), ("yucatan", "x"), ("holanda", "1"), ("narnia", "1"), ("yucatan", "")]:
        assert baile(cl, zona, nivel).status_code == 400, (zona, nivel)
    assert baile(cl, "yucatan", "1", csrf=False).status_code == 403
    assert web_ctx.cliente().post("/api/monito/baile", data={"zona": "yucatan", "nivel": "1"}).status_code in (401, 403)
    with web_ctx.sesiones() as db:
        assert db.scalar(sa.select(sa.func.count()).select_from(VestuarioPuesto)) == 0


def test_mascota_se_elige_una_sola_vez(web_ctx):
    uid, cl = listo(web_ctx)
    gana(web_ctx, uid, "yucatan", "baile1", "mascota")
    d = api(cl, "yucatan").json()
    assert d["mascota"] == {"opciones": [{"id": "flamenco", "nombre": "Flamenco"}, {"id": "iguana", "nombre": "Iguana"}], "elegida": None}
    assert mascota(cl, "yucatan", "vaca").status_code == 409          # no es de la zona
    assert mascota(cl, "yucatan", "").status_code == 409
    assert mascota(cl, "yucatan", "iguana", csrf=False).status_code == 403
    r = mascota(cl, "yucatan", "iguana")
    assert r.status_code == 200 and r.json()["mascota"]["elegida"] == "iguana" and r.json() == api(cl, "yucatan").json()
    assert mascota(cl, "yucatan", "flamenco").status_code == 409      # definitiva
    assert mascota(cl, "yucatan", "iguana").status_code == 409
    assert api(cl, "yucatan").json()["mascota"]["elegida"] == "iguana"


def test_mascota_no_ganada_da_409_y_zona_rara_400(web_ctx):
    uid, cl = listo(web_ctx)
    gana(web_ctx, uid, "yucatan", "baile1")
    assert mascota(cl, "yucatan", "flamenco").status_code == 409
    assert mascota(cl, "narnia", "flamenco").status_code == 400
    with web_ctx.sesiones() as db:
        assert db.scalar(sa.select(sa.func.count()).select_from(Premio).where(Premio.eleccion.is_not(None))) == 0


def test_solo_la_propia_persona_y_cada_zona_la_suya(web_ctx):
    uid, cl = listo(web_ctx)
    gana(web_ctx, uid, "yucatan", "mascota")
    assert cl.post(f"/a/{uid}/api/monito/baile", data={"csrf": token(cl)}).status_code == 404
    assert cl.post(f"/a/{uid}/api/monito/mascota", data={"csrf": token(cl)}).status_code == 404
    assert "mascota" not in api(cl, "yucatan").json() or api(cl, "yucatan").json()["mascota"]["elegida"] is None
    with web_ctx.sesiones() as db:   # the silent backfill of the person's first revision exists once the screen is opened
        assert db.scalar(sa.select(sa.func.count()).select_from(Premio).where(Premio.clave == "inicio", Premio.usuario_id == uid)) == 1


def test_falta_dice_rutas_o_lugares_segun_la_zona_y_con_su_singular(web_ctx):
    uid, cl = listo(web_ctx)
    with web_ctx.sesiones() as db:   # Yucatán (region): 2 routes finished -> baile 3 needs 1 more; Camino: 1 place -> baile 2 needs 1 more
        db.add_all([Sello(usuario_id=uid, pais="yucatan", ruta=r, clave="p", fecha=date(2026, 12, 1), idas=1) for r in ("progreso", "izamal")])
        db.add(PasoLugar(usuario_id=uid, pais="camino_primitivo", ruta="santiago", clave="p", lugar="salas", fecha=date(2026, 12, 1)))
        db.add(PasoLugar(usuario_id=uid, pais="yucatan", ruta="x", clave="p", lugar="hopelchen", fecha=date(2026, 12, 1)))   # a zone shows when it has things
        db.flush()
        premios.revisar(db, uid, date(2026, 12, 1))   # opening Mi monito does not recount: the prizes are the stored ones
        db.commit()
    d = api(cl, "yucatan").json()
    assert [b["estado"] for b in d["bailes"]] == ["libre", "elegido", "candado"] and d["bailes"][2]["falta"] == "Te falta 1 ruta en Yucatán"
    d = api(cl, "camino_primitivo").json()
    assert [b["estado"] for b in d["bailes"]] == ["elegido", "candado", "candado"] and d["bailes"][1]["falta"].startswith("Te falta 1 lugar en ")


def test_falta_en_plural_cuando_los_premios_ya_ganados_van_por_delante_de_los_puntos(web_ctx):
    uid, cl = listo(web_ctx)
    gana(web_ctx, uid, "yucatan", "baile1", "baile2")   # old-rule prizes with 0 points: the count to go is from the points
    assert api(cl, "yucatan").json()["bailes"][2]["falta"] == "Te faltan 3 rutas en Yucatán"
