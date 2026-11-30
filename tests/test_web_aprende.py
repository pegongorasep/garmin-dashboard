"""«Aprende»: artículos de teoría en aprende/es/*.yaml (carga, índice, página, 404, login, slug seguro)."""
import re
import shutil
from datetime import date

import pytest

import sqlalchemy as sa
import yaml
from alembic import command
from alembic.config import Config

from web import aprende, cuenta
from web.plan_nuevo import CALIDAD_DESDE_DEFECTO
from dashboard import i18n
from plan import motor_v6
from plan.nivel import PISO_NIVEL
from dashboard.metricas import recuperacion, zonas as mz
from web.modelos import Ajustes, DatoGarmin, Lectura, Usuario, ahora
from ayudas import crear_usuario, csrf_de, entrar, uid_de

SLUGS = ["zonas", "zona-2", "long-run", "volumen", "semana", "calidad", "trote-caminata", "fuerza",
         "semaforo", "dolor", "carrera", "tendones", "primera-vez", "ir-despacio",
         "zonas-garmin", "zonas-calcular", "reloj-pulso", "vo2max", "correr-y-pesas", "calor", "dia-carrera"]


def sesion(ctx, correo="a@x.com"):
    crear_usuario(ctx, correo)
    return entrar(ctx, ctx.cliente(), correo)


def test_estan_los_articulos_y_cada_uno_tiene_tema():
    assert sorted(aprende.slugs()) == sorted(SLUGS)
    assert sorted(aprende.slugs_todos()) == sorted(SLUGS)   # ninguno queda sin tema
    assert [t["id"] for t in aprende.temas()][0] == "empieza"


def test_una_lectura_que_falta_en_un_tema_no_rompe(monkeypatch):
    assert aprende.articulo("zonas", aprende.IDIOMA_CONTENIDO)   # misma llamada que `temas`: queda en la caché antes de falsear `safe_load`
    monkeypatch.setattr(aprende.yaml, "safe_load", lambda txt: {"temas": [{"id": "x", "titulo": "X", "lecturas": ["no-existe", "zonas"]},
                                                                            {"id": "y", "titulo": "Y", "lecturas": ["tampoco"]}]})
    aprende.temas.cache_clear()
    try:
        t = aprende.temas()
        assert [x["id"] for x in t] == ["x"] and [a["slug"] for a in t[0]["lecturas"]] == ["zonas"]
    finally:
        monkeypatch.undo()
        aprende.temas.cache_clear()


@pytest.mark.parametrize("slug", SLUGS)
def test_cada_articulo_carga_con_sus_campos(slug):
    a = aprende.articulo(slug)
    assert a and a["titulo"] and a["resumen"] and a["minutos"] >= 1
    assert a["secciones"] and all(s["titulo"] and (s["parrafos"] or s["lista"]) for s in a["secciones"])
    palabras = sum(len(p.split()) for s in a["secciones"] for p in s["parrafos"] + s["lista"])
    # 300 a 400 palabras en total (puntos, secciones, «en tu plan» y mito)
    assert a["publicado"] and a["puntos"] and a["en_tu_plan"] and a["mito"] and a["dibujo"] and a["fuentes"]
    total = palabras + sum(len(p.split()) for p in a["puntos"]) + len(a["en_tu_plan"].split())
    total += len(a["mito"]["dice"].split()) + len(a["mito"]["es"].split())
    assert 300 <= total <= 400, total


def test_el_indice_los_lista_todos(web_ctx):
    cl = sesion(web_ctx)
    t = cl.get("/aprende").text
    for s in SLUGS:
        assert f'href="/aprende/{s}"' in t
        assert aprende.articulo(s)["titulo"] in t
    assert "min" in t


def test_la_pagina_del_articulo_se_pinta(web_ctx):
    cl = sesion(web_ctx)
    r = cl.get("/aprende/zona-2")
    assert r.status_code == 200
    assert aprende.articulo("zona-2")["titulo"] in r.text
    assert "Esto no es consejo médico: si algo duele, para." in r.text


def test_slug_desconocido_da_404(web_ctx):
    cl = sesion(web_ctx)
    assert cl.get("/aprende/no-existe").status_code == 404


def test_pide_sesion(web_ctx):
    anon = web_ctx.cliente()
    assert anon.get("/aprende").headers["location"] == "/entrar"
    assert anon.get("/aprende/zonas").headers["location"] == "/entrar"


@pytest.mark.parametrize("slug", ["../config", "..%2Fconfig", "Zonas", "zonas.yaml", "a/b", "zonas%00"])
def test_el_slug_no_puede_escapar_de_la_carpeta(web_ctx, slug):
    assert aprende.articulo(slug) is None
    cl = sesion(web_ctx)
    assert cl.get(f"/aprende/{slug}").status_code in (404, 307, 308)


def liga_sigue(html):
    m = re.search(r'<a class="card aprende-sigue" href="/aprende/([^"]+)"', html)
    return m and m.group(1)


def test_el_indice_trae_los_temas_cerrados_y_con_que_seguir(web_ctx):
    t = sesion(web_ctx).get("/aprende").text
    assert t.count("<details") == t.count('<details class="card aprende-tema">') == len(aprende.temas())   # ninguno abierto
    assert t.index("Empieza aquí") < t.index("Tus zonas")
    assert "0 de 21 leídas" in t
    assert liga_sigue(t) == aprende.slugs()[0] and "Sigue con" in t


