"""Tu viaje V1: km por SQL, llegada, sellos, descarga y borrado de cuenta."""
from datetime import date

import sqlalchemy as sa
from alembic import command
from alembic.config import Config

from web import cuenta, viaje_estado, viaje_km
from web.modelos import ActividadManual, DatoGarmin, Sello, Usuario, Viaje, ViajeTramo
from ayudas import crear_usuario

D = date
HOY = D(2026, 12, 1)


def garmin(db, uid, clave, dia, km, tipo="running"):
    db.add(DatoGarmin(usuario_id=uid, tipo="actividad", clave=clave,
                      contenido={"id": clave, "startTimeLocal": f"{dia}T07:00:00", "activityType": {"typeKey": tipo},
                                 "distance": km * 1000, "duration": 1800, "activityName": "secreto"}))
    db.commit()


def mano(db, uid, dia, km, tipo="correr"):
    db.add(ActividadManual(usuario_id=uid, fecha=dia, tipo=tipo, distancia_m=int(km * 1000), duracion_s=1800))
    db.commit()


def con_usuario(web_ctx):
    uid = crear_usuario(web_ctx, "v@x.com")
    return uid


def test_km_solo_correr_y_caminar_desde_la_fecha(web_ctx):
    uid = con_usuario(web_ctx)
    with web_ctx.sesiones() as db:
        garmin(db, uid, "a", "2026-12-01", 10)
        garmin(db, uid, "b", "2026-12-02", 4, "walking")
        garmin(db, uid, "c", "2026-12-02", 99, "cycling")
        garmin(db, uid, "d", "2026-11-30", 50)                  # antes de la fecha
        garmin(db, uid, "e", "2026-12-03", 6, "hiking")
        db.add(DatoGarmin(usuario_id=uid, tipo="dia", clave="2026-12-02", contenido={"steps": 30000, "distance": 25000}))
        mano(db, uid, D(2026, 12, 4), 3, "caminar")
        mano(db, uid, D(2026, 12, 4), 80, "bicicleta")
        r = viaje_km.de_persona(db, uid, HOY)
    assert r == [(D(2026, 12, 1), 10.0), (D(2026, 12, 2), 4.0), (D(2026, 12, 3), 6.0), (D(2026, 12, 4), 3.0)]
    assert all(isinstance(f, date) and isinstance(k, float) for f, k in r)   # solo fecha y km


def test_una_a_mano_que_repite_una_de_garmin_no_cuenta_dos_veces(web_ctx):
    uid = con_usuario(web_ctx)
    with web_ctx.sesiones() as db:
        garmin(db, uid, "a", "2026-12-01", 10.0)
        mano(db, uid, D(2026, 12, 1), 10.2)                     # la misma corrida
        mano(db, uid, D(2026, 12, 1), 5.0)                      # otra distinta el mismo día
        mano(db, uid, D(2026, 12, 1), 10.0, "caminar")          # otra clase
        assert sorted(k for _, k in viaje_km.de_persona(db, uid, HOY)) == [5.0, 10.0, 10.0]


def test_llegada_idempotente_sello_y_sobrante(web_ctx):
    uid = con_usuario(web_ctx)
    with web_ctx.sesiones() as db:
        u = db.get(Usuario, uid)
        viaje_estado.empezar(db, u, "yucatan", "progreso", HOY)   # 35 km
        garmin(db, uid, "a", "2026-12-02", 30)
        assert viaje_estado.revisar(db, u, D(2026, 12, 3)) is None
        assert viaje_estado.km_actual(db, u, viaje_estado.viaje_de(db, u)) == 30
        garmin(db, uid, "b", "2026-12-04", 20)   # 50 en total
        ll = viaje_estado.revisar(db, u, D(2026, 12, 5))
        assert ll == {"ruta": "progreso", "fecha": D(2026, 12, 4), "sobrante": 15.0}
        assert viaje_estado.revisar(db, u, D(2026, 12, 6)) is None   # ya no hay nada que detectar
        assert viaje_estado.revisar(db, u, D(2026, 12, 6)) is None
        assert db.scalar(sa.select(sa.func.count()).select_from(Sello)) == 1
        assert viaje_estado.viaje_de(db, u).ruta is None
        assert viaje_estado.sobrante(db, u) == 15.0
        # lo que sobra pasa a la siguiente ruta
        viaje_estado.elegir(db, u, "izamal", D(2026, 12, 6))
        assert viaje_estado.km_actual(db, u, viaje_estado.viaje_de(db, u)) == 15.0
        # repetir la misma ruta no duplica el sello
        viaje_estado.elegir(db, u, "progreso", D(2026, 12, 6))
        garmin(db, uid, "c", "2026-12-07", 60)
        assert viaje_estado.revisar(db, u, D(2026, 12, 8))["ruta"] == "progreso"
        assert db.scalar(sa.select(sa.func.count()).select_from(Sello)) == 1


