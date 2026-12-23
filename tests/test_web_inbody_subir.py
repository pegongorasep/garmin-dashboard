import io

from openpyxl import Workbook

from ayudas import csrf_de, nuevo
from web import inbody_haiku
from web.modelos import Coach, InBody, LecturaInbody

PNG = b"\x89PNG\r\n\x1a\n" + b"0" * 50


def _xlsx(filas):
    wb = Workbook()
    ws = wb.active
    for f in filas:
        ws.append(f)
    b = io.BytesIO()
    wb.save(b)
    return b.getvalue()


def _subir(cl, datos, nombre="hoja.xlsx", url="/cuerpo/subir"):
    tok = csrf_de(cl.get("/cuerpo").text)
    return cl.post(url, data={"csrf": tok}, files={"archivo": (nombre, datos)})


def test_xlsx_bueno_precarga(web_ctx):
    uid, cl = nuevo(web_ctx)
    d = _xlsx([["Weight", 80.5], ["Percent Body Fat", 18.4], ["Date", "2026-11-20"]])
    r = _subir(cl, d)
    assert r.status_code == 200 and 'value="80.5"' in r.text and 'value="2026-11-20"' in r.text
    assert "Revisa los números antes de guardar" in r.text
    with web_ctx.sesiones() as db:
        assert db.query(InBody).count() == 0


def test_aviso_si_ya_existe_la_fecha(web_ctx):
    uid, cl = nuevo(web_ctx)
    with web_ctx.sesiones() as db:
        db.add(InBody(usuario_id=uid, fecha="2026-11-20", valores={"fecha": "2026-11-20", "peso_kg": 80.0}))
        db.commit()
    r = _subir(cl, _xlsx([["Weight", 80.5], ["Date", "2026-11-20"]]))
    assert "te preguntaremos" in r.text


def test_basura_y_vacio_y_grande(web_ctx):
    uid, cl = nuevo(web_ctx)
    assert "Formato no reconocido" in _subir(cl, b"hola mundo").text
    assert _subir(cl, b"hola mundo").status_code == 400
    assert "más de 8 MB" in _subir(cl, b"%PDF-" + b"0" * (8 * 1024 * 1024)).text


def test_excel_sin_nada_formulario_vacio(web_ctx):
    uid, cl = nuevo(web_ctx)
    r = _subir(cl, _xlsx([["nada", "util"]]))
    assert r.status_code == 200 and "no tiene un formato que podamos leer y no se guardó nada" in r.text and 'role="alert"' in r.text


def test_foto_con_haiku_falso_registra_lectura(web_ctx, monkeypatch):
    uid, cl = nuevo(web_ctx)
    web_ctx.app.state.settings.anthropic_api_key = "k"
    monkeypatch.setattr(inbody_haiku, "leer_imagen", lambda s, d, t, cliente=None: {"peso_kg": 77.7, "fecha": "2026-11-21"})
    r = _subir(cl, PNG, "foto.png")
    assert 'value="77.7"' in r.text and 'value="2026-11-21"' in r.text
    with web_ctx.sesiones() as db:
        assert db.query(LecturaInbody).count() == 1


def test_tope_alcanzado(web_ctx, monkeypatch):
    uid, cl = nuevo(web_ctx)
    web_ctx.app.state.settings.anthropic_api_key = "k"
    llamadas = []
    monkeypatch.setattr(inbody_haiku, "leer_imagen", lambda *a, **k: llamadas.append(1) or {})
    with web_ctx.sesiones() as db:
        for _ in range(inbody_haiku.LECTURAS_HAIKU_MES):
            inbody_haiku.registrar_lectura(db, uid)
        db.commit()
    r = _subir(cl, PNG, "foto.png")
    assert "lecturas de fotos de este mes" in r.text and not llamadas


def test_sin_llave(web_ctx, monkeypatch):
    uid, cl = nuevo(web_ctx)
    web_ctx.app.state.settings.anthropic_api_key = ""
    llamadas = []
    monkeypatch.setattr(inbody_haiku, "leer_imagen", lambda *a, **k: llamadas.append(1) or {})
    r = _subir(cl, PNG, "foto.png")
    assert r.status_code == 200 and "no está disponible" in r.text and not llamadas