def post_leida(cl, slug, valor, ir="/aprende"):
    return cl.post(f"/aprende/{slug}/leida", data={"csrf": csrf_de(cl.get(f"/aprende/{slug}").text), "valor": valor})


def test_marcar_leida_es_idempotente_y_se_deshace(web_ctx):
    cl = sesion(web_ctx)
    for _ in range(2):
        assert post_leida(cl, "zonas", "si").status_code == 303
    uid = uid_de(web_ctx, "a@x.com")
    with web_ctx.sesiones() as db:
        assert db.scalars(sa.select(Lectura).where(Lectura.usuario_id == uid)).all()[0].leida is True
        assert db.scalar(sa.select(sa.func.count()).select_from(Lectura)) == 1
    assert "Leída · Quitar marca" in cl.get("/aprende/zonas").text
    assert "1 de 21 leídas" in cl.get("/aprende").text
    post_leida(cl, "zonas", "no"); post_leida(cl, "zonas", "no")
    assert "Ya lo leí" in cl.get("/aprende/zonas").text
    assert "0 de 21 leídas" in cl.get("/aprende").text


def test_marcar_leida_valida_slug_valor_y_csrf(web_ctx):
    cl = sesion(web_ctx)
    tok = csrf_de(cl.get("/aprende/zonas").text)
    assert cl.post("/aprende/zonas/leida", data={"valor": "si"}).status_code == 403
    assert cl.post("/aprende/no-existe/leida", data={"csrf": tok, "valor": "si"}).status_code == 404
    assert cl.post("/aprende/zonas/leida", data={"csrf": tok, "valor": "quizas"}).status_code == 400
    assert web_ctx.cliente().post("/aprende/zonas/leida", data={"valor": "si"}).status_code == 403


def test_la_lectura_es_de_cada_quien(web_ctx):
    a = sesion(web_ctx, "a@x.com")
    b = sesion(web_ctx, "b@x.com")
    post_leida(a, "zonas", "si")
    assert "Ya lo leí" in b.get("/aprende/zonas").text
    assert "0 de 21 leídas" in b.get("/aprende").text


def test_sigue_con_la_que_va_despues_de_la_ultima_leida(web_ctx):
    cl = sesion(web_ctx)
    orden = aprende.slugs()
    post_leida(cl, "volumen", "si")
    t = cl.get("/aprende").text
    assert liga_sigue(t) == orden[orden.index("volumen") + 1]
    assert t.count("aprende-marca si") == 1
    for s in orden:
        post_leida(cl, s, "si")
    t = cl.get("/aprende").text
    assert liga_sigue(t) is None and "Sigue con" not in t and "21 de 21 leídas" in t


def test_siguiente_lectura_y_etiquetas(web_ctx):
    cl = sesion(web_ctx)
    primero = aprende.slugs()[0]
    t = cl.get(f"/aprende/{primero}").text
    assert "Siguiente lectura" in t and f'href="/aprende/{aprende.slugs()[1]}"' in t
    u = Usuario(correo="z@x.com", creado=ahora())
    a = {"importante": True, "publicado": ahora().date(), "actualizado": None}   # el mismo reloj (UTC) que la cuenta
    assert aprende.etiquetas(a, None, u) == ["importante", "nueva"]
    ya = Lectura(usuario_id=1, articulo="x", leida=True, fecha=ahora())
    assert aprende.etiquetas({**a, "actualizado": date(2099, 1, 1)}, ya, u) == ["importante", "leida", "actualizada"]
    # una lectura publicada antes de crearse la cuenta, o hace más de 30 días, no es «nueva»
    assert aprende.etiquetas({**a, "publicado": date(2020, 1, 1)}, None, u) == ["importante"]


def test_el_slug_viejo_redirige_301(web_ctx, monkeypatch):
    monkeypatch.setattr(aprende, "reemplazos", lambda idioma="es": {"viejo": "zonas"})
    r = sesion(web_ctx).get("/aprende/viejo")
    assert r.status_code == 301 and r.headers["location"] == "/aprende/zonas"


def test_las_lecturas_van_en_la_descarga_y_se_borran_con_la_cuenta(web_ctx):
    cl = sesion(web_ctx)
    post_leida(cl, "zonas", "si")
    uid = uid_de(web_ctx, "a@x.com")
    with web_ctx.sesiones() as db:
        u = db.get(Usuario, uid)
        assert cuenta.datos_de(db, u)["lecturas.json"][0]["articulo"] == "zonas"
        cuenta.borrar_cuenta(db, u)
        assert db.scalar(sa.select(sa.func.count()).select_from(Lectura)) == 0


def test_migracion_0027_crea_y_quita_lecturas(tmp_path):
    raiz = aprende.ROOT
    eng = sa.create_engine(f"sqlite:///{tmp_path / 'm.db'}")
    cfg = Config(str(raiz / "web" / "alembic.ini"))
    cfg.set_main_option("script_location", str(raiz / "web" / "alembic"))
    with eng.begin() as con:
        cfg.attributes["connection"] = con
        command.upgrade(cfg, "0026")
        assert "lecturas" not in sa.inspect(con).get_table_names()
        command.upgrade(cfg, "0027")
        assert {c["name"] for c in sa.inspect(con).get_columns("lecturas")} == {"usuario_id", "articulo", "leida", "fecha"}
        command.downgrade(cfg, "0026")
        assert "lecturas" not in sa.inspect(con).get_table_names()