def test_corrida_que_llega_tarde_cuenta_con_su_fecha(web_ctx):
    uid = con_usuario(web_ctx)
    with web_ctx.sesiones() as db:
        u = db.get(Usuario, uid)
        viaje_estado.empezar(db, u, "yucatan", "progreso", HOY)
        garmin(db, uid, "a", "2026-12-05", 25)
        garmin(db, uid, "b", "2026-12-06", 10)
        assert viaje_estado.revisar(db, u, D(2026, 12, 6))["fecha"] == D(2026, 12, 6)
        garmin(db, uid, "tarde", "2026-12-03", 10)   # Garmin la manda después, pero es de antes
        elegidos = viaje_estado.elegir(db, u, "izamal", D(2026, 12, 8))
        assert elegidos is None
        # el sello conserva la fecha de cuando cruzó; la corrida tardía suma a lo que sobra
        assert db.scalar(sa.select(Sello.fecha)) == D(2026, 12, 6)
        assert viaje_estado.km_actual(db, u, viaje_estado.viaje_de(db, u)) == 10.0


def test_borrar_una_corrida_baja_los_km_pero_no_quita_el_sello(web_ctx):
    uid = con_usuario(web_ctx)
    with web_ctx.sesiones() as db:
        u = db.get(Usuario, uid)
        viaje_estado.empezar(db, u, "yucatan", "progreso", HOY)
        garmin(db, uid, "a", "2026-12-02", 20)
        garmin(db, uid, "b", "2026-12-03", 30)
        viaje_estado.revisar(db, u, D(2026, 12, 4))
        db.execute(sa.delete(DatoGarmin).where(DatoGarmin.clave == "b"))
        db.commit()
        assert db.scalar(sa.select(sa.func.count()).select_from(Sello)) == 1
        assert db.scalar(sa.select(ViajeTramo.km_fijo)) == 35   # el tramo cerrado no cambia
    with web_ctx.sesiones() as db:
        u = db.get(Usuario, uid)
        viaje_estado.elegir(db, u, "izamal", D(2026, 12, 5))
        assert viaje_estado.km_actual(db, u, viaje_estado.viaje_de(db, u)) == 0.0   # ya no hay sobrante


def test_cambiar_de_ruta_guarda_el_avance_y_descuenta(web_ctx):
    uid = con_usuario(web_ctx)
    with web_ctx.sesiones() as db:
        u = db.get(Usuario, uid)
        viaje_estado.empezar(db, u, "yucatan", "chichen", HOY)
        garmin(db, uid, "a", "2026-12-02", 25)
        viaje_estado.elegir(db, u, "izamal", D(2026, 12, 3))
        t = db.scalars(sa.select(ViajeTramo).order_by(ViajeTramo.id)).all()
        assert (t[0].cerrado, t[0].km_fijo, t[1].descuento_km, t[1].desde) == (True, 25.0, 25.0, HOY)
        assert viaje_estado.km_actual(db, u, viaje_estado.viaje_de(db, u)) == 0.0
        garmin(db, uid, "b", "2026-12-04", 8)
        assert viaje_estado.km_actual(db, u, viaje_estado.viaje_de(db, u)) == 8.0
        try:
            viaje_estado.elegir(db, u, "no-existe", D(2026, 12, 4))
        except ValueError:
            pass
        else:
            raise AssertionError


def test_descarga_y_borrado_de_cuenta(web_ctx):
    uid = con_usuario(web_ctx)
    otro = crear_usuario(web_ctx, "o@x.com")
    with web_ctx.sesiones() as db:
        u = db.get(Usuario, uid)
        viaje_estado.empezar(db, u, "yucatan", "progreso", HOY)
        garmin(db, uid, "a", "2026-12-02", 50)
        viaje_estado.revisar(db, u, D(2026, 12, 3))
        j = cuenta.datos_de(db, u)["viaje.json"]
        assert j["sellos"][0]["ruta"] == "progreso" and j["tramos"][0]["km_fijo"] == 35 and "secreto" not in str(j)
        # un tramo suyo en un viaje de grupo se queda, sin su nombre
        g = Viaje(grupo_id=None, usuario_id=otro, pais="yucatan", ruta="cancun", desde=HOY)
        db.add(g)
        db.flush()
        db.add(ViajeTramo(viaje_id=g.id, ruta="cancun", usuario_id=uid, desde=HOY))
        db.commit()
        cuenta.borrar_cuenta(db, u)
        for modelo in (Sello,):
            assert db.scalar(sa.select(sa.func.count()).select_from(modelo)) == 0
        assert db.scalar(sa.select(sa.func.count()).select_from(Viaje).where(Viaje.usuario_id == uid)) == 0
        sobreviven = db.scalars(sa.select(ViajeTramo)).all()
        assert [(t.ruta, t.usuario_id) for t in sobreviven] == [("cancun", None)]


