"""G2 InBody: formulario por báscula, editar con foto, confirmar al sobrescribir, básculas que leemos y datos guardados."""
import io
import re

from openpyxl import Workbook

from ayudas import csrf_de, listo, nuevo
from web.modelos import InBody

BASE = {"fecha": "2026-11-20", "peso_kg": "80", "pgc": "20", "mme_kg": "35"}


def _med(web_ctx, uid, fecha="2026-11-20"):
    with web_ctx.sesiones() as db:
        return db.query(InBody).filter_by(usuario_id=uid, fecha=fecha).one().valores


def _post(cl, url="/cuerpo/nuevo", **c):
    return cl.post(url, data={"csrf": csrf_de(cl.get("/cuerpo").text), **c}, follow_redirects=False)


def _xlsx(filas):
    wb = Workbook()
    ws = wb.active
    for f in filas:
        ws.append(f)
    b = io.BytesIO()
    wb.save(b)
    return b.getvalue()


def _subir(cl, datos, **extra):
    return cl.post("/cuerpo/subir", data={"csrf": csrf_de(cl.get("/cuerpo").text), **extra}, files={"archivo": ("h.xlsx", datos)})


def _campos(html):
    return set(re.findall(r'<input type="[a-z]+" name="([a-z_0-9]+)"', html))


def test_selector_y_campos_por_template(web_ctx):
    uid, cl = nuevo(web_ctx)
    gen = cl.get("/cuerpo/nuevo").text
    assert 'value="generica" selected' in gen and 'name="bascula"' in gen
    assert "agua_l" not in _campos(gen) and "imc" in _campos(gen)
    c120 = _campos(cl.get("/cuerpo/nuevo?bascula=inbody120").text)
    assert {"agua_l", "agua_l_min", "agua_l_max", "peso_kg_pct", "magra_brazo_izq_kg_pct", "tmb_kcal_min"} <= c120
    assert "pgc_min" in c120 and "angulo_fase" not in c120   # el rango normal del % de grasa es de la persona
    c570 = _campos(cl.get("/cuerpo/nuevo?bascula=570").text)
    assert {"angulo_fase", "agua_intra_l", "pgc_min", "mme_kg_pct"} <= c570
    assert "peso_kg_min" not in c570 and "agua_l_min" not in c570   # la 570 no trae rangos personales (solo el normal del % de grasa)
    assert 'value="inbody120" selected' in cl.get("/cuerpo/nuevo?bascula=inbody120").text
    assert "agua_l" not in _campos(cl.get("/cuerpo/nuevo?bascula=rara").text)   # id raro = genérica


def test_guardar_forma_unica_con_rangos_y_pct(web_ctx):
    uid, cl = nuevo(web_ctx)
    r = _post(cl, **BASE, bascula="inbody120", origen="manual", agua_l="45,2", agua_l_min="39.2", agua_l_max="47.9",
              peso_kg_min="59.2", peso_kg_max="80.2", peso_kg_pct="125", magra_tronco_kg="30", magra_tronco_kg_pct="107.2", tmb_kcal="1802")
    assert r.status_code == 303
    v = _med(web_ctx, uid)
    assert v["bascula"] == "inbody120" and v["origen"] == "manual" and v["agua_l"] == 45.2 and v["tmb_kcal"] == 1802
    assert v["rangos"] == {"agua_l": [39.2, 47.9], "peso_kg": [59.2, 80.2]} and v["pct"] == {"peso_kg": 125, "magra_tronco_kg": 107.2}
    assert v["masa_grasa_kg"] == 16.0   # se calcula si falta


def test_validacion_de_campos_rangos_y_obligatorios(web_ctx):
    uid, cl = nuevo(web_ctx)
    malos = [{"peso_kg": ""}, {"pgc": ""}, {"mme_kg": ""}, {"agua_l": "500"}, {"agua_l": "40", "agua_l_min": "50", "agua_l_max": "40"},
             {"agua_l": "40", "agua_l_min": "30"}, {"peso_kg_pct": "-3"}, {"agua_l": "abc"}]
    for m in malos:
        r = _post(cl, **{**BASE, "bascula": "inbody120", **m})
        assert r.status_code == 400, m
    assert "mínimo no puede ser mayor" in _post(cl, **{**BASE, "bascula": "inbody120", "agua_l": "40", "agua_l_min": "50", "agua_l_max": "40"}).text
    with web_ctx.sesiones() as db:
        assert db.query(InBody).count() == 0