def _zonas_falsas(por_uid):
    def f(db, u, *a, **k):
        z = por_uid.get(u.id)
        if z is None:
            raise aprende.calculo.SinConfig()
        return {"zonas": [{"zona": f"Z{i + 1}", "piso": lo, "techo": hi} for i, (lo, hi) in enumerate(z)], "ui": {"zonas_origen": "reserva"}}
    return f


def test_zonas_muestra_las_zonas_de_cada_quien(web_ctx, monkeypatch):
    a = sesion(web_ctx, "a@x.com")
    b = sesion(web_ctx, "b@x.com")
    sin = sesion(web_ctx, "c@x.com")
    por_uid = {uid_de(web_ctx, "a@x.com"): [(100, 111), (112, 131), (132, 141), (142, 151), (152, 175)],
               uid_de(web_ctx, "b@x.com"): [(90, 101), (102, 121), (122, 131), (132, 141), (142, 165)]}
    monkeypatch.setattr(aprende.calculo, "calcular_base", _zonas_falsas(por_uid))
    ta, tb, tc = (c.get("/aprende/zonas").text for c in (a, b, sin))
    assert "112–131" in ta and "102–121" not in ta
    assert "102–121" in tb and "112–131" not in tb
    assert "Tus zonas salen de tu pulso máximo y tu pulso en reposo" in ta
    assert 'href="/ajustes/zonas"' in ta
    assert "112–131" not in tc and "Todavía no tenemos zonas tuyas" in tc and 'href="/ajustes/zonas"' in tc


@pytest.mark.parametrize("slug,marca", [("zonas", "inter-notas"), ("tendones", "inter-notas"), ("reloj-pulso", "inter-notas"),
                                        ("zonas-calcular", "calc-panel"), ("zona-2", "inter-notas"), ("vo2max", "inter-notas"),
                                        ("fuerza", "inter-notas"), ("calor", "inter-notas"), ("dia-carrera", "inter-notas")])
def test_los_interactivos_se_leen_sin_js_y_cargan_su_script(web_ctx, monkeypatch, slug, marca):
    monkeypatch.setattr(aprende.calculo, "calcular_base", _zonas_falsas({}))
    t = sesion(web_ctx).get(f"/aprende/{slug}").text
    assert marca in t and f"/estaticos/aprende_{aprende.articulo(slug)['interactivo']}.js" in t
    assert "onclick" not in t and "<script>" not in t   # CSP: nada en línea
    if slug == "zonas":
        assert all(f"data-zona=\"Z{i}\"" in t for i in range(1, 6))
    elif slug == "tendones":
        assert t.count("data-c=") == 4
    elif slug == "dia-carrera":   # un solo dibujo: la marca se mueve por la línea
        casos = re.findall(r'<li data-caso="([a-z]+)">', t)
        assert casos == ["vispera", "desayuno", "salida", "inicio", "meta"] == re.findall(r'data-caso="([a-z]+)" aria-pressed', t)
        css = (aprende.ROOT / "web" / "estaticos" / "paginas.css").read_text(encoding="utf-8")
        assert all(f'.dia-fig[data-en="{c}"] .dia-marca' in css for c in casos[1:])
    elif slug in ("reloj-pulso", "zona-2", "vo2max", "fuerza", "calor"):
        casos = re.findall(r'<li data-caso="([a-z]+)">', t)
        assert casos == {"reloj-pulso": ["arranque", "pasos", "calor", "correa"], "zona-2": ["suave", "medio", "plan"],
                         "vo2max": ["plan", "cuatro", "seguido"], "fuerza": ["sentadilla", "puente", "talones", "zancada"],
                         "calor": ["calambres", "agotamiento", "golpe"]}[slug]
        assert casos == re.findall(r'data-caso="([a-z]+)" aria-pressed', t)
        assert casos == re.findall(r'<g data-caso="([a-z]+)">', t)


def test_las_tres_lecturas_nuevas_estan_en_su_tema():
    donde = {a["slug"]: t["id"] for t in aprende.temas() for a in t["lecturas"]}
    assert (donde["zonas"], donde["tendones"], donde["primera-vez"]) == ("zonas", "plan", "empieza")
    assert aprende.slugs()[0] == "primera-vez"
    assert aprende.articulo("tendones")["interactivo"] == "tendones" and aprende.articulo("primera-vez")["interactivo"] is None


def test_empieza_aqui_tiene_sus_cuatro_lecturas_con_dibujo_propio(web_ctx):
    empieza = ["primera-vez", "trote-caminata", "ir-despacio", "dolor"]
    tema = aprende.temas()[0]
    assert tema["id"] == "empieza" and [a["slug"] for a in tema["lecturas"]] == empieza
    tokens = set(re.findall(r"(--[a-z0-9-]+)\s*:", (aprende.ROOT / "site" / "tokens.css").read_text(encoding="utf-8")))
    cl = sesion(web_ctx)
    indice = cl.get("/aprende").text
    for slug in empieza:
        a = aprende.articulo(slug)
        assert a["publicado"] and a["interactivo"] is None   # formato nuevo; en este tema ninguna es interactiva
        svg = (aprende.CARPETA / "dibujos" / f"{slug}.svg").read_text(encoding="utf-8")
        assert str(a["dibujo"]) == svg
        usadas = set(re.findall(r"var\((--[a-z0-9-]+)\)", svg))
        assert usadas and usadas <= tokens, usadas - tokens
        assert not re.search(r"#[0-9a-fA-F]{3,8}\b|rgba?\(|hsla?\(", svg)   # colores solo por variables
        assert indice.index("Empieza aquí") < indice.rindex(f'href="/aprende/{slug}"') < indice.index("Tus zonas")   # rindex: «Sigue con» va antes
        pagina = cl.get(f"/aprende/{slug}")
        assert pagina.status_code == 200 and a["titulo"] in pagina.text and "<svg" in pagina.text and "En tu plan" in pagina.text


