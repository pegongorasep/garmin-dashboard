"""Tu viaje V1: km por SQL, llegada, sellos, descarga y borrado de cuenta."""
from datetime import date

import pytest
import sqlalchemy as sa
from alembic import command
from alembic.config import Config

import viaje as datos_viaje
from dashboard import validar
from dashboard import viaje as v
from web import cuenta, viaje_estado, viaje_km
from web.modelos import ActividadManual, DatoGarmin, FotoPerfil, Grupo, MiembroGrupo, PasoLugar, Sello, Usuario, Viaje, ViajeTramo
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
        viaje_estado.empezar(db, u, "yucatan", "progreso", HOY)   # 30 km
        garmin(db, uid, "a", "2026-12-02", 25)
        assert viaje_estado.revisar(db, u, D(2026, 12, 3)) is None
        assert viaje_estado.km_actual(db, u, viaje_estado.viaje_de(db, u)) == 25
        garmin(db, uid, "b", "2026-12-04", 20)   # 45 en total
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
        assert db.scalar(sa.select(Sello.idas)) == 1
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
        garmin(db, uid, "a", "2026-12-05", 20)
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
        assert db.scalar(sa.select(ViajeTramo.km_fijo)) == 30   # el tramo cerrado no cambia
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
        assert j["sellos"][0]["ruta"] == "progreso" and j["tramos"][0]["km_fijo"] == 30 and "secreto" not in str(j)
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
        viaje_estado.empezar(db, u, "yucatan", "izamal", HOY)   # 40 km
        garmin(db, uid, "a", "2026-12-02", 30)
        viaje_estado.elegir(db, u, "progreso", D(2026, 12, 3))
        assert viaje_estado.km_actual(db, u, viaje_estado.viaje_de(db, u)) == 0.0
        garmin(db, uid, "b", "2026-12-04", 5)
        viaje_estado.elegir(db, u, "izamal", D(2026, 12, 5))
        viaje = viaje_estado.viaje_de(db, u)
        assert viaje_estado.km_actual(db, u, viaje) == 30.0   # continúa donde iba
        assert _total(db, uid, viaje) == 35.0
        garmin(db, uid, "c", "2026-12-06", 20)   # 30 + 20 = 50: llega con 10 de sobra
        ll = viaje_estado.revisar(db, u, D(2026, 12, 7))
        assert ll == {"ruta": "izamal", "fecha": D(2026, 12, 6), "sobrante": 10.0}
        assert db.scalar(sa.select(Sello.ruta)) == "izamal"
        assert viaje_estado.sobrante(db, u) == 10.0
        assert _total(db, uid, viaje) + viaje_estado.sobrante(db, u) == 55.0   # 30 + 5 + 10 cerrados (la ruta de 40) + 10 de sobrante
        viaje_estado.elegir(db, u, "progreso", D(2026, 12, 8))   # el sobrante pasa a la siguiente
        assert viaje_estado.km_actual(db, u, viaje_estado.viaje_de(db, u)) == 15.0   # 5 que ya llevaba en Progreso + 10 de sobrante


def test_repetir_una_ruta_llegada_empieza_de_cero_mas_el_sobrante(web_ctx):
    uid = con_usuario(web_ctx)
    with web_ctx.sesiones() as db:
        u = db.get(Usuario, uid)
        viaje_estado.empezar(db, u, "yucatan", "progreso", HOY)   # 30
        garmin(db, uid, "a", "2026-12-02", 40)
        assert viaje_estado.revisar(db, u, D(2026, 12, 3))["sobrante"] == 10.0
        viaje_estado.elegir(db, u, "progreso", D(2026, 12, 4))
        viaje = viaje_estado.viaje_de(db, u)
        assert viaje_estado.km_actual(db, u, viaje) == 10.0   # de cero, más el sobrante
        assert _total(db, uid, viaje) == 40.0
        garmin(db, uid, "b", "2026-12-05", 20)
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


# --- V2: API de Tu viaje -----------------------------------------------------------------------------------------------------
import re

from ayudas import listo

CLAVES_API = {"pasaporte", "estado", "pais", "paises", "mapa", "ruta", "km", "pct", "faltan", "sobrante", "parada", "siguiente", "textos", "rutas", "recomendada", "previa", "foto", "reloj",
              "version", "puede_version"}
CLAVES_RUTA = {"id", "nombre", "km", "nivel", "dato", "dibujo", "paradas", "base", "caminata"}
CLAVES_FILA = CLAVES_RUTA | {"avance_km", "pct", "hecha", "recomendada", "en_curso", "detalle", "vista", "escenas", "escenas_regreso",
                            "regreso_km", "regreso_pct", "sentido", "puede_regreso", "sentidos", "version", "versiones", "locked"}
CLAVES_VISTA = {"km", "pct", "resumen", "linea", "mini", "mapa_alt", "titulo", "pos", "mira", "nombres", "cerca", "datos", "vida"}


def token(cl):
    return cl.get("/").text.split('data-csrf="')[1].split('"')[0]


def elegir(cl, ruta, pais="yucatan", csrf=None):
    return cl.post("/api/viaje/elegir", data={"csrf": csrf or token(cl), "pais": pais, "ruta": ruta})


def corrida(ctx, uid, clave, dia, km):
    with ctx.sesiones() as db:
        garmin(db, uid, clave, dia, km)


def test_api_exige_sesion_y_csrf(web_ctx):
    cl = web_ctx.cliente()
    assert cl.get("/api/viaje").status_code == 401
    uid, cl = listo(web_ctx)
    assert cl.post("/api/viaje/elegir", data={"pais": "yucatan", "ruta": "progreso"}).status_code == 403   # sin token CSRF
    assert cl.post("/api/viaje/elegir", data={"csrf": "malo", "pais": "yucatan", "ruta": "progreso"}).status_code == 403
    assert cl.get("/api/viaje").json()["estado"] == "sin_empezar"   # nada se guardó


def test_sin_empezar_lista_blanca_exacta_y_sin_datos_privados(web_ctx):
    uid, cl = listo(web_ctx)
    corrida(web_ctx, uid, "x", "2026-11-20", 8)   # antes de empezar: ni cuenta ni sale
    r = cl.get("/api/viaje")
    assert r.status_code == 200 and r.headers["cache-control"] == "no-store"
    d = r.json()
    assert set(d) == CLAVES_API and d["estado"] == "sin_empezar" and d["ruta"] is None and d["km"] == 0
    assert {x["id"] for x in d["rutas"]} == {"progreso", "izamal", "chichen", "campeche", "cancun", "bacalar", "vuelta"}
    assert all(set(x) == CLAVES_FILA for x in d["rutas"])
    assert all({"nombre", "lon", "lat", "km", "dibujo"} <= set(x) <= {"nombre", "lon", "lat", "km", "dibujo", "reaccion"} for x in d["rutas"][0]["paradas"])
    assert set(d["mapa"]) == {"inicio", "costa", "agua", "isla", "deco", "mar", "vida", "vida_total"} and d["recomendada"] in {x["id"] for x in d["rutas"]}
    assert d["mapa"]["vida_total"] > len(d["mapa"]["vida"]) and d["mapa"]["inicio"]["reaccion"]
    assert all("id" not in x and "escondites" not in x for x in d["mapa"]["vida"])
    for row in d["rutas"]:
        assert all(0 <= i < len(d["mapa"]["vida"]) for i in row["vista"]["vida"])
        assert ("vida_cerca" in row["vista"]) == (row["vista"]["cerca"] is not None)
    texto = r.text
    assert not re.search(r"\d{4}-\d{2}-\d{2}", texto) and "secreto" not in texto and "activityName" not in texto
    assert sum(x["recomendada"] for x in d["rutas"]) == 1


def test_la_foto_del_corredor_es_solo_la_propia(web_ctx):
    uid, cl = listo(web_ctx)
    otro = crear_usuario(web_ctx, "otra@x.com")
    with web_ctx.sesiones() as db:
        db.add(FotoPerfil(usuario_id=otro, contenido=b"x", tipo="image/webp"))
        db.commit()
    assert cl.get("/api/viaje").json()["foto"] is None   # sin foto propia, la de nadie más
    with web_ctx.sesiones() as db:
        db.add(FotoPerfil(usuario_id=uid, contenido=b"x", tipo="image/webp"))
        db.commit()
    assert cl.get("/api/viaje").json()["foto"] == f"/perfil/foto/{uid}"
    assert elegir(cl, "progreso").json()["foto"] == f"/perfil/foto/{uid}"