def test_editar_trae_todos_los_campos_y_conserva_lo_que_no_maneja(web_ctx):
    uid, cl = nuevo(web_ctx)
    with web_ctx.sesiones() as db:
        db.add(InBody(usuario_id=uid, fecha="2026-11-20", valores={
            "fecha": "2026-11-20", "bascula": "inbody120", "origen": "foto", "peso_kg": 80, "pgc": 20, "mme_kg": 35, "agua_l": 45,
            "rangos": {"agua_l": [39, 48], "peso_kg:normal": [85, 115]}, "estimados": ["pgc"], "nota": "x", "clave_rara": 7}))
        db.commit()
    h = cl.get("/cuerpo/2026-11-20/editar").text
    assert 'value="39"' in h and 'value="48"' in h and "tmb_kcal" in _campos(h) and 'name="editar" value="2026-11-20"' in h
    assert 'name="origen" value="foto"' in h
    r = cl.post("/cuerpo/2026-11-20/editar", data={"csrf": csrf_de(h), "fecha": "2026-11-20", "peso_kg": "81", "pgc": "20", "mme_kg": "35",
                                                    "agua_l": "45", "agua_l_min": "39", "agua_l_max": "48", "bascula": "inbody120", "origen": "foto"})
    assert r.status_code in (200, 303)
    v = _med(web_ctx, uid)
    assert v["peso_kg"] == 81 and v["origen"] == "foto" and v["nota"] == "x" and v["clave_rara"] == 7 and v["estimados"] == ["pgc"]
    assert v["rangos"]["peso_kg:normal"] == [85, 115] and v["rangos"]["agua_l"] == [39, 48]


def test_subir_prellena_con_bascula_y_origen(web_ctx):
    uid, cl = nuevo(web_ctx)
    r = _subir(cl, _xlsx([["Weight", 80.5], ["Percent Body Fat", 18.4], ["Date", "2026-11-20"]]))
    assert 'name="bascula" value="generica"' in r.text and 'name="fija" value="1"' in r.text and 'name="origen" value="csv"' in r.text
    assert 'name="bascula" value="generica"' in r.text and "<strong>Genérica</strong>" in r.text
    assert 'name="bascula" value="generica" selected' not in r.text   # fija: sin selector


def test_subir_en_editar_pisa_conserva_y_avisa_de_otra_fecha(web_ctx):
    uid, cl = nuevo(web_ctx)
    with web_ctx.sesiones() as db:
        db.add(InBody(usuario_id=uid, fecha="2026-11-20", valores={"fecha": "2026-11-20", "bascula": "inbody120", "peso_kg": 80, "pgc": 20,
                                                                    "mme_kg": 35, "agua_l": 45, "origen": "manual"}))
        db.commit()
    r = _subir(cl, _xlsx([["Weight", 82.5], ["Date", "2026-11-25"]]), editar="2026-11-20")
    assert r.status_code == 200
    assert 'name="peso_kg" value="82.5"' in r.text and 'name="agua_l" value="45"' in r.text   # lo leído pisa, lo demás se conserva
    assert 'name="fecha" value="2026-11-20"' in r.text and "2026-11-25" in r.text and "fecha del formulario" in r.text
    assert 'action="/cuerpo/2026-11-20/editar"' in r.text and "<strong>InBody 120</strong>" in r.text
    assert _med(web_ctx, uid)["peso_kg"] == 80   # nada se guardó
    assert _subir(cl, _xlsx([["Weight", 82.5]]), editar="2026-01-01").status_code == 404


def test_fecha_existente_pide_confirmar_no_no_escribe_si_reemplaza(web_ctx):
    uid, cl = nuevo(web_ctx)
    with web_ctx.sesiones() as db:
        db.add(InBody(usuario_id=uid, fecha="2026-11-20", valores={"fecha": "2026-11-20", "peso_kg": 80, "pgc": 20, "mme_kg": 35, "nota": "n",
                                                                    "origen": "manual"}))
        db.commit()
    r = _post(cl, **{**BASE, "peso_kg": "83"})
    assert r.status_code == 200 and "Ya tienes una medición del 20 nov 2026" in r.text
    assert re.search(r'value="no" checked', r.text) and 'value="si"' in r.text and 'name="peso_kg" value="83"' in r.text
    assert "vino de" not in r.text
    assert _med(web_ctx, uid)["peso_kg"] == 80
    r = _post(cl, **{**BASE, "peso_kg": "83"}, confirmado="1", sobrescribir="no")
    assert r.status_code == 200 and _med(web_ctx, uid)["peso_kg"] == 80 and 'name="peso_kg"' in r.text
    r = _post(cl, **{**BASE, "peso_kg": "83"}, confirmado="1", sobrescribir="si")
    assert r.status_code == 303
    v = _med(web_ctx, uid)
    assert v["peso_kg"] == 83 and v["nota"] == "n"