def _calculadas(monkeypatch):
    monkeypatch.setattr(aprende.calculo, "calcular_base", lambda db, u, *a, **k: {
        "zonas": [{"zona": f"Z{i}", "piso": 90 + i, "techo": 100 + i} for i in range(1, 6)], "ui": {"zonas_origen": "calculadas"}})


@pytest.mark.parametrize("perfil,esperado", [({"fc_max": 190}, False), ({}, False), ({"fc_max": 185}, True), ({"edad": 40, "fc_max": 190}, True)])
def test_mis_zonas_calculadas_solo_con_fc_maxima_real(web_ctx, monkeypatch, perfil, esperado):
    from web.modelos import Ajustes
    sesion(web_ctx)
    uid = uid_de(web_ctx, "a@x.com")
    _calculadas(monkeypatch)
    with web_ctx.sesiones() as db:
        fila = db.get(Ajustes, uid)
        if fila is None:
            db.add(Ajustes(usuario_id=uid, config={"perfil": perfil}))
        else:
            fila.config = {"perfil": perfil}
        db.commit()
        assert (aprende.mis_zonas(db, db.get(Usuario, uid)) is not None) is esperado


def test_mis_zonas_sin_ajustes_no_inventa_zonas(web_ctx, monkeypatch):
    sesion(web_ctx, "z@x.com")
    uid = uid_de(web_ctx, "z@x.com")
    _calculadas(monkeypatch)
    with web_ctx.sesiones() as db:
        from web.modelos import Ajustes
        fila = db.get(Ajustes, uid)
        if fila:
            db.delete(fila)
            db.commit()
        assert aprende.mis_zonas(db, db.get(Usuario, uid)) is None


def test_tus_zonas_tiene_sus_cuatro_lecturas_en_orden(web_ctx):
    zonas = ["zonas", "zonas-garmin", "zonas-calcular", "reloj-pulso"]
    tema = aprende.temas()[1]
    assert tema["id"] == "zonas" and [a["slug"] for a in tema["lecturas"]] == zonas
    assert [a["importante"] for a in tema["lecturas"]] == [False, True, False, False]
    assert [a["interactivo"] for a in tema["lecturas"]] == ["zonas", None, "calculadora", "reloj"]
    tokens = set(re.findall(r"(--[a-z0-9-]+)\s*:", (aprende.ROOT / "site" / "tokens.css").read_text(encoding="utf-8")))
    cl = sesion(web_ctx)
    for slug in zonas[1:]:
        svg = (aprende.CARPETA / "dibujos" / f"{slug}.svg").read_text(encoding="utf-8")
        usadas = set(re.findall(r"var\((--[a-z0-9-]+)\)", svg))
        assert usadas and usadas <= tokens and not re.search(r"#[0-9a-fA-F]{3,8}\b|rgba?\(|hsla?\(", svg)
        assert cl.get(f"/aprende/{slug}").status_code == 200
    assert "Importante" in cl.get("/aprende/zonas-garmin").text


# --- Calculadora de zonas: los números son los del motor ---

def _motor(metodo, edad=None, fc_max=None, fc_reposo=None):
    """Lo que calcula el motor con los cortes de `defaults.yaml`, escrito como en la tabla."""
    pcts = yaml.safe_load((aprende.ROOT / "dashboard" / "defaults.yaml").read_text(encoding="utf-8"))["umbrales"]["zone_pcts"]
    perfil = {"metodo": metodo, "fc_max": fc_max, "fc_reposo": fc_reposo, "pisos": None}
    return [{"zona": z, "piso": lo, "techo": hi} for z, lo, hi in mz.zonas_de_perfil(perfil, edad, pcts)]


def _tablas(html):
    paneles = re.findall(r'<div class="calc-panel[^"]*" data-m="(\w+)">(.*?)</table>', html, re.S)
    return {m: [{"zona": z, "piso": int(lo), "techo": int(hi)} for z, lo, hi in
                re.findall(r'<tr data-zona="(Z\d)"><th scope="row">Z\d</th><td>(\d+)–(\d+)</td>', cuerpo)] for m, cuerpo in paneles}


def test_el_ejemplo_de_la_calculadora_es_el_del_motor(web_ctx):
    t = sesion(web_ctx).get("/aprende/zonas-calcular").text
    n = aprende.EJEMPLO_CALCULADORA
    por_edad = _motor("edad", edad=n["edad"])
    reserva = _motor("reserva", fc_max=n["fc_max"], fc_reposo=n["fc_reposo"])
    assert _tablas(t) == {"edad": por_edad, "reserva": reserva}
    assert 'href="/ajustes/zonas"' in t and "/estaticos/aprende_calculadora.js" in t
    # los números que cuenta el texto de la lectura son los mismos
    a = aprende.articulo("zonas-calcular")
    texto = " ".join(p for s in a["secciones"] for p in s["parrafos"])
    assert f"Con {n['edad']} años, la máxima estimada es {220 - n['edad']}" in texto
    assert f"que son {por_edad[1]['piso']} latidos" in texto
    assert f"máxima de {n['fc_max']} y reposo de {n['fc_reposo']}, la reserva es {n['fc_max'] - n['fc_reposo']}" in texto
    assert f"tu Z2 empieza en {reserva[1]['piso']}" in texto
    assert f"en {por_edad[1]['piso']} por edad y en {reserva[1]['piso']} con reserva" in a["mito"]["es"]
    assert por_edad[0]["techo"] == por_edad[1]["piso"] and "50, 60, 70, 80 y 90" in a["puntos"][1]