def test_empezar_cambiar_de_ruta_guarda_el_avance(web_ctx):
    uid, cl = listo(web_ctx)
    r = elegir(cl, "chichen")
    d = r.json()
    assert r.status_code == 200 and set(d) == CLAVES_API and d["estado"] == "en_camino" and d["ruta"]["id"] == "chichen"
    assert d["km"] == 0 and d["siguiente"]["nombre"] == "Hoctún" and d["siguiente"]["faltan"] == 20
    corrida(web_ctx, uid, "a", "2026-11-25", 15)
    d = cl.get("/api/viaje").json()
    assert d["km"] == 15 and d["faltan"] == 35 and d["parada"] is None and d["siguiente"]["faltan"] == 5
    assert "Te faltan 5 km para Hoctún" in d["textos"]["siguiente"]
    d = elegir(cl, "izamal").json()   # cambiar: lo hecho se guarda en la ruta anterior y la nueva sigue desde cero
    assert d["ruta"]["id"] == "izamal" and d["km"] == 0
    por = {x["id"]: x for x in d["rutas"]}
    assert por["chichen"]["avance_km"] == 15 and por["izamal"]["en_curso"] and not por["chichen"]["en_curso"]
    d = elegir(cl, "chichen").json()   # volver: sigue donde iba
    assert d["km"] == 15 and d["estado"] == "en_camino"
    assert elegir(cl, "chichen").json()["km"] == 15   # elegir la misma no cambia nada


def test_ruta_o_pais_invalidos_son_400(web_ctx):
    uid, cl = listo(web_ctx)
    assert elegir(cl, "no-existe").status_code == 400
    assert elegir(cl, "progreso", pais="holanda").status_code == 400
    assert elegir(cl, "").status_code == 400
    assert elegir(cl, "gca").status_code == 400   # una ruta de grupo no es personal
    assert cl.get("/api/viaje").json()["estado"] == "sin_empezar"
    elegir(cl, "progreso")
    assert elegir(cl, "nada").status_code == 400
    assert cl.get("/api/viaje").json()["ruta"]["id"] == "progreso"


def test_sin_actividad_no_hay_ritmo_ni_error(web_ctx):
    uid, cl = listo(web_ctx)
    d = elegir(cl, "progreso").json()
    assert d["km"] == 0 and d["pct"] == 0 and d["textos"]["ritmo"] == "" and "30" in d["rutas"][0]["detalle"]
    assert "a tu ritmo" not in d["rutas"][0]["detalle"]


def test_la_llegada_se_detecta_al_abrir_y_dos_get_son_iguales(web_ctx):
    uid, cl = listo(web_ctx)
    elegir(cl, "progreso")   # 35 km
    corrida(web_ctx, uid, "a", "2026-11-25", 40)
    a = cl.get("/api/viaje").json()
    b = cl.get("/api/viaje").json()
    assert a == b
    assert a["estado"] == "llego" and a["ruta"]["id"] == "progreso" and a["km"] == 30 and a["sobrante"] == 10
    assert a["textos"]["llego_t"] == "¡Llegaste a Progreso!" and a["textos"]["llego_x"] and a["siguiente"] is None
    por = {x["id"]: x for x in a["rutas"]}
    assert por["progreso"]["hecha"] and not por["progreso"]["recomendada"] and a["recomendada"] != "progreso"
    with web_ctx.sesiones() as db:
        assert db.scalar(sa.select(sa.func.count()).select_from(Sello)) == 1
    d = elegir(cl, "izamal").json()   # lo que sobró pasa a la siguiente
    assert d["estado"] == "en_camino" and d["km"] == 10
    assert {x["id"]: x["vista"]["mini"] for x in d["rutas"]}["progreso"] == "Ya la hiciste. Si la repites, empiezas desde cero."
    with web_ctx.sesiones() as db:
        assert db.scalar(sa.select(sa.func.count()).select_from(Sello)) == 1


def test_otra_persona_no_ve_lo_tuyo_ni_el_coach(web_ctx):
    a, cla = listo(web_ctx, "a@x.com")
    elegir(cla, "izamal")
    corrida(web_ctx, a, "a", "2026-11-25", 12)
    b, clb = listo(web_ctx, "b@x.com")
    d = clb.get("/api/viaje").json()
    assert d["estado"] == "sin_empezar" and d["km"] == 0 and all(not x["en_curso"] and x["avance_km"] == 0 for x in d["rutas"])
    assert clb.get(f"/a/{a}/api/viaje").status_code == 404   # no hay ruta de coach
    assert clb.post(f"/a/{a}/api/viaje/elegir", data={"csrf": token(clb), "pais": "yucatan", "ruta": "progreso"}).status_code in (404, 405)
    assert cla.get("/api/viaje").json()["km"] == 12


def test_recomendada_sigue_el_ritmo(web_ctx):
    uid, cl = listo(web_ctx)
    for i, dia in enumerate(("2026-11-10", "2026-11-14", "2026-11-18", "2026-11-22")):   # 4 semanas: 25 km por semana
        corrida(web_ctx, uid, f"r{i}", dia, 25)
    assert cl.get("/api/viaje").json()["recomendada"] == "bacalar"   # 100 km en 4 semanas = 25 por semana; 6 semanas serían 150: Bacalar (100) y la vuelta (200) distan igual y gana la corta


# --- V3: pasaporte ------------------------------------------------------------------------------------------------------------
CLAVES_PAS = {"total", "texto_total", "hojas", "orden"}
CLAVES_HOJA = {"pais", "nombre", "variante", "cuenta", "completo", "sellos", "oro"}
CLAVES_SELLO = {"id", "ruta", "nombre", "dibujo", "km", "hecho", "fecha", "grupo", "grupo_nombre", "detalle", "reciente", "estado", "escenas", "escenas_regreso",
                "idas", "regresos", "dorado", "numero", "cuentas", "inicio", "de_paso", "reciente_regreso", "nivel", "tinta", "modo"}


def test_pasaporte_vacio_trae_un_hueco_por_ruta_personal_y_lista_blanca(web_ctx):
    uid, cl = listo(web_ctx)
    p = cl.get("/api/viaje").json()["pasaporte"]
    assert set(p) == CLAVES_PAS and p["total"] == 0 and p["texto_total"] == "0 sellos" and p["orden"] == []
    hoja = p["hojas"][0]
    assert [h["pais"] for h in p["hojas"]] == ["yucatan", "holanda", "camino_primitivo"]
    assert set(hoja) == CLAVES_HOJA and hoja["pais"] == "yucatan" and hoja["cuenta"] == "0 de 7 destinos"
    assert [x["ruta"] for x in hoja["sellos"]] == ["progreso", "izamal", "chichen", "campeche", "cancun", "bacalar", "vuelta"]
    assert all(set(x) == CLAVES_SELLO | {"por_ganar"} and not x["hecho"] and x["fecha"] == "" and "termina la ruta" in x["detalle"] for x in hoja["sellos"])


def test_pasaporte_sello_hecho_con_fecha_y_sello_de_grupo_y_ruta_perdida(web_ctx):
    uid, cl = listo(web_ctx)
    elegir(cl, "progreso")
    corrida(web_ctx, uid, "a", "2026-11-25", 40)
    with web_ctx.sesiones() as db:   # un sello de grupo inventado, otro de una ruta que ya no existe y uno personal viejo
        db.add_all([Sello(usuario_id=uid, pais="yucatan", ruta="bacalar", clave="g9", grupo_nombre="Los del domingo", fecha=date(2026, 11, 25)),
                    Sello(usuario_id=uid, pais="yucatan", ruta="ruta_vieja", clave="g9", grupo_nombre="Los del domingo", fecha=date(2026, 11, 22)),
                    Sello(usuario_id=uid, pais="yucatan", ruta="fantasma", clave="p", fecha=date(2026, 11, 20))])
        db.commit()
    p = cl.get("/api/viaje").json()["pasaporte"]
    hoja = p["hojas"][0]
    assert [h["pais"] for h in p["hojas"]] == ["yucatan", "holanda", "camino_primitivo"]
    por = {(x["ruta"], x["grupo"]): x for x in hoja["sellos"]}
    prog = por[("progreso", False)]
    assert prog["hecho"] and prog["fecha"] == "25 nov 2026" and prog["detalle"] == "Progreso: 30 km. Lo ganaste el 25 nov 2026." and prog["dibujo"]
    assert prog["cuentas"] == "1 ida · 0 vueltas"
    bac = por[("bacalar", True)]
    assert bac["grupo_nombre"] == "Los del domingo" and bac["km"] == 100 and "con Los del domingo" in bac["detalle"] and bac["dibujo"]
    assert bac["cuentas"] == "1 ida · 0 vueltas"
    viejo = por[("ruta_vieja", True)]
    assert viejo["hecho"] and viejo["dibujo"] == "" and viejo["nombre"] == "ruta_vieja" and viejo["km"] == 0
    assert por[("fantasma", False)]["hecho"]
    assert p["total"] == 4 and hoja["cuenta"] == "2 de 7 destinos" and p["texto_total"] == "4 sellos (2 con tu grupo)"
    assert "yucatan/bacalar/g9" in p["orden"][-2:] and len(p["orden"]) == 4   # same day as progreso
    assert por[("fantasma", False)]["reciente"] is False and por[("bacalar", True)]["reciente"] is True   # hoy es 25 nov: hoy cuenta, hace 5 días no


