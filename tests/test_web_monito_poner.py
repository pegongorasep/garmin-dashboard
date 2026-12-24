"""Vestuario V5: `POST /api/monito/poner` (elegir qué llevas puesto): CSRF, solo la propia persona, validaciones, upsert con `ultima`,
elección vencida por una cosa más nueva, `viste` en todos lados y descarga/borrado de cuenta."""
from datetime import date

import sqlalchemy as sa

from web import cuenta, vestuario
from web.modelos import PasoLugar, Usuario, VestuarioPuesto
from ayudas import listo
from test_web_monito import api, pasos, sentencias
from test_web_viaje_hoy import garmin, token, viaje

D = date


def poner(cl, zona, ranura, cosa="", csrf=True):
    datos = {"zona": zona, "ranura": ranura, "cosa": cosa}
    if csrf:
        datos["csrf"] = token(cl)
    return cl.post("/api/monito/poner", data=datos)


def filas(ctx):
    with ctx.sesiones() as db:
        return [(f.zona, f.ranura, f.cosa, f.ultima) for f in db.scalars(sa.select(VestuarioPuesto).order_by(VestuarioPuesto.id))]


def estados(d):
    return {x["id"]: x["estado"] for x in d["cosas"]}


def test_csrf_sesion_y_solo_la_propia_persona(web_ctx):
    uid, cl = listo(web_ctx)
    pasos(web_ctx, uid, "yucatan", ["hopelchen", "tulum"])
    assert poner(cl, "yucatan", "cabeza", "jipi", csrf=False).status_code == 403
    assert web_ctx.cliente().post("/api/monito/poner", data={"zona": "yucatan", "ranura": "cabeza", "cosa": "jipi"}).status_code in (401, 403)
    assert cl.post(f"/a/{uid}/api/monito/poner", data={"csrf": token(cl)}).status_code == 404
    assert filas(web_ctx) == []


def test_validaciones_400(web_ctx):
    uid, cl = listo(web_ctx)
    pasos(web_ctx, uid, "camino_primitivo", ["grado", "salas"])   # bastón (mano) y su cinta roja (mejora)
    pasos(web_ctx, uid, "yucatan", ["hopelchen"])
    for zona, ranura, cosa in [("narnia", "mano", "baston"), ("camino_primitivo", "ojos", "baston"),
                               ("camino_primitivo", "mano", "mochila"),       # otra ranura / no ganada
                               ("camino_primitivo", "mano", "cinta_roja"),    # una mejora no se elige
                               ("camino_primitivo", "espalda", ""),           # nada ganado en esa ranura: nada que quitar
                               ("yucatan", "cabeza", "sombrero_playa"),       # existe pero no se ha ganado
                               ("yucatan", "mano", "baston")]:                # de otra zona
        assert poner(cl, zona, ranura, cosa).status_code == 400, (zona, ranura, cosa)
    assert filas(web_ctx) == []


def test_poner_quitar_upsert_y_respuesta_igual_a_la_del_get(web_ctx):
    uid, cl = listo(web_ctx)
    pasos(web_ctx, uid, "yucatan", ["hopelchen", "tulum"])   # jipi y sombrero_playa (cabeza): el sombrero es el más nuevo
    assert estados(api(cl).json())["jipi"] == "guardada"
    r = poner(cl, "yucatan", "cabeza", "jipi")
    assert r.status_code == 200 and r.json() == api(cl, "yucatan").json()
    d = r.json()
    assert d["viste"] == ["jipi"] and estados(d)["jipi"] == "puesta" and estados(d)["sombrero_playa"] == "guardada"
    assert "jipi" in d["lleva"].lower()
    assert filas(web_ctx) == [("yucatan", "cabeza", "jipi", "sombrero_playa")]
    d = poner(cl, "yucatan", "cabeza", "").json()   # quitar: la ranura vacía
    assert d["viste"] == [] and estados(d)["jipi"] == "guardada" and estados(d)["sombrero_playa"] == "guardada"
    assert filas(web_ctx) == [("yucatan", "cabeza", None, "sombrero_playa")]   # una sola fila por ranura (upsert)
    assert poner(cl, "yucatan", "cabeza", "sombrero_playa").json()["viste"] == ["sombrero_playa"]
    assert len(filas(web_ctx)) == 1