def test_sin_csrf_403(web_ctx):
    uid, cl = nuevo(web_ctx)
    assert cl.post("/cuerpo/subir", files={"archivo": ("a.xlsx", b"x")}).status_code == 403


def test_coach_y_sin_permiso(web_ctx):
    uid_a, cl_a = nuevo(web_ctx, "a@x.com")
    uid_c, cl_c = nuevo(web_ctx, "coach@x.com")
    uid_b, cl_b = nuevo(web_ctx, "b@x.com")
    with web_ctx.sesiones() as db:
        db.add(Coach(atleta_id=uid_a, coach_id=uid_c))
        db.commit()
    d = _xlsx([["Weight", 80.5]])
    r = _subir(cl_c, d, url=f"/a/{uid_a}/cuerpo/subir")
    assert r.status_code == 200 and f'action="/a/{uid_a}/cuerpo/nuevo"' in r.text
    assert _subir(cl_b, d, url=f"/a/{uid_a}/cuerpo/subir").status_code == 404


def test_csv_de_inbody_precarga_y_la_ayuda_se_ve(web_ctx):
    uid, cl = nuevo(web_ctx)
    assert "Sácale una foto a tu hoja impresa" in cl.get("/cuerpo").text
    csv = ("﻿Date,Weight(kg),Skeletal Muscle Mass(kg),Percent Body Fat(%),Visceral Fat Level(Level)\n"
           "20261028161629,64.0,25.3,27.7,7\n").encode()
    r = _subir(cl, csv, "InBody.csv")
    assert r.status_code == 200 and 'value="64.0"' in r.text and 'value="2026-10-28"' in r.text


def test_el_boton_de_subir_esta_tambien_en_agregar_medicion(web_ctx):
    uid, cl = nuevo(web_ctx)
    assert "/cuerpo/subir" in cl.get("/cuerpo/nuevo").text


def test_tres_botones_de_subida(web_ctx):
    uid, cl = nuevo(web_ctx)
    h = cl.get("/cuerpo/nuevo").text
    assert 'capture="environment"' in h and "subir_hoja.js" in h
    assert h.count('name="archivo"') == 4   # cámara, galería, archivo y el selector único sin JS


def test_tras_leer_la_hoja_sigue_el_selector(web_ctx):
    uid, cl = nuevo(web_ctx)
    r = _subir(cl, _xlsx([["Weight", 80.5], ["Date", "2026-11-20"]]))
    assert "Revisa los números antes de guardar" in r.text and "subir-camara" in r.text


def test_el_formulario_trae_ejemplos_con_unidades(web_ctx):
    uid, cl = nuevo(web_ctx)
    h = cl.get("/cuerpo/nuevo?bascula=inbody120").text
    for ej in ("70.5 kg", "22.5 %", "7 nivel", "78 puntos", "23.1 kg/m²"):
        assert f'placeholder="{ej}"' in h, ej


def test_guardar_con_fecha_existente_reemplaza_y_guarda_extras(web_ctx):
    uid, cl = nuevo(web_ctx)
    hoja = {"tmb_kcal": [1800, 1900, 2200]}
    with web_ctx.sesiones() as db:
        db.add(InBody(usuario_id=uid, fecha="2026-11-20", valores={"fecha": "2026-11-20", "peso_kg": 80.0, "investigacion": hoja}))
        db.commit()
    r = cl.post("/cuerpo/nuevo", data={"csrf": csrf_de(cl.get("/cuerpo").text), "fecha": "2026-11-20", "peso_kg": "80.5", "pgc": "18.4", "mme_kg": "35",
                                       "agua_l": "48,4", "tmb_kcal": "1802", "altura_cm": "179", "bascula": "inbody120",
                                       "confirmado": "1", "sobrescribir": "si"}, follow_redirects=False)
    assert r.status_code == 303
    with web_ctx.sesiones() as db:
        filas = db.query(InBody).all()
        assert len(filas) == 1
        v = filas[0].valores
        assert v["peso_kg"] == 80.5 and v["agua_l"] == 48.4 and v["tmb_kcal"] == 1802 and v["altura_cm"] == 179
        assert v["rangos"]["tmb_kcal"] == [1900, 2200] and "investigacion" not in v   # lo que el formulario no maneja se conserva, en forma nueva