@pytest.mark.parametrize("q", [{"metodo": "edad", "edad": 27}, {"metodo": "edad", "edad": 63},
                               {"metodo": "reserva", "fc_max": 187, "fc_reposo": 53}, {"metodo": "reserva", "fc_max": 171, "fc_reposo": 66}])
def test_la_calculadora_responde_lo_del_motor_y_no_guarda(web_ctx, q):
    cl = sesion(web_ctx)
    uid = uid_de(web_ctx, "a@x.com")
    with web_ctx.sesiones() as db:
        antes = db.get(Ajustes, uid)
        antes = antes and antes.config
    r = cl.get("/aprende/calcular/zonas", params=q)
    assert r.status_code == 200 and r.headers["cache-control"] == "no-store"
    assert r.json() == {"errores": {}, "zonas": _motor(**q)}
    with web_ctx.sesiones() as db:
        despues = db.get(Ajustes, uid)
        assert (despues and despues.config) == antes
        assert db.scalar(sa.select(sa.func.count()).select_from(Lectura)) == 0


def test_la_calculadora_valida_pide_sesion_y_sirve_con_garmin(web_ctx):
    assert web_ctx.cliente().get("/aprende/calcular/zonas", params={"metodo": "edad", "edad": 30}).headers["location"] == "/entrar"
    cl = sesion(web_ctx)
    mal = cl.get("/aprende/calcular/zonas", params={"metodo": "reserva", "fc_max": "90", "fc_reposo": ""}).json()
    assert mal["zonas"] == [] and set(mal["errores"]) == {"fc_max", "fc_reposo"}
    assert "entre 120 y 230" in mal["errores"]["fc_max"]
    with web_ctx.sesiones() as db:   # con zonas de Garmin «Mis zonas» es de solo lectura, pero la calculadora sigue calculando
        db.add(DatoGarmin(usuario_id=uid_de(web_ctx, "a@x.com"), tipo="zonas", clave="actual",
                          contenido=[{"sport": "DEFAULT", "maxHeartRateUsed": 190, **{f"zone{i}Floor": 90 + 15 * i for i in range(1, 6)}}]))
        db.commit()
    assert cl.get("/aprende/calcular/zonas", params={"metodo": "edad", "edad": 40}).json()["zonas"] == _motor("edad", edad=40)


# --- «Cómo se arma tu plan» e «Ir más rápido» ---

def test_plan_y_rapido_tienen_sus_lecturas_con_dibujo_propio(web_ctx):
    por_id = {t["id"]: t["lecturas"] for t in aprende.temas()}
    assert [a["slug"] for a in por_id["plan"]] == ["zona-2", "semana", "volumen", "tendones", "long-run"]
    assert [a["slug"] for a in por_id["rapido"]] == ["vo2max", "calidad"]
    assert [a["interactivo"] for a in por_id["plan"] + por_id["rapido"]] == ["reparto", None, None, "tendones", None, "intervalos", None]
    tokens = set(re.findall(r"(--[a-z0-9-]+)\s*:", (aprende.ROOT / "site" / "tokens.css").read_text(encoding="utf-8")))
    cl = sesion(web_ctx)
    for a in por_id["plan"] + por_id["rapido"]:
        assert a["publicado"]
        svg = (aprende.CARPETA / "dibujos" / f"{a['slug']}.svg").read_text(encoding="utf-8")
        usadas = set(re.findall(r"var\((--[a-z0-9-]+)\)", svg))
        assert usadas and usadas <= tokens and not re.search(r"#[0-9a-fA-F]{3,8}\b|rgba?\(|hsla?\(", svg)
        pagina = cl.get(f"/aprende/{a['slug']}")
        assert pagina.status_code == 200 and "<svg" in pagina.text and "En tu plan" in pagina.text


def test_las_cifras_del_plan_son_las_del_motor():
    """Si cambian los umbrales del motor v6, estas lecturas hay que reescribirlas."""
    u = motor_v6.UMBRALES
    pct = lambda x: round(100 * x)
    vol = aprende.articulo("volumen")
    texto = " ".join(p for s in vol["secciones"] for p in s["parrafos"] + s["lista"])
    piso, tope = PISO_NIVEL, u["tope_semana_min"]
    assert f"un mínimo: {piso['empezando']}, {piso['base']} y {piso['corredor']} minutos" in texto
    assert f"hasta un {pct(u['progresion_pct'])} % más" in texto
    assert f"es {tope['empezando']} minutos en «Empezando», {tope['base']} en «Base» y {tope['corredor']} en «Corredor»" in texto
    assert f"del {100 + pct(u['sesion_pct'])} % de la más larga" in texto
    assert (u["ciclo"], u["ciclo_mayor"], u["mayor_edad"], u["intensos_dias"]) == (4, 3, 50, 3)
    assert f"bajas un {pct(1 - u['descarga_pct'])} %" in texto and f"baja un {pct(1 - u['descarga_pct_mayor'])} %" in texto
    larga = aprende.articulo("long-run")["en_tu_plan"]
    r, t, c = u["larga_reparto"], u["tope_larga_min"], u["tope_larga_carrera"]
    assert f"cerca del {pct(r[2])} % de la semana con dos días, {pct(r[3])} % con tres, {pct(r[4])} % con cuatro y {pct(r[5])} % con cinco" in larga
    assert f"son {t['empezando']} minutos en «Empezando», {t['base']} en «Base» y {t['corredor']} en «Corredor»" in larga
    assert f"{c[5]} para 5 km, {c[10]} para 10, {c[21]} para 21 y {c[42]} para 42" in larga
    assert f"trote seguido más {u['tope_larga_base_sin_calidad']} minutos (o de {u['tope_larga_base_sin_calidad_min']}" in larga
    nivel = u["calidad_tope_nivel"]
    assert f"{pct(nivel['base'])} % de la semana en Base y del {pct(nivel['corredor'])} % en Corredor" in aprende.articulo("zona-2")["en_tu_plan"]
    calidad = aprende.articulo("calidad")["en_tu_plan"]
    assert f"la {CALIDAD_DESDE_DEFECTO['base']} en Base y la {CALIDAD_DESDE_DEFECTO['corredor']} en Corredor" in calidad


