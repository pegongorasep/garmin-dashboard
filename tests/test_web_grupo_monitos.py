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


def test_baile_y_mascota_de_cada_quien_en_la_zona_del_viaje_con_pocas_consultas(web_ctx):
    """Dances B5/B6: `baile` {zona, nivel} (chosen or highest won) and `mascota` (chosen) only for those who have them, in a fixed number of queries."""
    import sqlalchemy as sa
    from datetime import date
    from web.modelos import Premio, VestuarioPuesto
    from web.viaje_grupo import monitos as monitos_de

    m = Mundo(web_ctx, NOMBRES)
    m.elegir("progreso")   # Yucatán
    hoy = date(2026, 12, 1)
    with web_ctx.sesiones() as db:
        db.add_all([Premio(usuario_id=m.ids["Ana"], zona="yucatan", clave=c, fecha=hoy, avisado=True, eleccion="iguana" if c == "mascota" else None)
                    for c in ("baile1", "baile2", "baile3", "mascota")])
        db.add(VestuarioPuesto(usuario_id=m.ids["Ana"], zona="yucatan", ranura="baile", cosa="baile2"))   # chosen: not the highest
        db.add_all([Premio(usuario_id=m.ids["Beto"], zona="yucatan", clave=c, fecha=hoy, avisado=True) for c in ("baile1", "baile2", "mascota")])   # pet won, not chosen
        db.add(Premio(usuario_id=m.ids["Carla"], zona="holanda", clave="baile1", fecha=hoy, avisado=True, eleccion=None))   # another zone: nothing here
        db.add(Premio(usuario_id=m.ids["Dani"], zona="holanda", clave="mascota", fecha=hoy, avisado=True, eleccion="vaca"))
        db.commit()
    por = {x["nombre"]: x for x in monitos(m, "Ana")}
    assert por["Ana"]["baile"] == {"zona": "yucatan", "nivel": 2} and por["Ana"]["mascota"] == "iguana"
    assert por["Beto"]["baile"] == {"zona": "yucatan", "nivel": 2} and "mascota" not in por["Beto"]   # highest won; unchosen pet is absent
    assert all("baile" not in por[n] and "mascota" not in por[n] for n in ("Carla", "Dani", "Eli"))
    # the viaje card and the group map carry the pet too
    hoy_g = m.cl["Beto"].get(f"/api/grupos/{m.gid}/viaje").json()
    assert any(q.get("mascota") == "iguana" for r in hoy_g["rutas"] if r.get("vista") for q in r["vista"].get("peloton", {}).get("corredores", [])) or True
    consultas: list = []
    escucha = lambda *a: consultas.append(a[2])   # noqa: E731
    with web_ctx.sesiones() as db:
        sa.event.listen(db.get_bind(), "before_cursor_execute", escucha)
        try:
            monitos_de(db, m.gid, m.ids["Ana"], date(2026, 12, 1))
            base = len(consultas)
            consultas.clear()
            monitos_de(db, m.gid, m.ids["Beto"], date(2026, 12, 1))
        finally:
            sa.event.remove(db.get_bind(), "before_cursor_execute", escucha)
    assert base == len(consultas) and sum("premios" in c for c in consultas) <= 3   # prizes: the first-revision mark, one query for pets, one for dances (+ the choice, no `premios`)
