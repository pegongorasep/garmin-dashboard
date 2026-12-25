"""Group prizes are silenced per TRIP: 0 km in one group's trip silences what that trip gave, never the personal prizes nor another group's."""
from datetime import date

from ayudas import crear_usuario
from dashboard import i18n  # noqa: F401 - the catalogue loads with the app
from web import calculo, premios, viaje_estado
from web.modelos import PasoLugar, Premio, Sello

HOY = date(2026, 12, 20)


def _sello(db, uid, ruta, clave, dia):
    db.add(Sello(usuario_id=uid, pais="yucatan", ruta=ruta, clave=clave, fecha=date(2026, 12, dia), idas=1))


def test_the_origin_of_a_prize_is_the_trip_that_gave_the_point(web_ctx):
    uid = crear_usuario(web_ctx, "o@x.com")
    with web_ctx.sesiones() as db:
        _sello(db, uid, "izamal", "p", 10)
        _sello(db, uid, "cancun", "g7", 12)
        _sello(db, uid, "bacalar", "g8", 14)
        db.commit()
        origen = premios.origenes_de_premios(db, uid)
    assert origen[("yucatan", "baile1")] == "p"
    assert origen[("yucatan", "baile2")] == "g7"
    assert origen[("yucatan", "baile3")] == "g8"


def test_zero_km_in_a_group_trip_silences_only_what_that_trip_gave(web_ctx, monkeypatch):
    uid = crear_usuario(web_ctx, "s@x.com")
    monkeypatch.setattr(premios, "grupos_sin_km", lambda db, u: {7})
    with web_ctx.sesiones() as db:
        _sello(db, uid, "izamal", "p", 10)       # personal: baile1
        _sello(db, uid, "cancun", "g7", 12)      # the silenced group: baile2
        _sello(db, uid, "bacalar", "g8", 14)     # another group where they did put km in: baile3
        db.add(PasoLugar(usuario_id=uid, pais="yucatan", ruta="izamal", clave="p", lugar="izamal", fecha=date(2026, 12, 10)))
        db.add(PasoLugar(usuario_id=uid, pais="yucatan", ruta="cancun", clave="g7", lugar="uxmal", fecha=date(2026, 12, 12)))
        db.commit()
        callados, lugares = premios.silenciados(db, uid)
    assert callados == {("yucatan", "baile2")}
    assert lugares == {("yucatan", "uxmal")}


def test_novedades_celebrate_the_personal_prize_of_the_same_zone(web_ctx, monkeypatch):
    uid = crear_usuario(web_ctx, "n@x.com")
    monkeypatch.setattr(premios, "grupos_sin_km", lambda db, u: {7})
    with web_ctx.sesiones() as db:
        _sello(db, uid, "izamal", "p", 19)
        _sello(db, uid, "cancun", "g7", 20)
        for clave, dia in (("baile1", 19), ("baile2", 20)):
            db.add(Premio(usuario_id=uid, zona="yucatan", clave=clave, fecha=date(2026, 12, dia), avisado=True))
        db.add(Premio(usuario_id=uid, zona="_", clave="inicio", fecha=date(2026, 12, 1), avisado=True))
        db.commit()
        filas = premios.todos(db, uid)
        novedades = calculo._novedades(db, uid, HOY, "es", filas, premios.silenciados(db, uid))
        assert [n["cosa"] for n in novedades] == ["premio_yucatan_baile1"]   # the group's baile2 is not celebrated, the personal baile1 is
        monkeypatch.setattr(premios, "grupos_sin_km", lambda db, u: set())
        sin_silencio = calculo._novedades(db, uid, HOY, "es", filas, premios.silenciados(db, uid))
        assert [n["cosa"] for n in sin_silencio] == ["premio_yucatan_baile2"]   # without the rule the newest one wins


def test_groups_without_km_are_found_per_group(web_ctx, monkeypatch):
    aportes = [(1, "yucatan", None, 12.0), (2, "yucatan", 7, 0.0), (3, "yucatan", 8, 5.0), (4, "peru", 9, 0.0)]
    monkeypatch.setattr(premios, "_aportes", lambda db, uid: aportes)
    assert premios.grupos_sin_km(None, 1) == {7, 9}
    assert viaje_estado is not None