def test_pasaporte_en_ingles_y_otra_persona_no_ve_mis_sellos(web_ctx):
    uid, cl = listo(web_ctx)
    elegir(cl, "progreso")
    corrida(web_ctx, uid, "a", "2026-11-25", 40)
    cl.cookies.set("idioma", "en")
    x = cl.get("/api/viaje").json()["pasaporte"]
    assert x["texto_total"] == "1 stamp" and x["hojas"][0]["sellos"][0]["fecha"] == "Nov 25, 2026"
    assert x["hojas"][0]["sellos"][0]["detalle"] == "Progreso: 30 km. You earned it on Nov 25, 2026."
    assert x["hojas"][0]["sellos"][0]["cuentas"] == "1 trip there · 0 trips back"
    _, otro = listo(web_ctx, "b@x.com")
    assert otro.get("/api/viaje").json()["pasaporte"]["total"] == 0


# --- V6: Holanda ---------------------------------------------------------------------------------------------------------------

def test_empezar_en_holanda_y_ver_rutas_con_pais_en_la_lista_blanca(web_ctx):
    uid, cl = listo(web_ctx)
    d = cl.get("/api/viaje").json()
    assert d["pais"]["id"] == "yucatan" and [p["id"] for p in d["paises"]] == ["yucatan"] and d["previa"] is False   # until the first arrival
    h = cl.get("/api/viaje?pais=holanda").json()   # solo para mirar: no empieza nada
    assert h["pais"] == {"id": "holanda", "nombre": "Países Bajos", "corto": "Holanda", "variante": ""} and h["estado"] == "sin_empezar" and h["previa"] is False
    assert [r["id"] for r in h["rutas"]] == ["keukenhof", "kinderdijk", "amsterdam", "giethoorn", "maastricht", "groninga", "vuelta_holanda"] and h["mapa"]["inicio"]["nombre"] == "La Haya"
    for raro in ("atlantida", "", "../etc", "HOLANDA", "x" * 500):
        r = cl.get("/api/viaje", params={"pais": raro})
        assert r.status_code == 200 and r.json()["pais"]["id"] == "yucatan"   # nunca 500: el primer país
    with web_ctx.sesiones() as db:
        assert db.scalar(sa.select(sa.func.count()).select_from(Viaje)) == 0
    r = elegir(cl, "kinderdijk", pais="holanda")
    assert r.status_code == 200 and r.json()["estado"] == "en_camino" and r.json()["pais"]["id"] == "holanda" and r.json()["ruta"]["km"] == 40
    assert cl.get("/api/viaje").json()["pais"]["id"] == "holanda"   # en camino manda el país del viaje (`?pais=` solo deja mirar)


def test_holanda_en_ingles_sale_con_nombres_en_ingles(web_ctx):
    uid, cl = listo(web_ctx)
    cl.cookies.set("idioma", "en")
    h = cl.get("/api/viaje?pais=holanda").json()
    assert h["pais"]["nombre"] == "The Netherlands" and h["pais"]["corto"] == "Holland" and h["mapa"]["inicio"]["nombre"] == "The Hague"
    assert h["mapa"]["inicio"]["reaccion"] and {x["nombre"] for x in h["mapa"]["vida"]} >= {"Grey heron", "Tulip field"}
    por = {r["id"]: r for r in h["rutas"]}
    assert por["amsterdam"]["nombre"] == "Amsterdam" and por["amsterdam"]["paradas"][-1]["nombre"] == "Amsterdam" and por["amsterdam"]["dato"] == "Its canals add up to about 100 km."
    assert por["kinderdijk"]["paradas"][1]["nombre"] == "Rotterdam"
    y = cl.get("/api/viaje").json()
    assert y["pais"]["nombre"] == "Yucatán Peninsula" and y["rutas"][2]["nombre"] == "Chichén Itzá"
    cl.cookies.set("idioma", "es")
    assert cl.get("/api/viaje?pais=holanda").json()["rutas"][2]["nombre"] == "Ámsterdam"


def test_en_camino_se_miran_otras_rutas_sin_cambiar_nada(web_ctx):
    uid, cl = listo(web_ctx)
    elegir(cl, "progreso")
    antes = cl.get("/api/viaje").json()
    assert "mirando" not in antes["textos"] and antes["previa"] is False
    for pais in ("yucatan", "holanda"):   # el país en curso también se puede mirar
        p = cl.get(f"/api/viaje?pais={pais}").json()
        assert p["previa"] is True and p["estado"] == "sin_empezar" and p["pais"]["id"] == pais and p["textos"]["mirando"] and p["ruta"] is None
    assert elegir(cl, "keukenhof", pais="holanda").status_code == 400   # sigue sin dejar cambiar
    d = cl.get("/api/viaje").json()
    assert d == antes and d["estado"] == "en_camino"
    with web_ctx.sesiones() as db:
        assert [(v.pais, v.ruta) for v in db.scalars(sa.select(Viaje))] == [("yucatan", "progreso")]


def test_cambiar_de_pais_solo_al_llegar_y_lo_que_sobra_pasa(web_ctx):
    uid, cl = listo(web_ctx)
    elegir(cl, "progreso")
    assert elegir(cl, "keukenhof", pais="holanda").status_code == 400   # va en camino: un viaje empezado es de un país
    corrida(web_ctx, uid, "a", "2026-11-25", 40)   # llega a Progreso (30) y sobran 10
    d = cl.get("/api/viaje").json()
    assert d["estado"] == "llego" and d["previa"] is False and d["pais"]["id"] == "yucatan" and d["sobrante"] == 10
    p = cl.get("/api/viaje?pais=holanda").json()   # ver Holanda antes de elegir: no cambia nada
    assert p["previa"] is True and p["estado"] == "sin_empezar" and p["pais"]["id"] == "holanda" and "10" in p["textos"]["ritmo"] and p["ruta"] is None
    assert cl.get("/api/viaje").json()["pais"]["id"] == "yucatan"
    assert elegir(cl, "nada", pais="holanda").status_code == 400 and elegir(cl, "keukenhof", pais="atlantida").status_code == 400
    r = elegir(cl, "keukenhof", pais="holanda")
    d = r.json()
    assert r.status_code == 200 and d["estado"] == "en_camino" and d["pais"]["id"] == "holanda" and d["km"] == 10 and d["previa"] is False
    with web_ctx.sesiones() as db:
        assert [(s.pais, s.ruta) for s in db.scalars(sa.select(Sello))] == [("yucatan", "progreso")]   # el sello de antes se queda
    pas = d["pasaporte"]
    assert [h["pais"] for h in pas["hojas"]] == ["yucatan", "holanda", "camino_primitivo"] and pas["hojas"][0]["cuenta"] == "1 de 7 destinos" and pas["hojas"][1]["cuenta"] == "0 de 7 destinos"
    assert elegir(cl, "progreso", pais="yucatan").status_code == 400   # y otra vez en camino: no vuelve a cambiar
    corrida(web_ctx, uid, "b", "2026-11-26", 30)   # 10 + 30 = 40 >= 30: llega a Keukenhof con sello de Holanda
    d = cl.get("/api/viaje").json()
    assert d["estado"] == "llego" and d["pais"]["id"] == "holanda"
    hoja = d["pasaporte"]["hojas"][1]
    assert hoja["cuenta"] == "1 de 7 destinos" and hoja["sellos"][0]["ruta"] == "keukenhof" and hoja["sellos"][0]["hecho"]


