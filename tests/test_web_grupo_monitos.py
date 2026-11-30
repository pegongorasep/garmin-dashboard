"""Monitos grandes de la página del grupo (`GET /api/grupos/<id>` › `monitos`): regla de 3 llevada a 5, km de la vuelta o de la semana."""
from web.modelos import FotoPerfil
from test_web_viaje_grupo import Mundo

NOMBRES = ("Ana", "Beto", "Carla", "Dani", "Eli", "Fer", "Gus")


def monitos(m, quien="Ana"):
    r = m.cl[quien].get(f"/api/grupos/{m.gid}")
    assert r.status_code == 200
    return r.json()["monitos"]


def nombres(lista):
    return [x["nombre"] for x in lista]


def test_sin_viaje_tu_y_quienes_mas_llevan_esta_semana_hasta_cinco(web_ctx):
    m = Mundo(web_ctx, NOMBRES)
    for n, km in zip(NOMBRES, (0, 3, 0, 9, 0.5, 7, 0)):
        if km:
            m.corre(n, 18, km)   # misma semana (lunes 16)
    m.corre("Gus", 9, 40)        # la semana pasada no cuenta
    lista = monitos(m, "Carla")
    assert nombres(lista) == ["Ana", "Beto", "Carla", "Dani", "Fer"]   # Dani, Fer y Beto llevan km; Ana llena por nombre (Eli con 0.5 no)
    assert [x["yo"] for x in lista] == [False, False, True, False, False]
    assert all(set(x) == {"nombre", "foto", "color", "yo"} for x in lista)


def test_con_viaje_cuentan_los_km_de_la_vuelta(web_ctx):
    m = Mundo(web_ctx, NOMBRES)
    m.corre("Beto", 18, 30)      # antes de la ruta: no cuenta para la vuelta
    m.elegir("progreso")         # el 20
    m.corre("Eli", 21, 5)
    m.corre("Gus", 21, 4)
    assert nombres(monitos(m, "Fer")) == ["Ana", "Beto", "Eli", "Fer", "Gus"]   # Eli y Gus primero; luego Ana y Beto por nombre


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