@pytest.mark.parametrize("nivel,desde,semana", [("corredor", 2, 10), ("base", 4, None)])
def test_cuando_salen_los_intervalos_en_un_plan_de_12_semanas(nivel, desde, semana):
    """Lo que cuenta «VO2 máx e intervalos»: 5 o 6 × 2' en Z4; Corredor desde la semana 10, Base no llega."""
    plan = motor_v6.generar_v6({"nivel": nivel, "dias": 3, "meta": "velocidad", "inicio": "2026-11-30", "inicio_minutos": 120,
                                "calidad_desde": desde})
    con = [(w["n"], s) for w in plan["weeks"] for s in w["sessions"] if s.get("calidad_tipo") == "intervalos"]
    assert (con[0][0] if con else None) == semana
    for _, s in con:
        bloque = next(p for p in s["steps"] if p["kind"] == "repeat")
        assert bloque["times"] in (5, 6) and [(p["minutes"], p["zone"]) for p in bloque["steps"]] == [(2, "Z4"), (2, "Z2")]
        assert s["steps"][0]["minutes"] == motor_v6.CALENTAR_MIN


# --- «Cuidarte» y «Tu carrera» ---

def test_el_indice_son_las_21_lecturas_de_la_tabla():
    assert {t["id"]: [a["slug"] for a in t["lecturas"]] for t in aprende.temas()} == {
        "empieza": ["primera-vez", "trote-caminata", "ir-despacio", "dolor"],
        "zonas": ["zonas", "zonas-garmin", "zonas-calcular", "reloj-pulso"],
        "plan": ["zona-2", "semana", "volumen", "tendones", "long-run"],
        "rapido": ["vo2max", "calidad"],
        "cuidarte": ["semaforo", "fuerza", "correr-y-pesas", "calor"],
        "carrera": ["carrera", "dia-carrera"]}
    assert len(aprende.slugs()) == 21


def test_cuidarte_y_carrera_tienen_dibujo_propio(web_ctx):
    por_id = {t["id"]: t["lecturas"] for t in aprende.temas()}
    lecturas = por_id["cuidarte"] + por_id["carrera"]
    assert [a["interactivo"] for a in lecturas] == [None, "fuerza", None, "calor", None, "dia"]
    tokens = set(re.findall(r"(--[a-z0-9-]+)\s*:", (aprende.ROOT / "site" / "tokens.css").read_text(encoding="utf-8")))
    cl = sesion(web_ctx)
    for a in lecturas:
        svg = (aprende.CARPETA / "dibujos" / f"{a['slug']}.svg").read_text(encoding="utf-8")
        usadas = set(re.findall(r"var\((--[a-z0-9-]+)\)", svg))
        assert usadas and usadas <= tokens and not re.search(r"#[0-9a-fA-F]{3,8}\b|rgba?\(|hsla?\(", svg)
        pagina = cl.get(f"/aprende/{a['slug']}")
        assert pagina.status_code == 200 and "<svg" in pagina.text and "En tu plan" in pagina.text


def test_el_semaforo_viejo_redirige(web_ctx):
    r = sesion(web_ctx).get("/aprende/recuperacion")
    assert r.status_code == 301 and r.headers["location"] == "/aprende/semaforo"


def _texto(slug):
    a = aprende.articulo(slug)
    return " ".join([p for s in a["secciones"] for p in s["parrafos"] + s["lista"]] + a["puntos"] + [a["en_tu_plan"]])


def test_el_semaforo_cuenta_lo_que_hace_el_motor():
    """Si cambian los umbrales o las reglas del semáforo, esta lectura hay que reescribirla."""
    u = yaml.safe_load((aprende.ROOT / "dashboard" / "defaults.yaml").read_text(encoding="utf-8"))["umbrales"]
    assert (u["rhr_tolerance_bpm"], u["sleep_min_hours"], u["done_ratio"]) == (4, 6.5, 0.7)
    texto = _texto("semaforo")
    assert "más de 4 latidos" in texto and "7 días anteriores" in texto and "menos de 6 horas y media" in texto and "70 %" in texto

    def color(*estados, hrv_baja=False):
        sigs = {k: {"estado": e} for k, e in zip(("hrv", "rhr", "sueno"), estados)}
        sigs["hrv"]["hrv_baja"] = hrv_baja
        return recuperacion.traffic_light(sigs, None)["color"]
    assert [color("ok", "ok", "sin_dato"), color("fuera", "ok", "ok"), color("ok", "fuera", "fuera"),
            color("fuera", "ok", "ok", hrv_baja=True), color(*["sin_dato"] * 3)] == ["verde", "amarillo", "rojo", "rojo", "sin_datos"]