def test_cada_ruta_trae_lo_que_se_ve_al_mirarla(web_ctx):
    uid, cl = listo(web_ctx)
    d = cl.get("/api/viaje").json()
    por = {x["id"]: x["vista"] for x in d["rutas"]}
    assert all(set(x["vista"]) - {"vida_cerca"} == CLAVES_VISTA for x in d["rutas"])
    assert por["izamal"]["resumen"] == "0 de 40 km" and "40 km" in por["izamal"]["linea"] and por["izamal"]["mini"] == d["textos"]["ritmo"]
    assert "Izamal" in por["izamal"]["mapa_alt"]
    elegir(cl, "chichen")
    corrida(web_ctx, uid, "a", "2026-11-25", 20)
    elegir(cl, "izamal")
    d = cl.get("/api/viaje").json()
    por = {x["id"]: x["vista"] for x in d["rutas"]}
    assert por["izamal"] == {"km": d["km"], "pct": d["pct"], "resumen": d["textos"]["resumen"], "linea": d["textos"]["siguiente"],
                             "mini": d["textos"]["ritmo"], "mapa_alt": d["textos"]["mapa_alt"], "titulo": "Izamal", "pos": 0.0, "mira": "der", "nombres": [0, 2], "cerca": None, "datos": por["izamal"]["datos"], "vida": por["izamal"]["vida"]}
    assert por["chichen"]["km"] == 20 and por["chichen"]["mini"] == "Si la escoges, sigues desde el km 20."
    assert por["progreso"]["km"] == 0 and por["progreso"]["mini"] == "Si la escoges, la empiezas desde cero."
    elegir(cl, "progreso")
    corrida(web_ctx, uid, "b", "2026-11-26", 40)   # llega a Progreso
    d = cl.get("/api/viaje").json()
    por = {x["id"]: x["vista"] for x in d["rutas"]}
    assert d["estado"] == "llego" and por["progreso"]["km"] == 30 and por["progreso"]["linea"] == d["textos"]["ritmo"]
    # after the arrival the picker promises what choosing starts with: the 20 km saved there plus the 10 that were left over
    assert por["chichen"]["km"] == 30 and por["chichen"]["mini"] == "Empezarías con 30 de 50 km."   # 60 %: not «Casi terminada» (Sim6 B2: that is from 90 %)
    p = cl.get("/api/viaje?pais=holanda").json()
    assert p["previa"] and all(x["vista"]["km"] == 0 for x in p["rutas"])
    d = elegir(cl, "keukenhof", pais="holanda").json()
    corrida(web_ctx, uid, "c", "2026-11-27", 40)
    assert cl.get("/api/viaje").json()["estado"] == "llego"
    p = cl.get("/api/viaje?pais=yucatan").json()   # al mirar el otro país se ve el avance guardado y lo ya hecho
    por = {x["id"]: x for x in p["rutas"]}
    assert p["previa"] and por["chichen"]["avance_km"] == 20 and por["chichen"]["vista"]["km"] == 20 and por["progreso"]["hecha"]


# --- V8c: abandonar la ruta -----------------------------------------------------------------------------------------------------

def abandonar(cl, ruta, csrf=None):
    return cl.post("/api/viaje/abandonar", data={"csrf": csrf or token(cl), "ruta": ruta})


def _viaje(ctx):
    with ctx.sesiones() as db:
        x = db.scalar(sa.select(Viaje))
        return x.ruta, x.abandonado


def test_abandonar_exige_sesion_csrf_y_ruta_y_solo_toca_lo_propio(web_ctx):
    assert web_ctx.cliente().post("/api/viaje/abandonar", data={"ruta": "chichen"}).status_code in (401, 403)
    uid, cl = listo(web_ctx)
    assert abandonar(cl, "chichen").json()["estado"] == "sin_empezar"   # sin viaje no pasa nada
    elegir(cl, "chichen")
    assert cl.post("/api/viaje/abandonar", data={"ruta": "chichen"}).status_code == 403
    assert abandonar(cl, "chichen", csrf="malo").status_code == 403 and abandonar(cl, "").status_code == 400
    _, otra = listo(web_ctx, "otra@x.com")
    assert abandonar(otra, "chichen").json()["estado"] == "sin_empezar"
    assert _viaje(web_ctx)[0] == "chichen"


def test_abandonar_deja_el_viaje_sin_ruta_sin_sello_y_guarda_el_avance(web_ctx):
    uid, cl = listo(web_ctx)
    elegir(cl, "chichen")
    corrida(web_ctx, uid, "a", "2026-11-25", 45)
    assert abandonar(cl, "izamal").json()["estado"] == "en_camino"   # una ruta que no es la actual: nada
    r = abandonar(cl, "chichen")
    d = r.json()
    assert r.status_code == 200 and set(d) == CLAVES_API and d["estado"] == "sin_ruta" and d["ruta"] is None and d["previa"] is False
    assert d["km"] == 0 and d["sobrante"] == 0 and d["textos"]["llego_t"] == "" and d["textos"]["ritmo"] == ""
    por = {x["id"]: x for x in d["rutas"]}
    assert por["chichen"]["avance_km"] == 45 and por["chichen"]["vista"]["km"] == 45 and not any(x["en_curso"] or x["hecha"] for x in d["rutas"])
    assert por["chichen"]["vista"]["mini"] == "Si la escoges, sigues desde el km 45."
    assert por["progreso"]["vista"]["mini"] == "Si la escoges, la empiezas desde cero."
    assert por["chichen"]["escenas"].keys() == {"salida"} and d["pasaporte"]["total"] == 0
    assert _viaje(web_ctx) == (None, True)
    assert abandonar(cl, "chichen").json() == d and cl.get("/api/viaje").json() == d   # idempotente y sin llegada al abrir
    with web_ctx.sesiones() as db:
        assert db.scalar(sa.select(sa.func.count()).select_from(Sello)) == 0
        assert db.scalar(sa.select(sa.func.count()).select_from(ViajeTramo)) == 1
        assert db.scalar(sa.select(sa.func.count()).select_from(PasoLugar)) > 0   # pasó por Hoctún (km 20)
        u = db.get(Usuario, uid)
        assert viaje_estado.para_hoy(db, u, D(2026, 11, 26), set(), True) is None and viaje_estado.sobrante(db, u) == 0
    p = cl.get("/api/viaje?pais=holanda").json()
    assert p["estado"] == "sin_ruta" and p["pais"]["id"] == "holanda" and p["previa"] is False and p["sobrante"] == 0


def test_abandonar_cuando_ya_habia_llegado_cuenta_como_llegada(web_ctx):
    uid, cl = listo(web_ctx)
    elegir(cl, "progreso")
    corrida(web_ctx, uid, "a", "2026-11-25", 40)   # llegó, pero nadie ha abierto
    d = abandonar(cl, "progreso").json()
    assert d["estado"] == "llego" and d["sobrante"] == 10 and d["pasaporte"]["total"] == 1
    assert _viaje(web_ctx) == (None, False)


def test_lo_corrido_sin_ruta_no_cuenta_y_volver_sigue_donde_iba(web_ctx):
    uid = con_usuario(web_ctx)
    with web_ctx.sesiones() as db:
        u = db.get(Usuario, uid)
        viaje_estado.empezar(db, u, "yucatan", "chichen", HOY)
        garmin(db, uid, "a", "2026-12-02", 20)
        viaje_estado.abandonar(db, u, "chichen", D(2026, 12, 2))
        garmin(db, uid, "sin1", "2026-12-03", 100)
        garmin(db, uid, "sin2", "2026-12-05", 7)                 # el mismo día en que escoge, antes de escoger
        viaje_estado.elegir(db, u, "izamal", D(2026, 12, 5))
        viaje = viaje_estado.viaje_de(db, u)
        assert viaje.abandonado is False and viaje_estado.km_actual(db, u, viaje) == 0
        garmin(db, uid, "b", "2026-12-05", 3)                    # el mismo día, ya con ruta
        assert viaje_estado.km_actual(db, u, viaje) == 3
        viaje_estado.abandonar(db, u, "izamal", D(2026, 12, 5))
        viaje_estado.elegir(db, u, "chichen", D(2026, 12, 5))    # abandonar y escoger el mismo día: nada doble
        assert viaje_estado.km_actual(db, u, viaje_estado.viaje_de(db, u)) == 20
        mias = {r["id"]: r for r in datos_viaje.cargar("yucatan")["rutas"]}
        assert viaje_estado.km_por_ruta(db, u, viaje_estado.viaje_de(db, u), [mias["izamal"]]) == {"izamal": 3}
        garmin(db, uid, "c", "2026-12-06", 4)
        assert viaje_estado.km_actual(db, u, viaje_estado.viaje_de(db, u)) == 24


