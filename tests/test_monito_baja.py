"""B4 (docs/PLAN_VIAJES_EN_ORDEN.md): Baja California in «Mi monito» and in the package of the native app (`GET /api/app/monito`), only for who has the switch on."""
from datetime import date, timedelta

import sqlalchemy as sa

import viaje as datos_viaje
from dashboard import premios as motor
from viaje import orden
from web import premios, viajes_en_orden
from web.modelos import Sello
from ayudas import csrf_de, listo

ZONA = "baja_california"
ETAPAS = orden.stage_ids(ZONA)
HOY = date(2026, 11, 25)


def ganar(web_ctx, uid, n, encendido=True):
    """n distinct Baja stamps for the person and the prizes they give."""
    with web_ctx.sesiones() as db:
        viajes_en_orden.poner(db, "persona", uid, encendido)
        premios.revisar(db, uid, HOY - timedelta(days=9))   # the silent first revision
        for k, sid in enumerate(ETAPAS[:n]):
            db.add(Sello(usuario_id=uid, pais=ZONA, ruta=sid, clave="p", fecha=HOY - timedelta(days=5 - k), idas=1, ultima=HOY - timedelta(days=5 - k)))
        db.flush()
        premios.revisar(db, uid, HOY)
        db.commit()


def test_mi_monito_by_number_of_stamps(web_ctx):
    uid, cl = listo(web_ctx)
    ganar(web_ctx, uid, 4)
    r = cl.get("/api/monito?zona=" + ZONA).json()
    assert r["zona"] == ZONA and [z["id"] for z in r["zonas"]] == [ZONA]
    estados = {c["id"]: c["estado"] for c in r["cosas"]}
    assert estados == {"paliacate_baja": "puesta", "botas_vaqueras": "puesta", "cinto_hebilla": "candado", "chaleco_vaquero": "candado", "sombrero_vaquero": "candado"}
    assert [c["gana"] for c in r["cosas"] if c["estado"] == "candado"] == ["Se gana con 6 sellos", "Se gana con 8 sellos", "Se gana con 9 sellos"]
    assert [b["estado"] for b in r["bailes"]] == ["libre", "libre", "candado"] or [b["estado"] for b in r["bailes"]] == ["libre", "elegido", "candado"]
    assert r["bailes"][2]["falta"] == "Te falta 1 etapa en Baja California"
    assert "mascota" not in r


def test_mi_monito_pet_and_choice(web_ctx):
    uid, cl = listo(web_ctx)
    ganar(web_ctx, uid, 7)
    r = cl.get("/api/monito?zona=" + ZONA).json()
    assert [o["id"] for o in r["mascota"]["opciones"]] == ["correcaminos", "zorrito"]
    csrf = csrf_de(cl.get("/ajustes").text)
    assert cl.post("/api/monito/mascota", data={"csrf": csrf, "zona": ZONA, "opcion": "zorrito"}).json()["mascota"]["elegida"] == "zorrito"
    assert cl.post("/api/monito/mascota", data={"csrf": csrf, "zona": ZONA, "opcion": "correcaminos"}).status_code == 409   # forever
    assert cl.post("/api/monito/baile", data={"csrf": csrf, "zona": ZONA, "nivel": "2"}).json()["baile"] == 2
    assert cl.post("/api/monito/baile", data={"csrf": csrf, "zona": ZONA, "nivel": "3"}).json()["baile"] == 3


def test_mi_monito_put_and_take_off_a_piece(web_ctx):
    uid, cl = listo(web_ctx)
    ganar(web_ctx, uid, 2)
    csrf = csrf_de(cl.get("/ajustes").text)
    r = cl.post("/api/monito/poner", data={"csrf": csrf, "zona": ZONA, "ranura": "cuello", "cosa": ""}).json()
    assert r["viste"] == [] and {c["id"]: c["estado"] for c in r["cosas"]}["paliacate_baja"] == "guardada"
    assert cl.post("/api/monito/poner", data={"csrf": csrf, "zona": ZONA, "ranura": "pies", "cosa": "botas_vaqueras"}).status_code == 400   # not won yet


def test_switch_off_nothing_of_baja(web_ctx):
    uid, cl = listo(web_ctx)
    ganar(web_ctx, uid, 5, encendido=False)
    r = cl.get("/api/monito").json()
    assert r["zonas"] == [] and r["zona"] is None
    paquete = cl.get("/api/app/monito?bajar=1").json()
    assert [z["id"] for z in paquete["zonas"]] == []
    with web_ctx.sesiones() as db:   # what was won is kept
        assert {"baile1", "paliacate", "baile2", "botas", "baile3"} <= set(premios.ganados_de(db, uid, ZONA))


def test_native_app_package_only_pieces_it_can_draw(web_ctx):
    uid, cl = listo(web_ctx)
    ganar(web_ctx, uid, 9)
    p = cl.get("/api/app/monito?bajar=1").json()
    assert [z["id"] for z in p["zonas"]] == [ZONA]
    viste = p["zonas"][0]["viste"]
    assert sorted(viste) == sorted(motor.COSA_DE_ROPA[ZONA].values())
    catalogo = p["archivos"]["vestuario.js"]
    assert all(f"    {c}: " in catalogo for c in viste)   # every piece sent is drawn by the very vestuario.js the package carries
    assert p["zona_inicial"] == ZONA


def test_package_drops_a_piece_the_catalogue_does_not_draw(web_ctx, monkeypatch):
    from web import app_monito
    uid, cl = listo(web_ctx)
    ganar(web_ctx, uid, 9)
    monkeypatch.setattr(app_monito, "_dibujadas", lambda: {"paliacate_baja", "botas_vaqueras"})
    assert sorted(cl.get("/api/app/monito?bajar=1").json()["zonas"][0]["viste"]) == ["botas_vaqueras", "paliacate_baja"]


def test_the_package_catalogue_draws_every_piece_of_every_zone():
    from web import app_monito
    todas = {c for z in (*datos_viaje.PAISES, ZONA) for c in datos_viaje.vestuario(z)["cosas"]}
    assert todas <= app_monito._dibujadas()