def test_la_fuerza_sola_no_activa_el_aviso_de_dia_intenso():
    cats = {c["id"]: c["intensa"] for c in yaml.safe_load((aprende.ROOT / "dashboard" / "defaults.yaml").read_text(encoding="utf-8"))["categorias"]}
    assert cats["hiit"] and not cats["fuerza"]
    assert "Una sesión de fuerza, por sí sola, no activa ese aviso" in aprende.articulo("correr-y-pesas")["en_tu_plan"]


def test_las_cifras_de_la_carrera_son_las_del_motor():
    t = motor_v6.UMBRALES["taper"]
    assert t == {5: [0.60], 10: [0.80, 0.55], 21: [0.75, 0.50], 42: [0.80, 0.60, 0.45]}
    texto = aprende.articulo("carrera")["en_tu_plan"]
    assert "cerca del 60 %" in texto and "80 y 55 %" in texto and "75 y 50 %" in texto and "80, 60 y 45 %" in texto


def test_calor_y_pogos_dicen_lo_importante_sin_botones(web_ctx):
    a = aprende.articulo("calor")
    urgencia = a["secciones"][0]
    junto = " ".join(urgencia["parrafos"])
    assert "urgencia" in urgencia["titulo"] and "llamen a emergencias" in junto and "confusión" in junto
    t = sesion(web_ctx).get("/aprende/calor").text
    assert t.count("llama a emergencias") >= 2   # también en las notas, que sin JS se leen como lista
    for slug in ("fuerza", "dia-carrera"):
        texto = _texto(slug)
        assert "2 o 3 tandas de 30 a 60 segundos" in texto and "sin dolor" in texto and "antes de correr" in texto.lower()



# --- Inglés ---

def _crudo(idioma, slug):
    return yaml.safe_load((aprende.CARPETA / idioma / f"{slug}.yaml").read_text(encoding="utf-8"))


def _cifras(texto):
    """Las cifras de un texto, sin importar el formato: «18 mil» = «18,000» y «1700» = «1,700»."""
    texto = re.sub(r"(\d+) mil\b", r"\g<1>000", re.sub(r"(?<=\d),(?=\d{3}\b)", "", str(texto)))
    return sorted(re.findall(r"\d+(?:\.\d+)?", texto))


def _hojas(x, ruta=()):
    if isinstance(x, dict):
        for k, v in x.items():
            yield from _hojas(v, (*ruta, k))
    elif isinstance(x, list):
        for i, v in enumerate(x):
            yield from _hojas(v, (*ruta, i))
    else:
        yield ruta, x


def test_cada_lectura_tiene_su_ingles_y_no_sobra_ninguno():
    assert sorted(aprende.slugs_todos("en")) == sorted(SLUGS)
    assert [t["id"] for t in aprende.temas("en")] == [t["id"] for t in aprende.temas()]
    crudo = yaml.safe_load((aprende.CARPETA / "temas.yaml").read_text(encoding="utf-8"))["temas"]
    assert [t["titulo"] for t in aprende.temas("en")] == [t["titulo_en"] for t in crudo]


@pytest.mark.parametrize("slug", SLUGS)
def test_el_ingles_tiene_la_misma_forma_y_las_mismas_cifras(slug):
    es, en = _crudo("es", slug), _crudo("en", slug)
    # solo textos: los metadatos salen del español
    assert set(en) == set(es) & {"titulo", "resumen", "puntos", "secciones", "en_tu_plan", "mito", "fuentes"}
    h_es, h_en = dict(_hojas({k: es[k] for k in en})), dict(_hojas(en))
    assert set(h_es) == set(h_en)   # mismas secciones y mismo número de puntos, párrafos, renglones y fuentes
    for ruta, texto in h_es.items():
        assert h_en[ruta].strip() and _cifras(h_en[ruta]) == _cifras(texto), (ruta, texto, h_en[ruta])
    a, b = aprende.articulo(slug), aprende.articulo(slug, "en")
    assert (a["idioma"], b["idioma"]) == ("es", "en") and a["titulo"] != b["titulo"]
    for k in ("slug", "minutos", "interactivo", "importante", "publicado", "actualizado", "reemplaza"):
        assert a[k] == b[k], k


def test_los_dibujos_en_ingles_son_la_misma_figura_con_otro_texto():
    sin_texto = lambda svg: re.sub(r"(<text\b[^>]*>)[^<]*", r"\1", svg)
    carpeta = aprende.CARPETA / "dibujos"
    for ruta in sorted(carpeta.glob("*.svg")):
        es = ruta.read_text(encoding="utf-8")
        palabras = [t for t in re.findall(r"<text\b[^>]*>([^<]*)", es) if not re.fullmatch(r"Z\d", t)]
        en = carpeta / "en" / ruta.name
        assert en.is_file() is bool(palabras), ruta.name
        if palabras:
            assert sin_texto(en.read_text(encoding="utf-8")) == sin_texto(es), ruta.name
            assert not re.search(r"[áéíóúñ¿«»]", en.read_text(encoding="utf-8")), ruta.name
    assert {p.name for p in (carpeta / "en").glob("*.svg")} <= {p.name for p in carpeta.glob("*.svg")}
    assert "jog" in aprende.articulo("primera-vez", "en")["dibujo"] and "trotas" in aprende.articulo("primera-vez")["dibujo"]