def test_borrar_una_corrida_de_antes_de_escoger_no_se_come_lo_nuevo(web_ctx):
    uid = con_usuario(web_ctx)
    with web_ctx.sesiones() as db:
        u = db.get(Usuario, uid)
        viaje_estado.empezar(db, u, "yucatan", "chichen", HOY)
        viaje_estado.abandonar(db, u, "chichen", HOY)
        mano(db, uid, D(2026, 12, 4), 8)
        viaje_estado.elegir(db, u, "progreso", D(2026, 12, 4))
        db.execute(sa.delete(ActividadManual))
        db.commit()
        mano(db, uid, D(2026, 12, 5), 5)
        assert viaje_estado.km_actual(db, u, viaje_estado.viaje_de(db, u)) == 5
        garmin(db, uid, "x", "2026-12-06", 27)                   # 32 en total: llega y sobran 2, que pasan a la siguiente
        assert viaje_estado.revisar(db, u, D(2026, 12, 6))["sobrante"] == 2
        viaje_estado.elegir(db, u, "izamal", D(2026, 12, 7))
        assert viaje_estado.km_actual(db, u, viaje_estado.viaje_de(db, u)) == 2


def test_lo_que_sobra_tras_llegar_no_revive_lo_de_antes_de_escoger(web_ctx):
    uid = con_usuario(web_ctx)
    with web_ctx.sesiones() as db:
        u = db.get(Usuario, uid)
        viaje_estado.empezar(db, u, "yucatan", "chichen", HOY)
        viaje_estado.abandonar(db, u, "chichen", HOY)
        garmin(db, uid, "antes", "2026-12-04", 9)
        viaje_estado.elegir(db, u, "progreso", D(2026, 12, 4))   # 30 km, sin contar esos 9
        garmin(db, uid, "x", "2026-12-04", 36)
        assert viaje_estado.revisar(db, u, D(2026, 12, 4))["sobrante"] == 6
        viaje_estado.elegir(db, u, "izamal", D(2026, 12, 5))
        assert viaje_estado.km_actual(db, u, viaje_estado.viaje_de(db, u)) == 6


def test_dejar_la_ruta_a_metros_de_la_meta_no_pierde_el_avance(web_ctx):
    uid = con_usuario(web_ctx)
    with web_ctx.sesiones() as db:
        u = db.get(Usuario, uid)
        viaje_estado.empezar(db, u, "yucatan", "progreso", HOY)
        garmin(db, uid, "a", "2026-12-02", 29.995)
        viaje_estado.abandonar(db, u, "progreso", D(2026, 12, 2))
        viaje_estado.elegir(db, u, "progreso", D(2026, 12, 3))
        assert 29.9 < viaje_estado.km_actual(db, u, viaje_estado.viaje_de(db, u)) < 30


def test_migracion_0031_sube_y_baja(tmp_path):
    from web import aprende
    eng = sa.create_engine(f"sqlite:///{tmp_path / 'm.db'}")
    cfg = Config(str(aprende.ROOT / "web" / "alembic.ini"))
    cfg.set_main_option("script_location", str(aprende.ROOT / "web" / "alembic"))
    with eng.begin() as con:
        cfg.attributes["connection"] = con
        cols = lambda t: {c["name"] for c in sa.inspect(con).get_columns(t)}   # noqa: E731
        command.upgrade(cfg, "0031")
        assert "abandonado" in cols("viajes") and "previo_km" in cols("viaje_tramos")
        command.downgrade(cfg, "0030")
        assert "abandonado" not in cols("viajes") and "previo_km" not in cols("viaje_tramos")
        command.upgrade(cfg, "0031")


# --- V13a: idas y regresos en el sello ------------------------------------------------------------------------------------------

def test_cada_llegada_suma_una_ida_y_abrir_otra_vez_no_repite(web_ctx):
    uid = con_usuario(web_ctx)
    with web_ctx.sesiones() as db:
        u = db.get(Usuario, uid)
        viaje_estado.empezar(db, u, "yucatan", "progreso", HOY)
        garmin(db, uid, "a", "2026-12-02", 36)
        for _ in range(3):
            viaje_estado.revisar(db, u, D(2026, 12, 3))
        assert db.execute(sa.select(Sello.idas, Sello.regresos)).all() == [(1, 0)]
        viaje_estado.elegir(db, u, "progreso", D(2026, 12, 3))
        garmin(db, uid, "b", "2026-12-04", 35)
        assert viaje_estado.revisar(db, u, D(2026, 12, 5))["ruta"] == "progreso"
        assert viaje_estado.revisar(db, u, D(2026, 12, 5)) is None
        assert db.execute(sa.select(Sello.idas, Sello.fecha)).all() == [(2, D(2026, 12, 2))]   # la fecha sigue siendo la primera
        assert cuenta.datos_de(db, u)["viaje.json"]["sellos"][0]["idas"] == 2


def test_dos_pedidos_a_la_vez_suman_una_sola_ida(web_ctx):
    uid = con_usuario(web_ctx)
    with web_ctx.sesiones() as db:
        db.add(Sello(usuario_id=uid, pais="yucatan", ruta="progreso", clave="p", fecha=D(2026, 11, 1)))
        viaje_estado.empezar(db, db.get(Usuario, uid), "yucatan", "progreso", HOY)
        garmin(db, uid, "a", "2026-12-02", 36)
    with web_ctx.sesiones() as a, web_ctx.sesiones() as b:
        ua, ub = a.get(Usuario, uid), b.get(Usuario, uid)
        leido = viaje_estado._tramos(b, viaje_estado.viaje_de(b, ub))   # la segunda leyó el tramo todavía abierto
        assert viaje_estado.revisar(a, ua, D(2026, 12, 3)) is not None
        original, viaje_estado._tramos = viaje_estado._tramos, lambda db, viaje: leido
        try:
            assert viaje_estado.revisar(b, ub, D(2026, 12, 3)) is None
        finally:
            viaje_estado._tramos = original
        assert b.scalar(sa.select(Sello.idas)) == 2


def test_sello_dorado_numero_y_cuentas(web_ctx):
    uid, cl = listo(web_ctx)
    casos = {"progreso": (1, 0), "izamal": (5, 0), "chichen": (5, 1), "campeche": (5, 3), "cancun": (1, 2)}
    with web_ctx.sesiones() as db:
        db.add_all([Sello(usuario_id=uid, pais="yucatan", ruta=r, clave="p", fecha=date(2026, 11, 20), idas=i, regresos=g)
                    for r, (i, g) in casos.items()])
        db.add_all([Sello(usuario_id=uid, pais="yucatan", ruta="vuelta", clave="g1", grupo_nombre="G", fecha=date(2026, 11, 20)),
                    Sello(usuario_id=uid, pais="holanda", ruta="vuelta_holanda", clave="g1", grupo_nombre="G", fecha=date(2026, 11, 20),
                          idas=3, regresos=1)])
        db.commit()
    hojas = cl.get("/api/viaje").json()["pasaporte"]["hojas"]
    por = {x["ruta"]: (x["dorado"], x["numero"], x["cuentas"]) for h in hojas for x in h["sellos"] if x["hecho"]}
    assert all("20 nov 2026" in x["detalle"] for h in hojas for x in h["sellos"] if x["hecho"])
    assert por == {"progreso": (False, None, "1 ida · 0 vueltas"), "izamal": (False, 5, "5 idas · 0 vueltas"),
                   "chichen": (True, None, "5 idas · 1 vuelta"), "campeche": (True, 3, "5 idas · 3 vueltas"),
                   "cancun": (True, None, "1 ida · 2 vueltas"), "vuelta": (False, None, "Completada 1 vez"),
                   "vuelta_holanda": (False, 3, "Completada 3 veces")}
    falta = [x for x in hojas[1]["sellos"] if not x["hecho"]][0]
    assert (falta["idas"], falta["regresos"], falta["dorado"], falta["numero"]) == (0, 0, False, None)
    assert "termina la ruta" in falta["detalle"] and falta["cuentas"] == ""
    cl.cookies.set("idioma", "en")
    en = {x["ruta"]: x["cuentas"] for h in cl.get("/api/viaje").json()["pasaporte"]["hojas"] for x in h["sellos"] if x["hecho"]}
    assert en["chichen"] == "5 trips there · 1 trip back" and en["vuelta"] == "Completed once"


