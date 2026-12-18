"""Native app S3: `GET /api/app/monito` (hash) and `?bajar=1` (package): session, stable hash, hash changes, files equal to site/, initial zone, bounded queries."""
from datetime import date

import sqlalchemy as sa

from ayudas import listo
from test_web_monito import pasos, sentencias
from test_web_monito_poner import poner
from web.modelos import FotoPerfil, Grupo, MiembroGrupo, Viaje
from web.sitio import SITE

URL = "/api/app/monito"


def hash_de(cl):
    r = cl.get(URL)
    assert r.status_code == 200 and set(r.json()) == {"hash"} and "no-store" in r.headers["cache-control"]
    return r.json()["hash"]


def viaje_personal(ctx, uid, pais):
    with ctx.sesiones() as db:
        db.add(Viaje(usuario_id=uid, pais=pais, ruta="x", desde=date(2026, 11, 1)))
        db.commit()


def viaje_grupo(ctx, uid, pais, nombre):
    with ctx.sesiones() as db:
        g = Grupo(nombre=nombre, creado_por=uid)
        db.add(g)
        db.flush()
        db.add(MiembroGrupo(grupo_id=g.id, usuario_id=uid))
        db.add(Viaje(grupo_id=g.id, pais=pais, ruta="x", desde=date(2026, 11, 1)))
        db.commit()


def test_sin_sesion_401_json(web_ctx):
    for q in ("", "?bajar=1"):
        r = web_ctx.cliente().get(URL + q)
        assert r.status_code == 401 and r.json() == {"error": "sesion"}


def test_paquete_trae_los_archivos_de_site_sin_copias_y_el_mismo_hash(web_ctx):
    uid, cl = listo(web_ctx)
    pasos(web_ctx, uid, "yucatan", ["hopelchen", "tulum"])
    p = cl.get(URL + "?bajar=1").json()
    assert p["hash"] == hash_de(cl) == hash_de(cl)
    for n in ("monito_salida.html", "monito_salida.js", "corredor.js", "vestuario.js", "tokens.css"):
        assert p["archivos"][n] == (SITE / n).read_text(encoding="utf-8")
    assert [(z["id"], z["nombre"]) for z in p["zonas"]] == [("yucatan", "Yucatán")] and p["zonas"][0]["viste"] == ["sombrero_playa"]
    assert p["zona_inicial"] == "yucatan" and p["reloj"] is False and p["foto"] is None
    assert "AHI_MONITO_DATA" in p["archivos"]["monito_datos.js"] and "yucatan" in p["archivos"]["monito_datos.js"]


def test_el_hash_cambia_al_ganar_elegir_y_cambiar_la_foto(web_ctx):
    uid, cl = listo(web_ctx)
    pasos(web_ctx, uid, "yucatan", ["hopelchen"])
    h0 = hash_de(cl)
    pasos(web_ctx, uid, "yucatan", ["tulum"], fecha=date(2026, 11, 25), clave="q")   # earn
    h1 = hash_de(cl)
    assert h1 != h0
    assert poner(cl, "yucatan", "cabeza", "").status_code == 200   # choose
    h2 = hash_de(cl)
    assert h2 not in (h0, h1)
    with web_ctx.sesiones() as db:
        db.add(FotoPerfil(usuario_id=uid, contenido=b"abc", tipo="image/webp"))
        db.commit()
    h3 = hash_de(cl)
    assert h3 != h2
    p = cl.get(URL + "?bajar=1").json()
    assert p["hash"] == h3 and p["foto"] == "data:image/webp;base64,YWJj"
    with web_ctx.sesiones() as db:
        db.execute(sa.update(FotoPerfil).values(contenido=b"abd", actualizada=sa.func.datetime("now", "+1 day")))
        db.commit()
    assert hash_de(cl) != h3   # new photo version


def test_zona_inicial_personal_luego_grupo_luego_primera_luego_nada(web_ctx):
    uid, cl = listo(web_ctx)
    assert cl.get(URL + "?bajar=1").json()["zona_inicial"] is None and cl.get(URL + "?bajar=1").json()["zonas"] == []
    pasos(web_ctx, uid, "holanda", ["leiden"])
    pasos(web_ctx, uid, "yucatan", ["hopelchen"])
    d = cl.get(URL + "?bajar=1").json()
    assert [z["id"] for z in d["zonas"]] == ["yucatan", "holanda"] and d["zona_inicial"] == "yucatan"   # first in catalog order
    viaje_grupo(web_ctx, uid, "camino_primitivo", "Zeta")
    d = cl.get(URL + "?bajar=1").json()
    assert d["zona_inicial"] == "camino_primitivo" and "camino_primitivo" in [z["id"] for z in d["zonas"]]   # a trip zone appears even with nothing earned
    viaje_personal(web_ctx, uid, "holanda")
    assert cl.get(URL + "?bajar=1").json()["zona_inicial"] == "holanda"   # the personal trip wins


def test_consultas_acotadas(web_ctx):
    uid, cl = listo(web_ctx)
    pasos(web_ctx, uid, "yucatan", ["hopelchen", "tulum"])
    pasos(web_ctx, uid, "holanda", ["leiden"])
    viaje_grupo(web_ctx, uid, "camino_primitivo", "Zeta")
    cl.get(URL)
    barato = len(sentencias(web_ctx, lambda: cl.get(URL)))
    lleno = len(sentencias(web_ctx, lambda: cl.get(URL + "?bajar=1")))
    assert barato <= 10 and lleno <= barato + 2   # the same for 1 or 3 zones: nothing per zone