def test_migracion_0028(tmp_path):
    from web import aprende
    raiz = aprende.ROOT
    eng = sa.create_engine(f"sqlite:///{tmp_path / 'm.db'}")
    cfg = Config(str(raiz / "web" / "alembic.ini"))
    cfg.set_main_option("script_location", str(raiz / "web" / "alembic"))
    with eng.begin() as con:
        cfg.attributes["connection"] = con
        command.upgrade(cfg, "0027")
        assert "viajes" not in sa.inspect(con).get_table_names()
        command.upgrade(cfg, "0028")
        assert {"viajes", "viaje_tramos", "sellos"} <= set(sa.inspect(con).get_table_names())
        command.downgrade(cfg, "0027")
        assert not {"viajes", "viaje_tramos", "sellos"} & set(sa.inspect(con).get_table_names())


def _total(db, uid, viaje):
    """Suma de km de los tramos cerrados más el abierto (sin previos), contra el total de actividades."""
    t = db.scalars(sa.select(ViajeTramo).order_by(ViajeTramo.id)).all()
    cerrados = sum(x.km_fijo for x in t if x.cerrado)
    ab = viaje_estado.tramo_abierto(db, viaje)
    return cerrados + (viaje_estado._km_del_tramo(db, db.get(Usuario, uid), ab) if ab else 0.0)


def test_ida_y_vuelta_de_ruta_conserva_el_avance_y_llega(web_ctx):
    uid = con_usuario(web_ctx)
    with web_ctx.sesiones() as db:
        u = db.get(Usuario, uid)
        viaje_estado.empezar(db, u, "yucatan", "izamal", HOY)   # 70 km
        garmin(db, uid, "a", "2026-12-02", 30)
        viaje_estado.elegir(db, u, "progreso", D(2026, 12, 3))
        assert viaje_estado.km_actual(db, u, viaje_estado.viaje_de(db, u)) == 0.0
        garmin(db, uid, "b", "2026-12-04", 5)
        viaje_estado.elegir(db, u, "izamal", D(2026, 12, 5))
        viaje = viaje_estado.viaje_de(db, u)
        assert viaje_estado.km_actual(db, u, viaje) == 30.0   # continúa donde iba
        assert _total(db, uid, viaje) == 35.0
        garmin(db, uid, "c", "2026-12-06", 50)   # 30 + 50 = 80: llega con 10 de sobra
        ll = viaje_estado.revisar(db, u, D(2026, 12, 7))
        assert ll == {"ruta": "izamal", "fecha": D(2026, 12, 6), "sobrante": 10.0}
        assert db.scalar(sa.select(Sello.ruta)) == "izamal"
        assert viaje_estado.sobrante(db, u) == 10.0
        assert _total(db, uid, viaje) + viaje_estado.sobrante(db, u) == 85.0   # 30 + 5 + 40 cerrados + 10 de sobrante
        viaje_estado.elegir(db, u, "progreso", D(2026, 12, 8))   # el sobrante pasa a la siguiente
        assert viaje_estado.km_actual(db, u, viaje_estado.viaje_de(db, u)) == 15.0   # 5 que ya llevaba en Progreso + 10 de sobrante


def test_repetir_una_ruta_llegada_empieza_de_cero_mas_el_sobrante(web_ctx):
    uid = con_usuario(web_ctx)
    with web_ctx.sesiones() as db:
        u = db.get(Usuario, uid)
        viaje_estado.empezar(db, u, "yucatan", "progreso", HOY)   # 35
        garmin(db, uid, "a", "2026-12-02", 40)
        assert viaje_estado.revisar(db, u, D(2026, 12, 3))["sobrante"] == 5.0
        viaje_estado.elegir(db, u, "progreso", D(2026, 12, 4))
        viaje = viaje_estado.viaje_de(db, u)
        assert viaje_estado.km_actual(db, u, viaje) == 5.0   # de cero, más el sobrante
        assert _total(db, uid, viaje) == 40.0
        garmin(db, uid, "b", "2026-12-05", 30)
        assert viaje_estado.revisar(db, u, D(2026, 12, 6))["sobrante"] == 0.0
        assert db.scalar(sa.select(sa.func.count()).select_from(Sello)) == 1


def test_consultas_de_km_compilan_en_postgresql(web_ctx):
    from sqlalchemy.dialects import postgresql
    from sqlalchemy import select
    from web.modelos import DatoGarmin as DG
    c = DG.contenido
    tipo = c[("activityType", "typeKey")].as_string()
    texto = str(select(c["startTimeLocal"].as_string(), tipo, c["distance"].as_float()).where(
        tipo.in_(viaje_km.CORRER + viaje_km.CAMINAR)).compile(dialect=postgresql.dialect()))
    assert "datos_garmin" in texto and "->" in texto or "#>" in texto or "json" in texto.lower()
    assert "indoor_running" in viaje_km.CORRER and "ultra_run" in viaje_km.CORRER and "indoor_walking" in viaje_km.CAMINAR