def test_migracion_0032_cuenta_las_idas_y_baja(tmp_path):
    from web import aprende
    eng = sa.create_engine(f"sqlite:///{tmp_path / 'm.db'}")
    cfg = Config(str(aprende.ROOT / "web" / "alembic.ini"))
    cfg.set_main_option("script_location", str(aprende.ROOT / "web" / "alembic"))
    with eng.begin() as con:
        cfg.attributes["connection"] = con
        command.upgrade(cfg, "0031")

        def meter(tabla, **campos):
            con.execute(sa.text(f"INSERT INTO {tabla} ({', '.join(campos)}) VALUES ({', '.join(':' + c for c in campos)})"), campos)

        meter("viajes", id=1, usuario_id=1, pais="yucatan", desde="2026-11-01", creado="2026-11-01")
        meter("viajes", id=2, grupo_id=7, pais="yucatan", desde="2026-11-01", creado="2026-11-01")

        def tramo(viaje, ruta, uid, km, terminado=False):
            meter("viaje_tramos", viaje_id=viaje, ruta=ruta, usuario_id=uid, desde="2026-11-01", descuento_km=0, km_fijo=km,
                  cerrado=True, terminado=terminado, creado="2026-11-01")

        for km in (30, 20, 15, 10):   # personal, Progreso (30): dos vueltas completas (una en dos tramos) y una a medias
            tramo(1, "progreso", 1, km)
        for uno, dos in ((20, 15), (34.5, 0.5)):   # grupo: dos vueltas; en la segunda la persona 2 aportó menos de 1 km
            tramo(2, "progreso", 1, uno, True)
            tramo(2, "progreso", 2, dos, True)
        tramo(2, "progreso", 1, 35)   # sin terminar: no cuenta
        for i, (uid, ruta, clave) in enumerate([(1, "progreso", "p"), (1, "progreso", "g7"), (2, "progreso", "g7"),
                                                (1, "izamal", "p"), (1, "progreso", "g99"), (1, "fantasma", "p")], 1):
            meter("sellos", id=i, usuario_id=uid, pais="yucatan", ruta=ruta, clave=clave, fecha="2026-11-20")
        command.upgrade(cfg, "0032")
        assert con.execute(sa.text("SELECT idas, regresos FROM sellos ORDER BY id")).all() == [
            (2, 0), (2, 0), (1, 0), (1, 0), (1, 0), (1, 0)]
        command.downgrade(cfg, "0031")
        assert not {"idas", "regresos"} & {c["name"] for c in sa.inspect(con).get_columns("sellos")}
        command.upgrade(cfg, "0032")


# --- V14a: el regreso -----------------------------------------------------------------------------------------------------------

def _ida_hecha(db, uid, u, ruta="progreso"):
    viaje_estado.empezar(db, u, "yucatan", ruta, HOY)
    garmin(db, uid, "ida", "2026-12-02", 30)
    assert viaje_estado.revisar(db, u, D(2026, 12, 2))["ruta"] == "progreso"


def test_regreso_piezas_puras():
    pais = datos_viaje.cargar("yucatan")
    ini, r = pais["inicio"], datos_viaje.ruta_de("yucatan", "progreso")
    salida, vuelve = v.al_reves(ini, r)
    assert (salida["nombre"], salida["km"], vuelve["nombre"], vuelve["km"]) == ("Progreso", 0, "Mérida", 30)
    assert [(p["nombre"], p["km"]) for p in vuelve["paradas"]] == [("Dzibilchaltún", 15), ("Mérida", 30)]
    assert r["paradas"][-1]["nombre"] == "Progreso"   # la original no cambia
    assert not v.tiene_regreso(ini["id"], datos_viaje.ruta_de("yucatan", "vuelta", grupo=True))
    assert v.escenas("merida", "progreso", True, False, "regreso") == {"salida": "salida-progreso"}
    assert v.escenas("merida", "progreso", True, True, "regreso") == {"salida": "salida-progreso", "llegada": "llegada-merida"}
    assert v.escenas("merida", "progreso", False, False, "regreso") == {}
    # una ruta que va al este y luego regresa un poco al oeste
    inicio = {"lon": 0.0}
    ruta = {"km": 10, "paradas": [{"km": 6, "lon": 2.0}, {"km": 10, "lon": 1.0}]}
    assert v.corredor(inicio, ruta, 0) == (0.0, "der") and v.corredor(inicio, ruta, 6) == (0.6, "izq")
    assert v.corredor(inicio, ruta, 10) == (1.0, "izq") and v.corredor(inicio, ruta, 99) == (1.0, "izq")
    assert v.corredor(inicio, ruta, 0, "regreso") == (1.0, "der")       # sale del destino hacia el este
    assert v.corredor(inicio, ruta, 4, "regreso") == (0.6, "izq")       # ya en la parada: lo que sigue va al oeste
    assert v.corredor(inicio, ruta, 10, "regreso") == (0.0, "izq")


def test_el_regreso_solo_con_la_ida_hecha_y_nunca_en_vuelta_completa(web_ctx):
    uid = con_usuario(web_ctx)
    with web_ctx.sesiones() as db:
        u = db.get(Usuario, uid)
        viaje_estado.empezar(db, u, "yucatan", "progreso", HOY)
        for ruta, sentido in (("progreso", "regreso"), ("izamal", "regreso"), ("progreso", "raro")):
            with pytest.raises(ValueError):
                viaje_estado.elegir(db, u, ruta, HOY, sentido)
        db.add(Sello(usuario_id=uid, pais="yucatan", ruta="vuelta", clave="p", fecha=HOY))
        db.add(Sello(usuario_id=uid, pais="yucatan", ruta="izamal", clave="g1", fecha=HOY))   # de grupo: no abre el personal
        db.commit()
        completa = {"id": "vuelta", "paradas": [{"id": "merida"}]}
        assert not viaje_estado.puede_regreso(db, uid, "yucatan", completa)
        assert not viaje_estado.puede_regreso(db, uid, "yucatan", datos_viaje.ruta_de("yucatan", "izamal"))
        # la ida recién cruzada (sin revisar todavía) ya abre el regreso
        garmin(db, uid, "a", "2026-12-02", 36)
        viaje_estado.elegir(db, u, "progreso", D(2026, 12, 2), "regreso")
        viaje = viaje_estado.viaje_de(db, u)
        assert (viaje.ruta, viaje.sentido, viaje_estado.ultima_ruta(db, viaje)) == ("progreso", "regreso", ("progreso", "regreso"))


def test_regreso_guarda_sus_km_aparte_y_suma_regresos(web_ctx):
    uid = con_usuario(web_ctx)
    with web_ctx.sesiones() as db:
        u = db.get(Usuario, uid)
        _ida_hecha(db, uid, u)
        mia = [datos_viaje.ruta_de("yucatan", "progreso")]
        km = lambda s: viaje_estado.km_por_ruta(db, u, viaje_estado.viaje_de(db, u), mia, s)["progreso"]   # noqa: E731
        lugares = db.scalar(sa.select(sa.func.count()).select_from(PasoLugar))
        viaje_estado.elegir(db, u, "progreso", D(2026, 12, 3), "regreso")
        assert km("regreso") == 0 and km("ida") == 0
        garmin(db, uid, "b", "2026-12-04", 20)
        assert km("regreso") == 20 and km("ida") == 0
        viaje_estado.abandonar(db, u, "progreso", D(2026, 12, 4))
        assert km("regreso") == 20 and viaje_estado.viaje_de(db, u).sentido is None
        # la ida empieza en 0 aunque el regreso lleve 20, y al revés
        viaje_estado.elegir(db, u, "progreso", D(2026, 12, 5))
        garmin(db, uid, "c", "2026-12-06", 7)
        assert km("ida") == 7 and km("regreso") == 20
        viaje_estado.elegir(db, u, "progreso", D(2026, 12, 6), "regreso")   # la misma ruta en otro sentido: cambia
        assert km("ida") == 7 and viaje_estado.km_actual(db, u, viaje_estado.viaje_de(db, u)) == 20
        n = db.scalar(sa.select(sa.func.count()).select_from(ViajeTramo))
        viaje_estado.elegir(db, u, "progreso", D(2026, 12, 6), "regreso")   # igual: nada
        assert db.scalar(sa.select(sa.func.count()).select_from(ViajeTramo)) == n
        garmin(db, uid, "d", "2026-12-07", 11)
        assert viaje_estado.revisar(db, u, D(2026, 12, 7))["sobrante"] == 1
        assert viaje_estado.revisar(db, u, D(2026, 12, 7)) is None
        assert db.execute(sa.select(Sello.idas, Sello.regresos)).all() == [(1, 1)]
        assert km("ida") == 7 and km("regreso") == 0
        assert db.scalar(sa.select(sa.func.count()).select_from(PasoLugar)) == lugares   # el regreso no anota lugares
        assert db.scalars(sa.select(PasoLugar.fecha)).all() == [D(2026, 12, 2)] * lugares
        datos = cuenta.datos_de(db, u)["viaje.json"]
        assert [t["sentido"] for t in datos["tramos"]] == ["ida", "regreso", "ida", "regreso"]


