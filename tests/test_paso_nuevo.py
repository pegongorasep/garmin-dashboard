"""Cosa nueva F3: `paso.nuevo` is true when the viewer crossed that place in the last 7 days (personal and group cards)."""
from datetime import date

import sqlalchemy as sa

from dashboard import validar
from web import viaje_estado, viaje_grupo
from web.modelos import PasoLugar, Usuario
from ayudas import listo
from test_web_viaje_grupo import Mundo, viajes_redondos  # noqa: F401 - autouse fixture: round trips
from test_web_viaje_hoy import garmin, token
from test_vestuario_web import sentencias

BUENO = {"cosa": "bufanda_delft", "nombre": "Bufanda", "dato": "hola"}


def test_validar_acepta_nuevo_solo_true():
    assert validar._paso_vale({**BUENO, "nuevo": True}) and validar._paso_vale({**BUENO, "lugar": "Delft", "nuevo": True})
    for malo in (False, 1, "si", None):
        assert not validar._paso_vale({**BUENO, "nuevo": malo})


def _personal(web_ctx):
    uid, cl = listo(web_ctx)
    garmin(web_ctx, uid, "a", "2026-11-20", 5)
    assert cl.post("/api/viaje/elegir", data={"csrf": token(cl), "pais": "holanda", "ruta": "kinderdijk"}).status_code == 200
    garmin(web_ctx, uid, "b", "2026-11-26", 12)   # passes Delft (km 11)
    return uid


def _personal_hoy(web_ctx, uid, hoy):
    with web_ctx.sesiones() as db:
        return viaje_estado.para_hoy(db, db.get(Usuario, uid), hoy, set(), True)


def test_personal_nuevo_hoy_o_ayer_y_no_antes(web_ctx):
    uid = _personal(web_ctx)
    with web_ctx.sesiones() as db:   # the crossing is dated 2026-11-26 whatever the clock says
        db.execute(sa.update(PasoLugar).where(PasoLugar.usuario_id == uid).values(fecha=date(2026, 11, 26)))
        db.commit()
    assert _personal_hoy(web_ctx, uid, date(2026, 11, 26))["paso"]["nuevo"] is True
    assert _personal_hoy(web_ctx, uid, date(2026, 11, 27))["paso"]["nuevo"] is True
    t = _personal_hoy(web_ctx, uid, date(2026, 11, 28))
    assert t["paso"]["cosa"] == "bufanda_delft" and "nuevo" not in t["paso"]
    assert "delft" not in str(t["paso"]).replace("Delft", "").replace("bufanda_delft", "").lower()


def test_grupo_nuevo_y_una_sola_consulta_de_pasos(web_ctx):
    m = Mundo(web_ctx)
    m.elegir("kinderdijk", pais="holanda")
    m.corre("Ana", 21, 5.0)
    m.corre("Ana", 22, 25.0)   # 30 km: Delft (28 km of the 3 x 40 = 120)
    def hoy(quien, dia):
        with web_ctx.sesiones() as db:
            return viaje_grupo.para_hoy(db, db.get(Usuario, m.ids[quien]), date(2026, 11, dia))

    assert hoy("Ana", 23)[0]["paso"]["nuevo"] is True   # crossed on the 22nd: the next day
    assert "nuevo" not in hoy("Ana", 24)[0]["paso"]   # two days later
    assert hoy("Beto", 23)[0]["paso"]["nuevo"] is True   # Beto did not run but was in the group: no minimum km
    n = sentencias(web_ctx, lambda: hoy("Ana", 23))
    assert sum("pasos_lugar" in s and s.lstrip().upper().startswith("SELECT") and "fecha >=" in s.replace("\n", " ") for s in n) == 1