def test_las_pantallas_salen_en_ingles(web_ctx, monkeypatch):
    monkeypatch.setattr(aprende.calculo, "calcular_base", _zonas_falsas({}))
    cl = sesion(web_ctx)
    cl.cookies.set("idioma", "en")
    indice = cl.get("/aprende").text
    assert "only available in Spanish" not in indice and "0 of 21 read" in indice
    for t in aprende.temas("en"):
        assert t["titulo"] in indice
    nombres = ("Videbæk", "González-Alonso", "Muñoz", "Tønnessen", "Esteve-Lanao", "Milanović", "Ahí la Llevas")
    for slug in SLUGS:
        assert aprende.articulo(slug, "en")["titulo"] in indice
        pagina = cl.get(f"/aprende/{slug}")
        assert pagina.status_code == 200 and "only available in Spanish" not in pagina.text
        cuerpo = re.search(r"<article.*?</article>", pagina.text, re.S).group(0)
        for n in nombres:
            cuerpo = cuerpo.replace(n, "")
        assert "In your plan" in cuerpo and not re.findall(r".{20}[áéíóúñ¿¡«»].{20}", cuerpo), slug
    siguiente = aprende.articulo(aprende.slugs()[1], "en")["titulo"]
    assert f"Next article: {siguiente}" in cl.get(f"/aprende/{aprende.slugs()[0]}").text


def test_leida_no_cambia_con_el_idioma(web_ctx):
    cl = sesion(web_ctx)
    post_leida(cl, "zonas", "si")
    cl.cookies.set("idioma", "en")
    assert "Read · Unmark" in cl.get("/aprende/zonas").text and "1 of 21 read" in cl.get("/aprende").text


def test_sin_traduccion_o_rota_cae_al_espanol(web_ctx, tmp_path, monkeypatch):
    copia = tmp_path / "aprende"
    shutil.copytree(aprende.CARPETA, copia)
    (copia / "en" / "volumen.yaml").unlink()
    (copia / "en" / "dolor.yaml").write_text("titulo: [sin cerrar", encoding="utf-8")
    (copia / "en" / "semana.yaml").write_text("resumen: no title", encoding="utf-8")
    (copia / "en" / "calor.yaml").write_text("titulo: A\nresumen: B\nsecciones: [texto]", encoding="utf-8")
    (copia / "dibujos" / "en" / "long-run.svg").unlink()
    caches = (aprende.articulo, aprende.temas, aprende._dibujo)
    monkeypatch.setattr(aprende, "CARPETA", copia)
    for c in caches:
        c.cache_clear()
    try:
        cl = sesion(web_ctx)
        cl.cookies.set("idioma", "en")
        indice = cl.get("/aprende")
        assert indice.status_code == 200 and "only available in Spanish for now" in indice.text
        for slug in ("volumen", "dolor", "semana", "calor"):
            r = cl.get(f"/aprende/{slug}")
            assert r.status_code == 200 and aprende.articulo(slug)["titulo"] in r.text, slug
            assert "only available in Spanish for now" in r.text and aprende.articulo(slug, "en")["idioma"] == "es"
        a = aprende.articulo("long-run", "en")   # sin su dibujo en inglés, el texto en inglés con el dibujo original
        assert a["idioma"] == "en" and "larga y suave" in a["dibujo"]
    finally:
        monkeypatch.undo()
        for c in caches:
            c.cache_clear()


@pytest.mark.parametrize("slug,clave", [
    ("primera-vez", "plan.repetir_t"), ("trote-caminata", "pn.nivel.empezando"), ("dolor", "plan.enfermo_t"), ("dolor", "plan.ya_bien"),
    ("dolor", "plan.repetir_t"), ("zonas", "nav.zonas"), ("zonas-garmin", "sitio.sync.boton"), ("zonas-garmin", "sitio.aviso.entendido"),
    ("zonas-calcular", "nav.zonas"), ("zona-2", "pn.nivel.corredor"), ("semaforo", "sitio.rec.titulo"), ("vo2max", "pn.o_velocidad"),
    ("fuerza", "web.manual.t.gimnasio"), ("fuerza", "motor.tipo.strength_training"), ("carrera", "plan.carrera_paso_t")])
def test_en_ingles_los_nombres_son_los_de_la_app(slug, clave):
    nombre = i18n.t(clave, "en").split(":")[0]
    textos = " ".join(str(v) for _, v in _hojas(_crudo("en", slug)))
    assert nombre in textos and i18n.t(clave, "es").split(":")[0] in " ".join(str(v) for _, v in _hojas(_crudo("es", slug)))


def test_en_ingles_las_advertencias_siguen():
    def junto(slug):
        return " ".join(str(v) for _, v in _hojas(_crudo("en", slug)))
    assert junto("calor").count("call emergency services") >= 3
    assert "call emergency services" in junto("dolor") and "call emergency services" in junto("dia-carrera")
    cat = i18n.cargar("en")
    assert "call emergency services" in cat["aprende.calor.golpe_n"] and "call emergency services" in cat["aprende.calor.nota"]
    assert not any(re.search(r"\b911\b", junto(s)) for s in SLUGS)
    assert aprende.articulo("tendones", "en")["titulo"] in junto("fuerza")


def test_los_textos_de_aprende_traen_las_mismas_cifras_en_los_dos_idiomas():
    es, en = i18n.cargar("es"), i18n.cargar("en")
    for clave in (k for k in es if k.startswith("aprende.")):
        assert _cifras(en[clave]) == _cifras(es[clave]), clave