def test_datos_sin_sentido_son_de_ida(web_ctx):
    uid = con_usuario(web_ctx)
    with web_ctx.sesiones() as db:
        u = db.get(Usuario, uid)
        viaje_estado.empezar(db, u, "yucatan", "progreso", HOY)
        garmin(db, uid, "a", "2026-12-02", 12)
        viaje_estado.elegir(db, u, "izamal", D(2026, 12, 2))
        db.execute(sa.update(ViajeTramo).values(sentido=None))
        db.execute(sa.update(Viaje).values(sentido=None))
        db.commit()
        viaje_estado.elegir(db, u, "progreso", D(2026, 12, 3))
        assert viaje_estado.km_actual(db, u, viaje_estado.viaje_de(db, u)) == 12
        db.execute(sa.update(ViajeTramo).values(sentido=None))
        db.commit()
        n = db.scalar(sa.select(sa.func.count()).select_from(ViajeTramo))
        viaje_estado.elegir(db, u, "progreso", D(2026, 12, 3))   # sin sentido = ida: es la misma
        assert db.scalar(sa.select(sa.func.count()).select_from(ViajeTramo)) == n
        assert viaje_estado.para_hoy(db, u, D(2026, 12, 3), set(), True)["sentido"] == "ida"


def test_api_del_regreso(web_ctx):
    uid, cl = listo(web_ctx)
    csrf = cl.get("/").text.split('data-csrf="')[1].split('"')[0]

    def elegir(ruta, sentido=None, pais="yucatan"):
        data = {"csrf": csrf, "pais": pais, "ruta": ruta, **({} if sentido is None else {"sentido": sentido})}
        return cl.post("/api/viaje/elegir", data=data)

    def corre(clave, dia, km):
        with web_ctx.sesiones() as db:
            garmin(db, uid, clave, dia, km)

    assert elegir("progreso", "regreso").status_code == 400 and elegir("progreso", "otro").status_code == 400
    assert cl.get("/api/viaje").json()["estado"] == "sin_empezar"
    assert elegir("progreso").status_code == 200
    assert elegir("progreso", "regreso").status_code == 400
    corre("a", "2026-11-26", 30)
    d = cl.get("/api/viaje").json()
    assert d["estado"] == "llego" and d["ruta"]["sentido"] == "ida" and d["ruta"]["puede_regreso"] and d["ruta"]["escenas_regreso"] == {}
    filas = {x["id"]: x for x in d["rutas"]}
    p = filas["progreso"]
    assert p["puede_regreso"] and set(p["sentidos"]) == {"ida", "regreso"} and p["vista"] == p["sentidos"]["ida"]
    assert (p["sentidos"]["regreso"]["titulo"], p["sentidos"]["regreso"]["pos"], p["sentidos"]["ida"]["pos"]) == ("Regreso a Mérida", 1.0, 1.0)
    assert not filas["izamal"]["puede_regreso"] and filas["izamal"]["sentidos"] is None
    # un regreso cerrado en otro país no cambia el país
    assert elegir("keukenhof", "regreso", "holanda").status_code == 400
    assert cl.get("/api/viaje").json()["pais"]["id"] == "yucatan"

    r = elegir("progreso", "regreso")
    assert r.status_code == 200
    d = r.json()
    p = next(x for x in d["rutas"] if x["id"] == "progreso")
    assert set(d) == CLAVES_API | {"viste"} and set(p) == CLAVES_FILA and all(set(x) - {"vida_cerca"} == CLAVES_VISTA for x in p["sentidos"].values())   # lleva lo ganado en la ida; el regreso no da nada
    assert (d["estado"], d["km"], d["ruta"]["sentido"], p["sentido"], d["parada"]) == ("en_camino", 0, "regreso", "regreso", None)
    assert d["ruta"]["paradas"][-1]["nombre"] == "Progreso"   # el trazo sigue siendo el de ida
    assert d["siguiente"] == {"nombre": "Dzibilchaltún", "km": 15.0, "faltan": 15.0}
    assert p["vista"]["titulo"] == "Regreso a Mérida" and p["vista"]["pos"] == 1.0
    assert p["escenas"] == {"salida": "salida-merida", "llegada": "llegada-progreso"}
    assert p["escenas_regreso"] == {"salida": "salida-progreso"} == d["ruta"]["escenas_regreso"] and "llegada-merida" not in r.text
    assert "de Progreso a Mérida" in d["textos"]["mapa_alt"]

    corre("b", "2026-11-27", 21)
    d = cl.get("/api/viaje").json()
    p = next(x for x in d["rutas"] if x["id"] == "progreso")
    assert (p["regreso_km"], p["regreso_pct"], p["avance_km"], p["vista"]["km"], p["vista"]["pos"]) == (21, 70.0, 0, 21, 0.3)
    assert p["sentidos"]["ida"]["km"] == 0 and p["sentidos"]["ida"]["titulo"] == "Progreso"
    hoy = cl.get("/data.json").json()
    assert validar.problemas(hoy) == []
    t = hoy["ui"]["viaje"]
    assert (t["sentido"], t["ruta"], t["ruta_id"], t["km"], t["falta"]) == (
        "regreso", "Mérida", "progreso", 21.0, {"lugar": "Mérida", "km": 9.0, "dibujo": "merida"})
    assert [(x["nombre"], x["km"]) for x in t["lugares"]] == [("Progreso", 0), ("Dzibilchaltún", 15), ("Mérida", 30)]

    corre("c", "2026-11-28", 9)
    d = cl.get("/api/viaje").json()
    p = next(x for x in d["rutas"] if x["id"] == "progreso")
    assert d["estado"] == "llego" and d["textos"]["llego_t"] == "¡Llegaste a Mérida!" and "desde Progreso" in d["textos"]["llego_x"]
    assert p["escenas_regreso"] == {"salida": "salida-progreso", "llegada": "llegada-merida"} and p["vista"]["pos"] == 0.0
    hueco = next(x for x in d["pasaporte"]["hojas"][0]["sellos"] if x["ruta"] == "progreso")
    assert (hueco["idas"], hueco["regresos"], hueco["dorado"], hueco["escenas_regreso"]) == (1, 1, True, p["escenas_regreso"])
    t = cl.get("/data.json").json()["ui"]["viaje"]
    assert (t["estado"], t["sentido"], t["ruta"], t["km"]) == ("llego", "regreso", "Mérida", 30)
    assert elegir("progreso").json()["ruta"]["sentido"] == "ida"   # tras llegar se puede escoger otra vez la ida


def test_migracion_0034_sube_y_baja(tmp_path):
    from web import aprende
    eng = sa.create_engine(f"sqlite:///{tmp_path / 'm.db'}")
    cfg = Config(str(aprende.ROOT / "web" / "alembic.ini"))
    cfg.set_main_option("script_location", str(aprende.ROOT / "web" / "alembic"))
    with eng.begin() as con:
        cfg.attributes["connection"] = con
        cols = lambda t: {c["name"] for c in sa.inspect(con).get_columns(t)}   # noqa: E731
        command.upgrade(cfg, "0034")
        assert "sentido" in cols("viajes") and "sentido" in cols("viaje_tramos")
        command.downgrade(cfg, "0032")
        assert "sentido" not in cols("viajes") and "sentido" not in cols("viaje_tramos")
        command.upgrade(cfg, "0034")


# --- C4: el monito al abrir un sello -------------------------------------------------------------------------------------------
def _pasos(web_ctx, uid, pais, ruta, lugares):
    with web_ctx.sesiones() as db:
        for lugar in lugares:
            db.add(PasoLugar(usuario_id=uid, pais=pais, ruta=ruta, clave="p", lugar=lugar, fecha=D(2026, 11, 20)))
        db.add(Sello(usuario_id=uid, pais=pais, ruta=ruta, clave="p", fecha=D(2026, 11, 21)))
        db.commit()


def _sello_de(d, pais, ruta):
    hoja = next(h for h in d["pasaporte"]["hojas"] if h["pais"] == pais)
    return next(x for x in hoja["sellos"] if x["ruta"] == ruta)