def test_confirmar_avisa_si_lo_guardado_es_de_mejor_origen(web_ctx):
    uid, cl = nuevo(web_ctx)
    with web_ctx.sesiones() as db:
        db.add(InBody(usuario_id=uid, fecha="2026-11-20", valores={"fecha": "2026-11-20", "peso_kg": 80, "pgc": 20, "mme_kg": 35, "origen": "csv"}))
        db.commit()
    r = _post(cl, **BASE, origen="foto")
    assert "vino de un CSV" in r.text and "una foto" in r.text
    assert "vino de" not in _post(cl, **BASE, origen="csv").text   # igual origen: sin aviso


def test_editar_la_propia_no_pide_confirmacion(web_ctx):
    uid, cl = nuevo(web_ctx)
    with web_ctx.sesiones() as db:
        db.add(InBody(usuario_id=uid, fecha="2026-11-20", valores={"fecha": "2026-11-20", "peso_kg": 80, "pgc": 20, "mme_kg": 35}))
        db.commit()
    r = _post(cl, "/cuerpo/2026-11-20/editar", **{**BASE, "peso_kg": "84"})
    assert r.status_code == 303 and _med(web_ctx, uid)["peso_kg"] == 84


def test_basculas_que_leemos(web_ctx):
    uid, cl = nuevo(web_ctx)
    h = cl.get("/cuerpo/basculas").text
    for s in ("InBody 120", "InBody 570", "Genérica", "angulo_fase", "Trae rango personal", "55 · 70 · 85", "18.5 – 25", "Rango válido"):
        assert s in h, s
    assert "/cuerpo/basculas" in cl.get("/cuerpo").text
    assert cl.post("/cuerpo/basculas", data={}).status_code in (403, 405)


def test_datos_guardados_conteo_falta_y_fuera_del_template(web_ctx):
    uid, cl = nuevo(web_ctx)
    with web_ctx.sesiones() as db:
        db.add(InBody(usuario_id=uid, fecha="2026-11-20", valores={
            "fecha": "2026-11-20", "bascula": "generica", "origen": "csv", "peso_kg": 80, "pgc": 20, "mme_kg": 35, "agua_l": 44,
            "rangos": {"peso_kg": [60, 80]}, "pct": {"peso_kg": 120}}))
        db.commit()
    assert "/cuerpo/2026-11-20/datos" in cl.get("/cuerpo").text
    h = cl.get("/cuerpo/2026-11-20/datos").text
    assert "Genérica · 3 de 7 datos · origen: un CSV" in h
    assert "60 – 80" in h and "120" in h and "falta" in h and "Fuera del template" in h and "agua_l" in h
    assert h.index("Peso") < h.index("falta")   # los vacíos van al final
    assert cl.get("/cuerpo/2026-01-01/datos").status_code == 404


def test_datos_guardados_permisos_y_coach(web_ctx):
    uid_a, atleta = listo(web_ctx, "atleta@x.com")
    uid_c, coach = listo(web_ctx, "coach@x.com", con_plan=False)
    _, otro = nuevo(web_ctx, "otro@x.com")
    with web_ctx.sesiones() as db:
        db.add(InBody(usuario_id=uid_a, fecha="2026-11-20", valores={"fecha": "2026-11-20", "bascula": "570", "peso_kg": 80, "pgc": 20, "mme_kg": 35}))
        db.commit()
    assert coach.get(f"/a/{uid_a}/cuerpo/2026-11-20/datos").status_code == 404
    assert otro.get(f"/a/{uid_a}/cuerpo/2026-11-20/datos").status_code == 404
    assert otro.get(f"/a/{uid_a}/cuerpo/basculas").status_code == 404
    from web.modelos import Coach
    with web_ctx.sesiones() as db:
        from web.modelos import Usuario
        db.add(Coach(atleta_id=uid_a, coach_id=uid_c))
        db.commit()
        assert db.get(Usuario, uid_c)
    r = coach.get(f"/a/{uid_a}/cuerpo/2026-11-20/datos")
    assert r.status_code == 200 and "InBody 570" in r.text
    assert coach.get(f"/a/{uid_a}/cuerpo/basculas").status_code == 200
    assert 'href="/a/%d/cuerpo/2026-11-20/datos"' % uid_a in coach.get(f"/a/{uid_a}/cuerpo").text