def test_lo_nuevo_se_pone_solo_aunque_hubieras_elegido_otra_cosa(web_ctx):
    uid, cl = listo(web_ctx)
    pasos(web_ctx, uid, "yucatan", ["hopelchen"])   # jipi
    assert poner(cl, "yucatan", "cabeza", "").json()["viste"] == []   # se lo quitó
    pasos(web_ctx, uid, "yucatan", ["tulum"], fecha=D(2026, 11, 25))   # llega el sombrero: lo nuevo siempre se pone solo
    assert api(cl, "yucatan").json()["viste"] == ["sombrero_playa"]


def test_quitar_la_base_quita_sus_mejoras(web_ctx):
    uid, cl = listo(web_ctx)
    pasos(web_ctx, uid, "camino_primitivo", ["grado", "salas"])
    assert {"baston", "cinta_roja"} <= set(api(cl, "camino_primitivo").json()["viste"])
    d = poner(cl, "camino_primitivo", "mano", "").json()
    assert "baston" not in d["viste"] and "cinta_roja" not in d["viste"] and estados(d)["cinta_roja"] == "guardada"
    assert {"baston", "cinta_roja"} <= set(poner(cl, "camino_primitivo", "mano", "baston").json()["viste"])


def test_viste_en_hoy_y_en_el_grupo_refleja_la_eleccion_sin_consultas_por_persona(web_ctx):
    uid, cl = listo(web_ctx)
    listo2 = listo(web_ctx, correo="b@x.com")
    garmin(web_ctx, uid, "a", "2026-11-20", 5)
    assert cl.post("/api/viaje/elegir", data={"csrf": token(cl), "pais": "holanda", "ruta": "kinderdijk"}).status_code == 200
    garmin(web_ctx, uid, "b", "2026-11-26", 27)   # pasa Delft y Róterdam
    assert viaje(cl)["viste"] == ["bufanda_delft", "mochila_cubo"]
    assert poner(cl, "holanda", "cuello", "").status_code == 200
    assert viaje(cl)["viste"] == ["mochila_cubo"] and cl.get("/api/viaje").json()["viste"] == ["mochila_cubo"]
    with web_ctx.sesiones() as db:
        ids = [uid, listo2[0]]
        assert vestuario.de_varias(db, ids, "holanda") == {uid: ["mochila_cubo"]}
        assert len(sentencias(web_ctx, lambda: vestuario.de_varias(db, ids, "holanda"))) == 2   # lo mismo para 2 que para 20
        assert len(sentencias(web_ctx, lambda: vestuario.de_varias(db, ids * 10, "holanda"))) == 2
        hoja = vestuario.de_zonas(db, uid, ["holanda"])
        assert hoja == {"holanda": ["mochila_cubo"]}


def test_descarga_y_borrado_de_cuenta(web_ctx):
    uid, cl = listo(web_ctx)
    pasos(web_ctx, uid, "yucatan", ["hopelchen", "tulum"])
    poner(cl, "yucatan", "cabeza", "jipi")
    with web_ctx.sesiones() as db:
        u = db.get(Usuario, uid)
        assert cuenta.datos_de(db, u)["viaje.json"]["vestuario_puesto"] == [{"zona": "yucatan", "ranura": "cabeza", "cosa": "jipi", "ultima": "sombrero_playa"}]
        cuenta.borrar_cuenta(db, u)
    assert filas(web_ctx) == []
    with web_ctx.sesiones() as db:
        assert db.scalar(sa.select(sa.func.count()).select_from(PasoLugar)) is not None


def test_a_stored_garment_says_what_it_replaces_only_when_its_slot_is_taken(web_ctx):
    """S: «Sustituye a: <garment>» on a stored garment whose slot already has another one on; nothing when the slot is empty."""
    uid, cl = listo(web_ctx)
    pasos(web_ctx, uid, "yucatan", ["hopelchen", "tulum"])   # jipi and sombrero_playa (head): the newer hat is on
    cosas = {x["id"]: x for x in api(cl).json()["cosas"]}
    assert cosas["jipi"]["sustituye"] == "Sustituye a: " + cosas["sombrero_playa"]["nombre"]
    assert "sustituye" not in cosas["sombrero_playa"]   # the one that is on replaces nothing
    d = poner(cl, "yucatan", "cabeza", "").json()   # take everything off: nothing to replace
    assert all("sustituye" not in x for x in d["cosas"])