def test_monito_de_un_sello_normal_lleva_lo_que_gano_en_esa_zona(web_ctx):
    uid, cl = listo(web_ctx)
    _pasos(web_ctx, uid, "holanda", "amsterdam", ["leiden", "haarlem"])   # lentes redondos (pecho) y gorra con tulipán (cabeza)
    d = cl.get("/api/viaje").json()
    q = _sello_de(d, "holanda", "amsterdam")
    assert q["monito"]["viste"] == ["gorra_tulipan", "lentes_redondos"] and q["monito"]["texto"] == "Cosas puestas: 2"   # en el orden de las ranuras
    assert q["monito"]["titulo"].startswith("Así ibas en ") and "haarlem" not in str(q["monito"]).lower() and "estampitas" not in str(d["pasaporte"])


def test_monito_sin_nada_ganado_sale_sin_viste_y_el_candado_no_trae_monito(web_ctx):
    uid, cl = listo(web_ctx)
    _pasos(web_ctx, uid, "holanda", "amsterdam", [])
    d = cl.get("/api/viaje").json()
    q = _sello_de(d, "holanda", "amsterdam")
    assert "viste" not in q["monito"] and q["monito"]["texto"] == ""
    assert "monito" not in _sello_de(d, "yucatan", "progreso")   # candado


def test_monito_en_el_camino_lleva_lo_ganado_y_sin_fila_de_piezas(web_ctx):
    uid, cl = listo(web_ctx)
    _pasos(web_ctx, uid, "camino_primitivo", "lugo", ["grado", "tineo", "fonsagrada", "cadavo"])
    q = _sello_de(cl.get("/api/viaje").json(), "camino_primitivo", "lugo")
    m = q["monito"]
    assert set(m["viste"]) == {"baston", "botas", "mochila", "calabaza"} and "fila" not in m and "piezas" not in m and "paso" not in m
    assert m["titulo"] == "Tu peregrino" and m["texto"] == "Cosas puestas: 4"
    with web_ctx.sesiones() as db:
        db.add_all(PasoLugar(usuario_id=uid, pais="camino_primitivo", ruta="fisterra", clave="p", lugar=l, fecha=D(2026, 11, 22)) for l in ("arzua", "fisterra"))
        db.commit()
    m = _sello_de(cl.get("/api/viaje").json(), "camino_primitivo", "lugo")["monito"]
    assert m["viste"].index("concha_oro") == m["viste"].index("concha") + 1   # la dorada va justo sobre la concha, que va sobre la mochila


def test_monito_en_un_sello_de_grupo_y_consultas_constantes(web_ctx):
    uid, cl = listo(web_ctx)
    _pasos(web_ctx, uid, "holanda", "amsterdam", ["haarlem"])

    def consultas():
        n = []
        f = lambda *a: n.append(1)   # noqa: E731
        sa.event.listen(web_ctx.motor, "before_cursor_execute", f)
        try:
            assert cl.get("/api/viaje").status_code == 200
        finally:
            sa.event.remove(web_ctx.motor, "before_cursor_execute", f)
        return len(n)
    consultas()   # la primera vez abre cosas de más
    with web_ctx.sesiones() as db:
        db.add(Sello(usuario_id=uid, pais="holanda", ruta="kinderdijk", clave="g7", grupo_nombre="Los de siempre", fecha=D(2026, 11, 23)))
        for lugar in ("delft", "rotterdam", "utrecht"):
            db.add(PasoLugar(usuario_id=uid, pais="holanda", ruta="kinderdijk", clave="g7", lugar=lugar, fecha=D(2026, 11, 23)))
        db.commit()
    d = cl.get("/api/viaje").json()
    g = next(x for x in d["pasaporte"]["hojas"][1]["sellos"] if x["grupo"])
    assert g["monito"]["viste"] == ["gorra_tulipan", "bufanda_delft", "mochila_cubo", "rinonera_stroop"] and g["monito"]["texto"] == "Cosas puestas: 4"   # lo de ganar en grupo cuenta igual
    pocas = consultas()
    with web_ctx.sesiones() as db:   # más sellos con monito no piden más consultas
        db.add(Sello(usuario_id=uid, pais="camino_primitivo", ruta="lugo", clave="p", fecha=D(2026, 11, 24)))
        db.add(PasoLugar(usuario_id=uid, pais="camino_primitivo", ruta="lugo", clave="p", lugar="grado", fecha=D(2026, 11, 24)))
        db.commit()
    assert consultas() == pocas


# --- Viajes V5: `por_ganar` marca lo que va en camino ---------------------------------------------------------------------------------
def test_pasaporte_por_ganar_marca_lo_que_va_en_camino(web_ctx):
    uid, cl = listo(web_ctx, "v5@x.com")
    elegir(cl, "izamal")
    sellos = {x["ruta"]: x for x in cl.get("/api/viaje").json()["pasaporte"]["hojas"][0]["sellos"]}
    assert sellos["izamal"]["por_ganar"] is True and sellos["chichen"]["por_ganar"] is False


def test_next_place_distance_uses_the_same_rounding_as_the_headline_for_trip_and_group():
    """«Faltan 1.6 km» on the trip page and the group page must match the headline (one decimal, no ceil to 2)."""
    from types import SimpleNamespace

    from web import viaje as web_viaje

    request = SimpleNamespace(state=SimpleNamespace(idioma="es"))
    pais = {"nombre": "México", "inicio": {"nombre": "Mérida"}}
    ruta = {"km": 10, "nombre": "Ruta"}
    for g, texto in ((False, "Te faltan 1.6 km para Izamal."), (True, "Les faltan 1.6 km para Izamal.")):
        out = web_viaje.textos_viaje(request, pais=pais, ruta=ruta, pv=pais, rv=ruta, av={"km": 3.4, "faltan": 6.6}, estado="en_camino",
                                     sentido="ida", ritmo=0, siguiente={"nombre": "Izamal", "faltan": 1.6}, previa=False, mirando=False, g=g,
                                     ritmo_llego="", ritmo_previa="", ritmo_empezar="")
        assert out["siguiente"] == texto


def test_group_stamp_says_the_km_the_group_really_did_and_pending_holes_do_not_promise_km(web_ctx):
    """Sim6 B2 #5c: «Progreso: 8 km» for a group trip of 16 km (2 people x 8) was the catalog length; pending holes say no km at all."""
    from web.modelos import Grupo
    uid, cl = listo(web_ctx)
    with web_ctx.sesiones() as db:
        g = Grupo(nombre="Las del parque", creado_por=uid)
        db.add(g)
        db.flush()
        viaje = Viaje(grupo_id=g.id, pais="yucatan", ruta=None, desde=date(2026, 11, 25))
        db.add(viaje)
        db.flush()
        db.add_all([ViajeTramo(viaje_id=viaje.id, ruta="progreso", usuario_id=uid, desde=date(2026, 11, 25), km_ruta=16.0, cerrado=True),
                    Sello(usuario_id=uid, pais="yucatan", ruta="progreso", clave=f"g{g.id}", grupo_nombre="Las del parque", fecha=date(2026, 11, 26))])
        db.commit()
    hoja = cl.get("/api/viaje").json()["pasaporte"]["hojas"][0]
    sello = next(x for x in hoja["sellos"] if x["grupo"] and x["ruta"] == "progreso")
    assert sello["km"] == 16.0 and sello["detalle"].startswith("Progreso: 16 km con Las del parque")
    pendientes = [x["detalle"] for x in hoja["sellos"] if not x["hecho"]]
    assert pendientes and all("km" not in d and "termina la ruta" in d for d in pendientes)


def test_pasaporte_sello_de_grupo_muestra_el_nombre_actual_del_grupo(web_ctx):
    """Sim6 B4: the stamp keeps the name the group had when it was earned; after a rename the passport shows the current one."""
    uid, cl = listo(web_ctx)
    with web_ctx.sesiones() as db:
        g = Grupo(nombre="Los Pech")
        db.add(g)
        db.flush()
        db.add(MiembroGrupo(grupo_id=g.id, usuario_id=uid))
        db.add_all([Sello(usuario_id=uid, pais="yucatan", ruta="bacalar", clave=f"g{g.id}", grupo_nombre="Familia Pech", fecha=date(2026, 11, 25)),
                    Sello(usuario_id=uid, pais="yucatan", ruta="izamal", clave="g999", grupo_nombre="Borrado", fecha=date(2026, 11, 26))])
        db.commit()
    hoja = cl.get("/api/viaje").json()["pasaporte"]["hojas"][0]
    por = {x["ruta"]: x for x in hoja["sellos"] if x["grupo"]}
    assert por["bacalar"]["grupo_nombre"] == "Los Pech" and "con Los Pech" in por["bacalar"]["detalle"]
    assert por["izamal"]["grupo_nombre"] == "Borrado"   # a deleted group keeps the name the stamp copied
