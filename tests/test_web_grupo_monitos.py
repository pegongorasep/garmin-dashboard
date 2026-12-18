"""Monitos grandes de la página del grupo (`GET /api/grupos/<id>` › `monitos`): todos con `turno`, km de la vuelta o de la semana."""
from web.modelos import FotoPerfil
from test_web_viaje_grupo import Mundo

NOMBRES = ("Ana", "Beto", "Carla", "Dani", "Eli", "Fer", "Gus")


def monitos(m, quien="Ana"):
    r = m.cl[quien].get(f"/api/grupos/{m.gid}")
    assert r.status_code == 200
    return r.json()["monitos"]


def nombres(lista):
    return [x["nombre"] for x in lista]


def test_sin_viaje_tu_y_quienes_mas_llevan_esta_semana_todos_con_turno(web_ctx):
    m = Mundo(web_ctx, NOMBRES)
    for n, km in zip(NOMBRES, (0, 3, 0, 9, 0.5, 7, 0)):
        if km:
            m.corre(n, 18, km)   # misma semana (lunes 16)
    m.corre("Gus", 9, 40)        # la semana pasada no cuenta
    lista = monitos(m, "Carla")
    assert nombres(lista) == list(NOMBRES)   # salen todos, alfabético
    assert [x["yo"] for x in lista] == [n == "Carla" for n in NOMBRES]
    assert all({"nombre", "foto", "reloj", "color", "yo", "turno"} <= set(x) <= {"nombre", "foto", "reloj", "color", "yo", "turno", "km", "ses", "orden"} for x in lista)
    # turno: Carla (tú), Dani 9, Fer 7, Beto 3, luego quienes no llevan (Eli con 0.5 = 0): Ana, Eli, Gus por nombre
    assert {x["nombre"]: x["turno"] for x in lista} == {"Carla": 0, "Dani": 1, "Fer": 2, "Beto": 3, "Ana": 4, "Eli": 5, "Gus": 6}


def test_con_viaje_cuentan_los_km_de_la_vuelta(web_ctx):
    m = Mundo(web_ctx, NOMBRES)
    m.corre("Beto", 18, 30)      # antes de la ruta: no cuenta para la vuelta
    m.elegir("progreso")         # el 20
    m.corre("Eli", 21, 5)
    m.corre("Gus", 21, 4)
    lista = monitos(m, "Fer")
    assert nombres(lista) == list(NOMBRES)
    assert {x["nombre"]: x["turno"] for x in lista} == {"Fer": 0, "Eli": 1, "Gus": 2, "Ana": 3, "Beto": 4, "Carla": 5, "Dani": 6}


def test_pocos_salen_todos_y_la_pausa_esconde(web_ctx):
    m = Mundo(web_ctx)
    with web_ctx.sesiones() as db:
        db.add(FotoPerfil(usuario_id=m.ids["Beto"], contenido=b"x", tipo="image/webp"))
        db.commit()
    lista = monitos(m)
    assert nombres(lista) == ["Ana", "Beto", "Carla"] and lista[1]["foto"] == f"/perfil/foto/{m.ids['Beto']}"
    assert len({x["color"] for x in lista}) == 3
    assert m.post("Carla", f"/grupos/{m.gid}/pausar", pausado="1").status_code == 303
    assert nombres(monitos(m)) == ["Ana", "Beto"]
    assert nombres(monitos(m, "Carla")) == ["Carla"]   # en pausa: sale solo
