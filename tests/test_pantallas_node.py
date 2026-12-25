"""Red de pruebas: cada pantalla del sitio se pinta en node con el `data.json` y las respuestas reales de la app de pruebas
(cuentas inventadas como las de /admin), y no debe tronar. Corre `site/index.html` entero (tests/dom_sitio.js: un DOM mínimo con
`fetch` servido desde lo capturado aquí); falla con cualquier excepción, promesa rota o `console.error`.

Casos: (a) cuenta recién creada, (b) con datos y plan en curso, (c) con viaje personal en camino, (d) en un grupo con viaje de
grupo, (e) sin plan con grupo, (f) con carrera y récord recientes, (g) plan terminado, (h) lunes con «Tu semana»."""
import json
import re
import shutil
import subprocess
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

from ayudas import csrf_de, post_grupos
from dashboard.construir.sleep_card import sleep_card
from web import auth, datos_prueba
from web.modelos import Consentimiento, DatoGarmin, Grupo, MiembroGrupo, Noche, Premio, RestingHeartRate, Usuario
from web.privacidad import VERSION_AVISO

SITE = Path(__file__).resolve().parent.parent / "site"
DOM = Path(__file__).resolve().parent / "dom_sitio.js"
HOY = datetime(2026, 11, 25, 18, 0, tzinfo=timezone.utc)   # miércoles de la semana 4 del plan inventado
pytestmark = pytest.mark.skipif(not shutil.which("node"), reason="sin node")

AVISOS_SOLOS = {"POST /api/grupos/N/chat/leido"}   # lo único que el sitio manda solo al pintar
FUERA = ["#hoy", "#plan", "#progreso", "#progreso/cuerpo", "#ayuda"]


class Mundo:
    """Una cuenta de prueba con sesión (y, si se pide, un grupo con más gente) dentro de la app de pruebas."""

    def __init__(self, ctx):
        self.ctx = ctx
        ctx.app.state.reloj = lambda: HOY
        self.gid = None
        self.personas = []   # los demás del grupo: su perfil también se pide

    def persona(self, nombre, con_datos=False, **campos):
        with self.ctx.sesiones() as db:
            u = Usuario(correo=f"{nombre.lower()}@prueba.test", nombre=nombre, apellido="Prueba", **campos)
            db.add(u)
            db.flush()
            db.add(Consentimiento(usuario_id=u.id, version_aviso=VERSION_AVISO))
            if con_datos:
                datos_prueba.llenar(db, u, "constante", set(datos_prueba.PARTES), HOY.date(), "Prueba")
            db.commit()
            uid = u.id
            token = auth.crear_sesion(db, u)
        cl = self.ctx.cliente()
        cl.cookies.set(auth.COOKIE_SESION, token)
        return uid, cl

    def con(self, uid, hacer, *args):
        with self.ctx.sesiones() as db:
            hacer(db, db.get(Usuario, uid), HOY.date(), *args)

    def grupo(self, admin_uid, *otros):
        with self.ctx.sesiones() as db:
            g = Grupo(nombre="Los Fieras")
            db.add(g)
            db.flush()
            for i, uid in enumerate((admin_uid, *otros)):
                db.add(MiembroGrupo(grupo_id=g.id, usuario_id=uid, rol="admin" if i == 0 else "miembro"))
            db.commit()
            self.gid = g.id

    def corre(self, uid, dia, km, clave):
        with self.ctx.sesiones() as db:
            db.add(DatoGarmin(usuario_id=uid, tipo="actividad", clave=clave,
                              contenido={"startTimeLocal": f"2026-11-{dia:02d}T07:00:00", "activityType": {"typeKey": "running"}, "distance": km * 1000, "duration": 1800}))
            db.commit()

    @staticmethod
    def viaje(cl, ruta="progreso"):
        assert cl.post("/api/viaje/elegir", data={"csrf": csrf_de(cl.get("/grupos/nuevo").text), "pais": "yucatan", "ruta": ruta}).status_code == 200

    def viaje_de_grupo(self, cl, ruta="progreso"):
        r = cl.post(f"/api/grupos/{self.gid}/viaje/elegir", data={"csrf": csrf_de(cl.get("/grupos/nuevo").text), "pais": "yucatan", "ruta": ruta})
        assert r.status_code == 200

    def capturar(self, cl):
        """Las respuestas reales (GET) que el sitio pide: se sirven tal cual al `fetch` de node."""
        urls = ["/data.json", "/api/viaje", "/api/monito", "/api/sync", "/api/grupos", "/api/invitaciones", "/api/actividades?tipo=todas"]
        for g in ([self.gid] + getattr(self, "otros", []) if self.gid else []):
            urls += [f"/api/grupos/{g}", f"/api/grupos/{g}/viaje", f"/api/grupos/{g}/chat?previa=1", f"/api/grupos/{g}/chat",
                     f"/api/juntos/feed?grupo={g}&solo=run_walk", f"/api/juntos/feed?grupo={g}&solo=run"]
        urls += [f"/api/juntos/persona/{p}" for p in self.personas]
        out = {}
        for u in urls:
            r = cl.get(u)
            if r.status_code == 200 and "json" in r.headers.get("content-type", ""):
                out[u] = r.json()
        assert "/data.json" in out
        return out


def pintar(respuestas, rutas, espera=None, espera_no=None, cuenta=None, guion=None):
    """Corre el sitio en node con esas respuestas y recorre `rutas`; devuelve lo que vio (errores, pantallas, GET sin respuesta)."""
    entrada = {"respuestas": respuestas, "rutas": rutas, "espera": espera or {}, "esperaNo": espera_no or {}, "cuenta": cuenta or {}, "idioma": "es-MX", "guion": guion,
               "i18n": {i: json.loads((SITE / "i18n" / f"{i}.json").read_text(encoding="utf-8")) for i in ("es", "en")}}
    r = subprocess.run(["node", str(DOM)], input=json.dumps(entrada), capture_output=True, text=True, timeout=60, cwd=str(SITE.parent))
    assert r.returncode == 0, r.stderr[-2000:]
    return json.loads(r.stdout.strip().splitlines()[-1])


def exigir(res, rutas):
    assert res["errores"] == [], "\n".join(res["errores"])[:3000]
    assert not res["appOculta"], "el sitio se quedó en la pantalla de error"
    # cada pantalla pedida pinta algo (una sección visible con contenido)
    for p in res["pantallas"]:
        assert p["visibles"] and sum(p["texto"]) > 0, p
    # el sitio no pidió nada que la app de pruebas no pudiera contestar (los POST de botones no se tocan aquí)
    assert res["faltan"] == [], res["faltan"]
    assert {re.sub(r"/\d+/", "/N/", x) for x in res["posts"]} <= AVISOS_SOLOS, res["posts"]
    assert [p["ruta"] for p in res["pantallas"]] == rutas
    # lo que cada pantalla con datos debe traer a la vista (no basta con que no truene: que no se quede vacía o en «error»)
    assert {(p["ruta"], k): v for p in res["pantallas"] for k, v in p["hay"].items()} == {(p["ruta"], k): True for p in res["pantallas"] for k in p["hay"]}


def caso_a(web_ctx):
    m = Mundo(web_ctx)
    _, cl = m.persona("Nueva")
    assert cl.get("/data.json").json()["ui"]["sin_grupo"] is True
    return m, cl, FUERA + ["#viaje"], {"#viaje": {"sin_grupo": ".sn-sin-grupo", "tu_viaje": ".tv-mono"}}   # no group: Tu viaje and the join-or-create card


def caso_b(web_ctx):
    m = Mundo(web_ctx)
    _, cl = m.persona("Datos", con_datos=True)
    return m, cl, FUERA + ["#progreso/viaje", "#actividades"], {"#hoy": {"my_activities": ".ma-card .ma-b"}, "#actividades": {"rows": ".ma-meses .ma-b"}}


def caso_c(web_ctx):
    m = Mundo(web_ctx)
    uid, cl = m.persona("Viaja", con_datos=True)
    m.viaje(cl)
    m.corre(uid, 24, 5.0, "v1")
    with web_ctx.sesiones() as db:   # premios ganados en Yucatán: dos bailes y la mascota sin elegir (se pinta «Elige tu compañero»)
        db.add_all(Premio(usuario_id=uid, zona="yucatan", clave=c, fecha=HOY.date(), avisado=True) for c in ("baile1", "baile2", "mascota"))
        db.commit()
    return m, cl, FUERA + ["#progreso/viaje", "#monito"], {"#progreso/viaje": {"mapa": ".v-mapa", "vida": ".mv-strip"}, "#monito": {"cosas": ".mm-cosa, [class*=mm-]", "bailes": ".mm-baile-b", "elige": ".mm-elige .mm-op svg"}}


def caso_d(web_ctx):
    m = Mundo(web_ctx)
    uid, cl = m.persona("Ana", con_datos=True)
    bid, cb = m.persona("Beto")
    m.grupo(uid, bid)
    m.personas = [bid]
    m.corre(uid, 23, 6.0, "g1")
    m.corre(bid, 24, 5.0, "g2")
    m.viaje_de_grupo(cl)
    with web_ctx.sesiones() as db:   # Yucatán prizes: a dance and a chosen pet for the viewer, a dance for Beto (the group monitos and maps carry them)
        db.add_all([Premio(usuario_id=uid, zona="yucatan", clave=c, fecha=HOY.date(), avisado=True, eleccion="flamenco" if c == "mascota" else None) for c in ("baile1", "mascota")]
                   + [Premio(usuario_id=bid, zona="yucatan", clave=c, fecha=HOY.date(), avisado=True, eleccion="iguana" if c == "mascota" else None) for c in ("baile2", "mascota")])
        db.commit()
    assert post_grupos(cb, f"/api/grupos/{m.gid}/chat", texto="¿Salimos mañana?").status_code == 200
    assert post_grupos(cb, f"/api/grupos/{m.gid}/chat", texto=f"@{{{uid}}} ¿vienes?").status_code == 200   # mención: el chat la resalta
    g = m.gid
    return m, cl, FUERA + ["#juntos", f"#juntos/{g}", f"#juntos/{g}/viaje", f"#juntos/{g}/chat", f"#juntos/{g}/corridas", f"#juntos/persona/{bid}", "#viaje"], {
        "#viaje": {"chat_chico": ".chat-chico", "mapa_sin_monitos": ".sn-viaje .viaje-ruta .vr-dib.vr-sin", "monitos_del_grupo": ".sn-panel .gm-todos .gm-uno"}, "#juntos": {"grupo": ".card"}, f"#juntos/{g}/viaje": {"mapa": ".v-mapa"}, f"#juntos/{g}/chat": {"mensaje": ".chat-burbuja, .burbuja, [class*=burbuja]", "mencion": ".cb-texto .chat-mencion.chat-mencion-tu"},
        f"#juntos/persona/{bid}": {"reportar_y_bloquear_persona": ".acciones.ancha .boton"}}


def caso_e(web_ctx):
    m = Mundo(web_ctx)
    uid, cl = m.persona("Sencillo")
    bid, _ = m.persona("Beto")
    m.grupo(uid, bid)
    m.corre(bid, 24, 5.0, "s1")
    m.viaje_de_grupo(cl)
    return m, cl, ["#viaje", "#viaje/mio", f"#juntos/{m.gid}", f"#juntos/{m.gid}/viaje", "#ayuda"], {
        "#viaje/mio": {"mapa": ".v-mapa"}, f"#juntos/{m.gid}/viaje": {"mapa": ".v-mapa"}}


def caso_f(web_ctx):
    m = Mundo(web_ctx)
    uid, cl = m.persona("Carrera", con_datos=True)
    m.con(uid, datos_prueba.nueva_carrera)
    m.con(uid, datos_prueba.nuevo_record)
    return m, cl, FUERA + ["#progreso?carrera"], {"#hoy": {"resultado": ".carrera"}}


def caso_g(web_ctx):
    m = Mundo(web_ctx)
    uid, cl = m.persona("Termina", con_datos=True)
    m.con(uid, datos_prueba.termina_plan)
    return m, cl, FUERA, {}


def caso_h(web_ctx):
    """Lunes: «Tu semana» (la que acaba de terminar) reemplaza a «Semana pasada» (con la barra nueva, arriba de Viajes)."""
    m = Mundo(web_ctx)
    _, cl = m.persona("Lunes", con_datos=True)
    web_ctx.app.state.reloj = lambda: datetime(2026, 11, 30, 18, 0, tzinfo=timezone.utc)
    d = cl.get("/data.json").json()["hoy"]
    assert d["tu_semana"]["inicio"] == d["semana_pasada"]["inicio"]
    return m, cl, ["#viaje"], {"#viaje": {"tu_semana": ".tu-semana"}}   # esta cuenta tiene el interruptor: Tu semana va arriba de Viajes


def caso_i(web_ctx):
    """Barra Viajes | Entreno (interruptor): con plan, #viaje y los cuatro segmentos de Entreno; el segmento activo sigue a la ruta."""
    m = Mundo(web_ctx)
    _, cl = m.persona("Entrena", con_datos=True)
    m.viaje(cl)
    return m, cl, ["#viaje", "#hoy", "#plan", "#progreso", "#progreso/cuerpo", "#juntos", "#progreso/viaje", "#viaje/mio", "#viaje/mio/pasaporte"], {"#viaje": {"saludo": ".hoy-fila-mas .hoy-linea", "linea": ".hoy-linea"}, "#viaje/mio": {"mapa": ".v-mapa", "nivel": "#v-nivel-pas"}}


def caso_j(web_ctx):
    """Con interruptor y sin plan ni actividades: sin barra, y Hoy, Plan y Progreso acaban en #viaje."""
    m = Mundo(web_ctx)
    _, cl = m.persona("SoloViaja")
    return m, cl, ["#viaje", "#hoy", "#plan", "#progreso"], {}


def caso_k(web_ctx):
    """Selector de grupos de Viajes (tarjetitas): dos grupos y Tu viaje (3 pastillas, una sola tarjeta de grupo a la vez)."""
    m = Mundo(web_ctx)
    uid, cl = m.persona("Pastillas", con_datos=True)
    bid, _ = m.persona("Beto")
    m.viaje(cl)
    m.grupo(uid, bid)
    m.g1 = m.gid
    m.otros = [m.g1]
    m.grupo(uid, bid)
    m.g2 = m.gid
    return m, cl, ["#viaje", f"#viaje/g/{m.g2}", f"#viaje/g/{m.g1}", "#viaje/g/99999", "#viaje/tu", "#viaje/mio", "#viaje/mio/pasaporte", f"#juntos/{m.g1}"], {}


def caso_o(web_ctx):
    """Llegada L2: tu viaje llegó con un premio ganado ese día: Viajes pone el minimapa arriba del monito grande y todo se pinta."""
    m = Mundo(web_ctx)
    uid, cl = m.persona("Llega", con_datos=True)
    m.viaje(cl)
    m.corre(uid, 25, 36.0, "v1")
    with web_ctx.sesiones() as db:
        db.add(Premio(usuario_id=uid, zona="yucatan", clave="baile1", fecha=HOY.date(), avisado=True))
        db.commit()
    assert cl.get("/data.json").json()["ui"]["viaje"]["llegada"]["premios"][0]["clave"] == "baile1"
    return m, cl, ["#viaje", "#viaje/mio/pasaporte"], {"#viaje": {"mapa": ".sn-viaje .vr-dib", "mono": ".sn-viaje .tv-mono"}}


def caso_p(web_ctx):
    """R5: the walking version: a personal walking trip and a group walking trip (their line «<ruta> · versión caminata»), the passport with
    its walking stamp."""
    m = Mundo(web_ctx)
    uid, cl = m.persona("Camina", con_datos=True)
    bid, _ = m.persona("Beto")
    m.grupo(uid, bid)
    m.personas = [bid]
    m.viaje(cl, "progreso__caminata")
    m.viaje_de_grupo(cl, "izamal__caminata")
    m.corre(uid, 24, 2.0, "w1")
    assert cl.get("/api/viaje").json()["ruta"]["caminata"] is True
    g = m.gid
    return m, cl, ["#viaje", "#viaje/mio", "#viaje/mio/pasaporte", f"#juntos/{g}/viaje"], {
        "#viaje/mio": {"mapa": ".v-mapa", "linea_caminata": ".v-version"}, f"#juntos/{g}/viaje": {"mapa": ".v-mapa", "linea_caminata": ".v-version"}}


def caso_q(web_ctx):
    """R5: no trip yet: the route picker with the «Corriendo | Caminando» selector (personal and group)."""
    m = Mundo(web_ctx)
    uid, cl = m.persona("Elige", con_datos=True)
    bid, _ = m.persona("Beto")
    m.grupo(uid, bid)
    m.personas = [bid]
    return m, cl, ["#viaje/mio", f"#juntos/{m.gid}/viaje"], {"#viaje/mio": {"selector": "#v-version"}, f"#juntos/{m.gid}/viaje": {"selector": "#v-version"}}


def caso_l(web_ctx):
    """El sitio del coach (/a/<id>): sin Viajes, sin pestañas; Entreno (Semana, Plan, Progreso, Cuerpo) con su segmento, y #viaje, #juntos o #monito caen en Hoy."""
    from web.modelos import Coach
    m = Mundo(web_ctx)
    atleta, _ = m.persona("Atleta", con_datos=True)
    cid, cl = m.persona("Coach")
    with web_ctx.sesiones() as db:
        db.add(Coach(atleta_id=atleta, coach_id=cid))
        db.commit()
    r = cl.get(f"/a/{atleta}/data.json")
    assert r.status_code == 200 and r.json()["ui"]["coach"] and "entreno" not in r.json()["ui"]
    capturado = m.capturar
    m.capturar = lambda c: {**capturado(c), "/data.json": r.json()}   # el sitio del coach pide data.json relativo a /a/<id>/
    return m, cl, ["#hoy", "#plan", "#progreso", "#progreso/cuerpo", "#ayuda", "#viaje", "#juntos", "#viaje/mio", "#monito"], {}


def caso_m(web_ctx):
    """Cuenta en millas (U3): con datos, plan y viaje; todas las pantallas de Entreno se pintan y data.json trae ui.distancia = mi."""
    m = Mundo(web_ctx)
    _, cl = m.persona("Millas", con_datos=True, unidades="mi")
    m.viaje(cl)
    capturado = m.capturar

    def con_millas(c):
        out = capturado(c)
        assert out["/data.json"]["ui"]["distancia"] == "mi"
        return out
    m.capturar = con_millas
    return m, cl, FUERA + ["#progreso/viaje", "#viaje"], {}


def caso_n(web_ctx):
    """U3: someone invited to a group by search: the invitation card (group, who, [Unirme] [No, gracias]) sits on top of Viajes."""
    from datetime import timedelta
    from web.modelos import InvitacionPersona, ahora
    m = Mundo(web_ctx)
    uid, _ = m.persona("Ana", con_datos=True)
    bid, _ = m.persona("Beto")
    cid, cl = m.persona("Invitada")
    m.grupo(uid, bid)
    with web_ctx.sesiones() as db:
        db.add(InvitacionPersona(grupo_id=m.gid, de_id=uid, para_id=cid, vence=ahora() + timedelta(days=30)))
        db.commit()
    assert [i["grupo"] for i in cl.get("/api/invitaciones").json()["invitaciones"]] == ["Los Fieras"]
    return m, cl, ["#viaje"], {"#viaje": {"invitacion": ".sn-invs .sn-inv", "botones": ".sn-invs .sn-inv .boton"}}


def caso_r(web_ctx):
    """Sim6 F2: «Mientras no estabas» and the month recap «Tu noviembre» (first days of December) sit on top of Viajes."""
    from datetime import date
    from web.modelos import Sello, UsoDiario
    m = Mundo(web_ctx)
    uid, cl = m.persona("Rara", con_datos=True)
    with web_ctx.sesiones() as db:
        db.add(UsoDiario(usuario_id=uid, dia=date(2026, 11, 20), evento="abrir", veces=1))
        db.add(Sello(usuario_id=uid, pais="yucatan", ruta="progreso", clave="p", fecha=date(2026, 11, 25), ultima=date(2026, 11, 25), idas=1))
        db.commit()
    web_ctx.app.state.reloj = lambda: datetime(2026, 12, 2, 18, 0, tzinfo=timezone.utc)
    ui = cl.get("/data.json").json()
    assert ui["ui"]["mientras"]["filas"] and ui["hoy"]["tu_mes"]["titulo"] == "Tu noviembre"
    return m, cl, ["#viaje"], {"#viaje": {"mientras": ".mientras li", "mes": ".tu-mes .card-t"}}


def caso_s(web_ctx):
    """B3: a person with the switch on is on Baja California (ordered trip): the card of Hoy is the piece's line and Tu viaje paints the big map,
    the piece map and the list of stages; walking, in miles, the same."""
    from web import viajes_en_orden
    m = Mundo(web_ctx)
    uid, cl = m.persona("Baja", con_datos=True, unidades="mi")
    with web_ctx.sesiones() as db:
        viajes_en_orden.poner(db, "persona", uid, True)
    csrf = csrf_de(cl.get("/grupos/nuevo").text)
    assert cl.post("/api/viaje/elegir", data={"csrf": csrf, "pais": "baja_california", "ruta": ""}).status_code == 200
    m.corre(uid, 24, 12.0, "b1")
    return m, cl, ["#hoy", "#viaje", "#viaje/mio", "#progreso/viaje"], {
        "#viaje": {"tarjeta": ".viaje-ruta .vr-dib"},
        "#viaje/mio": {"mapa_grande": ".vo-mapa", "etapas": ".vo-etapas .vo-fila", "selector": "#v-pais", "hueco": ".vo-hueco"}}


def caso_t(web_ctx):
    """B3: a group with the switch on is on Baja California: its tab paints the same screen, with who may choose; Hoy shows the group's card."""
    from web import viajes_en_orden
    m = Mundo(web_ctx)
    uid, cl = m.persona("Ana", con_datos=True)
    bid, cb = m.persona("Beto")
    m.grupo(uid, bid)
    m.personas = [bid]
    with web_ctx.sesiones() as db:
        viajes_en_orden.poner(db, "grupo", m.gid, True)
    m.corre(uid, 23, 6.0, "g1")
    r = cl.post(f"/api/grupos/{m.gid}/viaje/elegir", data={"csrf": csrf_de(cl.get("/grupos/nuevo").text), "pais": "baja_california", "ruta": ""})
    assert r.status_code == 200 and r.json()["orden"]["viajes"][0]["activo"] is True
    g = m.gid
    return m, cl, ["#viaje", f"#juntos/{g}/viaje"], {
        "#viaje": {"tarjeta": ".viaje-ruta .vr-dib"}, f"#juntos/{g}/viaje": {"mapa_grande": ".vo-mapa", "etapas": ".vo-etapas .vo-fila"}}


CASOS = {"a_sin_nada": caso_a, "b_con_plan": caso_b, "c_viaje_personal": caso_c, "d_grupo_con_viaje": caso_d,
         "e_sencillo": caso_e, "f_carrera": caso_f, "g_plan_terminado": caso_g, "h_lunes_tu_semana": caso_h,
         "i_barra_viajes": caso_i, "j_barra_sin_entreno": caso_j, "k_pastillas": caso_k, "l_coach": caso_l, "m_millas": caso_m, "n_invitacion": caso_n, "o_llegada": caso_o,
         "p_caminata": caso_p, "q_selector_de_version": caso_q, "r_mientras_y_mes": caso_r, "s_baja_personal": caso_s, "t_baja_grupo": caso_t}


@pytest.mark.parametrize("caso", CASOS)
def test_cada_pantalla_se_pinta_con_datos_reales(web_ctx, caso):
    m, cl, rutas, espera = CASOS[caso](web_ctx)
    no = {"#hoy": {"viaje": ".viaje-ruta", "semana": ".tu-semana"}} if caso == "i_barra_viajes" else None
    if caso == "d_grupo_con_viaje":   # V4: dentro del grupo ya no hay Grupo | Chat; el chat completo tampoco lo lleva
        no = {f"#juntos/{m.gid}/chat": {"segmento": ".segmento.dos"}}
    cuenta = {r: {"pastillas": ".selector-grupos .sg-tarjeta:not(.sg-nuevo)", "grupos": ".sn-viaje .chat-chico", "g2": f'.selector-grupos .sg-tarjeta[data-id="{m.g2}"][aria-selected="true"]', "g1": f'.selector-grupos .sg-tarjeta[data-id="{m.g1}"][aria-selected="true"]', "desp": ".sn-viaje .sn-panel", "abiertos": ".sn-viaje .sn-panel.sn-abierto", "integrantes": ".sn-viaje .sn-panel a.sn-integrantes", "ver_grupo": 'a[href^="#juntos/"]:not(.sn-integrantes):not([href*="/chat"]):not([href*="/viaje"]):not([href*="/corridas"]):not([href*="persona"])', "miembros": ".sn-viaje .sn-panel .gm-uno", "ver": ".sn-viaje .chat-chico .chc-ver[aria-expanded=false]", "caras": ".sn-viaje .viaje-ruta .v-corredor"} for r in rutas} if caso == "k_pastillas" else None
    res = pintar(m.capturar(cl), rutas, espera, no, cuenta)
    exigir(res, rutas)
    if caso == "d_grupo_con_viaje":
        assert not any(v for p in res["pantallas"] for v in p["hayNo"].values()), res["pantallas"]
    if caso == "i_barra_viajes":
        assert not any(v for p in res["pantallas"] for v in p["hayNo"].values()), res["pantallas"]
        vistas = {p["ruta"]: p for p in res["pantallas"]}
        assert all(p["barra"] == ["viajes", "entreno"] for p in vistas.values())
        assert vistas["#viaje"]["segmento"] == [] and vistas["#viaje"]["visibles"] == ["vista-viaje"]
        assert vistas["#hoy"]["segmento"] == ["hoy*", "plan", "progreso", "cuerpo"]
        assert vistas["#plan"]["segmento"] == ["hoy", "plan*", "progreso", "cuerpo"]
        assert vistas["#progreso"]["segmento"] == ["hoy", "plan", "progreso*", "cuerpo"]
        assert vistas["#progreso/cuerpo"]["segmento"] == ["hoy", "plan", "progreso", "cuerpo*"]
        assert vistas["#juntos"]["hash"] == "#viaje" and vistas["#progreso/viaje"]["hash"] == "#viaje/mio"
    if caso == "l_coach":
        vistas = {p["ruta"]: p for p in res["pantallas"]}
        assert all(p["barra"] == [] for p in vistas.values())   # sin pestañas Viajes | Entreno
        assert vistas["#hoy"]["segmento"] == ["hoy*", "plan", "progreso", "cuerpo"] and vistas["#plan"]["segmento"] == ["hoy", "plan*", "progreso", "cuerpo"]
        assert vistas["#progreso"]["segmento"] == ["hoy", "plan", "progreso*", "cuerpo"] and vistas["#progreso/cuerpo"]["segmento"] == ["hoy", "plan", "progreso", "cuerpo*"]
        for r in ("#viaje", "#juntos", "#viaje/mio", "#monito"):   # nunca la pantalla de Viajes: caen en Hoy (con su segmento de Entreno)
            assert vistas[r]["visibles"] == ["vista-hoy"] and vistas[r]["segmento"] == ["hoy*", "plan", "progreso", "cuerpo"], vistas[r]
    if caso == "i_barra_viajes":   # un solo elemento: no hay fila de pastillas
        assert vistas["#viaje"]["hash"] == "#viaje"
    if caso == "k_pastillas":
        v = {p["ruta"]: p for p in res["pantallas"]}
        elegida = [(v[r]["cuenta"]["g1"], v[r]["cuenta"]["g2"]) for r in rutas[:4]]
        assert elegida[1] == (0, 1) and elegida[2] == (1, 0), elegida   # #viaje/g/<id> pinta ese grupo
        assert elegida[3] == elegida[0] and sum(elegida[0]) == 1   # un id que no existe cae al primero, igual que #viaje
        assert [v[r]["cuenta"]["pastillas"] for r in rutas[:5]] == [3] * 5 and [v[r]["cuenta"]["grupos"] for r in rutas[:5]] == [1, 1, 1, 1, 0]
        assert v["#viaje/mio"]["cuenta"]["pastillas"] == 0
        # chat chiquito cerrado al entrar, con su «Ver más»; el mapita de la tarjeta del grupo va sin monitos
        assert [(v[r]["cuenta"]["ver"], v[r]["cuenta"]["caras"]) for r in rutas[:4]] == [(1, 0)] * 4
        # todo el grupo en su tarjeta: panel de monitos (2 personas) y, con corridas, «Últimas corridas» (siempre abierta, sin desplegable); panel cerrado; sin «Ver grupo»
        for r in rutas[:4]:
            c = v[r]["cuenta"]
            assert c["miembros"] == 2 and c["desp"] >= 1 and c["abiertos"] == 0 and c["ver_grupo"] == 0 and c["integrantes"] == c["desp"], (r, c)
        assert v[rutas[-1]]["hash"] == f"#viaje/g/{m.g1}"   # #juntos/<id> se vuelve #viaje/g/<id>
        # el grupo pintado es el pedido (y uno que no existe cae al primero, el mismo de #viaje)
        assert v["#viaje"]["muestra"] == v["#viaje/g/99999"]["muestra"]
    if caso == "j_barra_sin_entreno":
        assert all(p["barra"] == [] and p["segmento"] == [] and p["hash"] == "#viaje" for p in res["pantallas"])


def noche(dia, con_etapas=True):
    """One night in the engine's raw shape (phone night, so it carries stages)."""
    fila = {"calendarDate": dia, "sleepTimeSeconds": 7 * 3600 + 58 * 60}
    if con_etapas:
        fila.update(phone_stages=True, deepSleepSeconds=6120, lightSleepSeconds=14940, remSleepSeconds=7620, awakeSleepSeconds=660)
    return fila


def tarjeta_sueno(noches, con_hrv):
    """`sleep_card` exactly as the engine builds it, from invented nights that end today (some days have none)."""
    dias = [(HOY.date() - timedelta(days=i)).isoformat() for i in range(noches)]
    datos = {"sleep": [noche(d) for i, d in enumerate(dias) if i % 9 != 4],
             "daily_summaries": [{"calendarDate": d, "heartRate": {"restingValue": 60 + i % 5}} for i, d in enumerate(dias)]}
    if con_hrv:
        datos["hrv"] = [{"calendarDate": d, "lastNightAvg": 46 + i % 7, "baseline": {"balancedLow": 44, "balancedUpper": 55}}
                        for i, d in enumerate(dias)]
    return sleep_card(datos, HOY.date())


# Taps around the sleep card and its detail screen: the charts draw at once (the DOM shim never calls its ResizeObserver).
TOCAR_SUENO = """
window.ResizeObserver = class { constructor(f) { this.f = f; } observe() { this.f(); } disconnect() {} };
window.AhiApp = { conectarReloj() {} };
repintarVistas();
await asentar(10);
const vista = document.getElementById("vista-hoy");
const tarjetas = () => vista.querySelectorAll(".card");
const sl = () => vista.querySelector(".card.sl");
const out = { cuantas: vista.querySelectorAll(".card.sl").length, orden: tarjetas().indexOf(sl()) };
if (!sl()) return out;
const linea = sl().querySelector(".sl-line");
if (!linea) return { ...out, texto: sl().textContent };
const cuerpo = () => sl().querySelector(".sl-body").hidden;
out.renglones = sl().querySelectorAll(".sl-line").length;
out.titulo = linea.textContent.includes("Sueño y recuperación");
out.nombre = linea.getAttribute("aria-label");
out.cuando = linea.querySelector(".sl-when").textContent;
const veredicto = document.querySelector(".sl-verdict");
out.veredicto = veredicto ? veredicto.textContent : null;
out.ultima = document.querySelector(".sl-ultima") ? document.querySelector(".sl-ultima").textContent : null;
out.valores = linea.querySelectorAll(".sl-v").map((x) => x.textContent);
out.puntos = linea.querySelectorAll(".sl-dot").map((x) => x.className.replace("sl-dot", "").trim());
out.cerrada = cuerpo();
linea.click();
out.abierta = cuerpo();
out.filas = sl().querySelector(".sl-body").querySelectorAll(".sl-metric").map((x) => x.textContent);
out.normales = sl().querySelectorAll(".sl-normal-text").map((x) => x.textContent);
out.barras = sl().querySelectorAll(".sl-bar").length;
out.liga = sl().querySelector(".sl-go").getAttribute("href");
out.textoLiga = sl().querySelector(".sl-go").textContent;
repintarVistas();
out.sigueAbierta = cuerpo();
const basura = [sl().innerHTML];
location.hash = "#sueno";
window.dispatchEvent(new Event("hashchange"));
await asentar(10);
const detalle = document.getElementById("vista-sueno");
const cajas = () => detalle.querySelectorAll(".graf-scroll");
const leer = () => ({ anchos: cajas().map((c) => Number(c.querySelector("svg").getAttribute("width"))),
  izquierdas: cajas().map((c) => c.scrollLeft),
  ejes: detalle.querySelectorAll(".graf-axis").map((e) => e.querySelectorAll("text").length > 1),
  pildoras: detalle.querySelectorAll(".sl-pills button").map((x) => x.textContent),
  graficas: detalle.querySelectorAll(".sl-chart").map((x) => x.innerHTML.includes("<svg")),
  datos: detalle.querySelectorAll(".sl-metric").map((x) => x.textContent),
  lista: detalle.querySelectorAll(".sl-list").length,
  periodo: detalle.querySelector('.sl-pills button[aria-pressed="true"]').textContent,
  puntos: detalle.querySelector(".sl-chart").querySelectorAll("circle").length });
out.visible = !detalle.hidden && vista.hidden;
out.regreso = detalle.querySelector(".ma-cab a").getAttribute("href");
out.treinta = leer();
basura.push(detalle.innerHTML);
// dragging one chart moves the others to the same days, and a repaint keeps them there
const [primera, segunda] = cajas();
primera.scrollLeft = 100;
primera.toca("scroll");
out.juntas = cajas().map((c) => c.scrollLeft);
repintarVistas();
out.trasRepintar = cajas().map((c) => c.scrollLeft);
// a finger that goes down (to scroll) reads nothing; its tap does, and the reading stays
const tip = () => cajas()[0].parent.querySelector(".tip");
const capa = () => cajas()[0].querySelector(".capa");
capa().toca("pointerdown", { pointerType: "touch", clientX: 200 });
capa().toca("pointermove", { pointerType: "touch", clientX: 220 });
out.arrastre = tip().hidden;
// (the shim's rect does not move with the scroll, so clientX is a position on the plot: the last night)
cajas()[0].scrollLeft = 966;
capa().toca("click", { clientX: 1278 });
capa().toca("pointerleave", { pointerType: "touch" });
out.toque = tip().hidden ? "" : tip().textContent;
detalle.querySelectorAll(".sl-pills button")[0].click();
out.siete = leer();
basura.push(detalle.innerHTML);
detalle.querySelectorAll(".sl-pills button")[2].click();
out.cientoveinte = leer();
basura.push(detalle.innerHTML);
repintarVistas();
out.recordado = leer().periodo;
// checked here: the whole markup is too long to hand back through the pipe
out.basura = basura.join("").match(/undefined|NaN|sitio\\.\\w+/g);
return out;
"""


@pytest.mark.parametrize("cuenta", ["con_plan", "sin_plan"])
@pytest.mark.parametrize("variante", ["con_hrv", "sin_hrv", "faltan_noches", "permiso"])
def test_sleep_card_is_first_in_semana(web_ctx, cuenta, variante):
    m = Mundo(web_ctx)
    uid, cl = m.persona("Duerme", con_datos=cuenta == "con_plan")
    if cuenta == "sin_plan":   # runs, no plan: the other renderer of Semana
        with web_ctx.sesiones() as db:
            datos_prueba.llenar(db, db.get(Usuario, uid), "constante", set(datos_prueba.PARTES) - {"plan"}, HOY.date(), "Prueba")
    capturado = m.capturar(cl)
    if variante == "permiso":
        card = {"missing": "permiso", "date": None, "back": None, "stages": None, "rows": [], "history": None}
    else:
        card = tarjeta_sueno(4 if variante == "faltan_noches" else 200, con_hrv=variante == "con_hrv")
    capturado["/data.json"] = {**capturado["/data.json"], "sleep_card": card}
    assert bool(capturado["/data.json"]["ui"].get("sin_plan")) == (cuenta == "sin_plan")
    res = pintar(capturado, ["#hoy"], guion=TOCAR_SUENO)
    assert res["errores"] == [], "\n".join(res["errores"])[:3000]
    out = res["guion"]
    assert out["cuantas"] == 1 and out["orden"] == 0, out
    if variante == "permiso":
        assert "Activa el permiso de sueño" in out["texto"] and "Activar permiso de sueño" in out["texto"]
        return
    hrv = variante == "con_hrv"
    nombres = ["Sueño", "FC en reposo", *(["HRV"] if hrv else [])]   # the same order as the detail screen
    assert out["renglones"] == 1 and not out["titulo"] and out["nombre"] == "Sueño y recuperación" and out["cuando"] == "Anoche"
    assert out["ultima"] is None and (out["veredicto"] in (None, "Dormiste bien y tu cuerpo está descansado", "Noche corta: hoy tómalo suave")), out["veredicto"]
    assert out["valores"][0] == "7 h 58" and out["valores"][-1].startswith("HRV" if hrv else "FC") and len(out["valores"]) == len(nombres)
    assert any(v.startswith("HRV") for v in out["valores"]) == hrv
    if variante == "faltan_noches":
        assert out["puntos"] == [""] * len(nombres) and out["barras"] == 0
        assert len(out["normales"]) == 1 and "Faltan 4 noches" in out["normales"][0]   # the same sentence is said once (Python: show_missing)
    else:
        assert all(p in ("ok", "warn", "good") for p in out["puntos"]) and out["barras"] == len(nombres)
        assert all(t.startswith("Tu normal: ") and " a " in t for t in out["normales"])
    assert (out["cerrada"], out["abierta"], out["sigueAbierta"]) == (True, False, False)
    # the short names keep a «?» whose bubble says what they are; the other rows have none
    assert [f.split("?")[0] for f in out["filas"]] == nombres and (variante == "faltan_noches" or len(out["normales"]) == len(nombres))
    assert [("?" in f) for f in out["filas"]] == [n in ("HRV", "FC en reposo") for n in nombres]
    assert out["liga"] == "#sueno" and "Ver detalle e historial" in out["textoLiga"]
    metricas = ["Sueño", "Profundo", "REM", "Despierto", "FC en reposo", *(["HRV"] if hrv else [])]
    assert out["visible"] and out["regreso"] == "#hoy"
    # the plot is reach/window times the 322 px left of the 360 px box by the y axis, and starts at its right end (today)
    for periodo, dias, ancho in (("siete", 7, 2760), ("treinta", 30, 1288), ("cientoveinte", 120, 979)):
        visto = out[periodo]
        assert visto["pildoras"] == ["7 días", "30 días", "120 días"]
        assert visto["anchos"] == [ancho] * len(metricas) and visto["ejes"] == [True] * len(metricas), visto
        assert visto["izquierdas"] == [ancho - 322] * len(metricas), visto
        assert [d.split("?")[0] for d in visto["datos"]] == metricas and visto["graficas"] == [True] * len(metricas), visto
        assert visto["periodo"] == f"{dias} días" and visto["lista"] == 0   # no night-by-night list: nobody reads it
    assert out["juntas"] == out["trasRepintar"] == [100] * len(metricas)
    assert out["arrastre"] is True and " · " in out["toque"]
    if variante != "faltan_noches":
        # dots on the 7 and 30 day windows (60 and 120 days of reach), a line only on the 120 day one
        assert out["siete"]["puntos"] > 40 and out["treinta"]["puntos"] > 80 and out["cientoveinte"]["puntos"] < 60
    assert out["recordado"] == "120 días"
    assert out["basura"] is None, out["basura"]


@pytest.mark.parametrize("card", [None, {"missing": "permiso", "date": None, "back": None, "stages": None, "rows": [], "history": None}])
def test_sleep_detail_without_nights_shows_the_empty_state(web_ctx, card):
    m = Mundo(web_ctx)
    _, cl = m.persona("Desvela", con_datos=True)
    capturado = m.capturar(cl)
    capturado["/data.json"] = {**capturado["/data.json"], "sleep_card": card}
    guion = """
location.hash = "#sueno";
window.dispatchEvent(new Event("hashchange"));
await asentar(10);
const detalle = document.getElementById("vista-sueno");
return { texto: detalle.textContent, regreso: detalle.querySelector(".ma-cab a").getAttribute("href"), graficas: detalle.querySelectorAll(".sl-chart").length };
"""
    res = pintar(capturado, ["#hoy"], guion=guion)
    assert res["errores"] == [], "\n".join(res["errores"])[:3000]
    out = res["guion"]
    assert "Todavía no hay noches que mostrar" in out["texto"] and out["regreso"] == "#hoy" and out["graficas"] == 0


if __name__ == "__main__":   # depurar un caso a mano: python tests/test_pantallas_node.py b_con_plan
    sys.exit(pytest.main([__file__, "-q", "-k", sys.argv[1]]))


@pytest.mark.parametrize("bad_night", [True, False])
def test_today_has_no_recovery_line_and_the_session_says_why(web_ctx, bad_night):
    m = Mundo(web_ctx)
    uid, cl = m.persona("Desvelo", con_datos=True)
    if bad_night:   # a short night and a high resting heart rate from the phone: rest
        with web_ctx.sesiones() as db:
            db.add_all([Noche(usuario_id=uid, fecha=HOY.date(), fuente="apple", dormido_s=14400),
                        RestingHeartRate(usuario_id=uid, fecha=HOY.date(), bpm=80, fuente="apple")])
            db.commit()
    capturado = m.capturar(cl)
    today = capturado["/data.json"]["hoy"]
    assert today["semaforo"]["color"] == ("rojo" if bad_night else "sin_datos")
    guion = """
const vista = document.getElementById("vista-hoy");
return { texto: vista.textContent, lineas: vista.querySelectorAll(".rec-linea").length + vista.querySelectorAll(".punto-luz").length };
"""
    res = pintar(capturado, ["#hoy"], guion=guion)
    assert res["errores"] == [], "\n".join(res["errores"])[:3000]
    out = res["guion"]
    assert out["lineas"] == 0 and "Recuperación" not in out["texto"]
    assert ("Dormiste poco" in out["texto"]) == bad_night
    assert "Tu recuperación está bien" not in out["texto"] and "Sin datos de anoche" not in out["texto"]


VIAJES_GUION = """
const vista = document.getElementById("vista-viaje");
const headline = () => (vista.querySelector(".vr-titular, .sn-titular") || { textContent: "" }).textContent;
const sinNombre = headline();
document.getElementById("app").dataset.nombre = "Ana";   // the name comes from <main data-nombre>, never from data.json
renderSencillo();
await asentar(20);
const primarios = [...vista.querySelectorAll(".boton")].filter((b) => !/\\b(sec|texto)\\b/.test(b.className)).map((b) => b.textContent);
const nuevo = document.querySelector("#selector-grupos .sg-nuevo");
let opciones = null;
if (nuevo) {
  nuevo.click();
  const dialogo = [...document.querySelectorAll("dialog")].pop();
  opciones = dialogo ? [...dialogo.querySelectorAll(".boton")].map((b) => b.textContent) : null;
}
return { texto: vista.textContent, primarios, nuevo: !!nuevo, nuevoTexto: nuevo ? nuevo.textContent : null, opciones,
  sueltas: vista.querySelectorAll(".sn-ligas").length, saludo: vista.querySelectorAll(".hoy-saludo").length,
  titular: headline(), sinNombre,
  cifra: (vista.querySelector(".vr-cifra") || { textContent: "" }).textContent };
"""

NUEVO = ["Elegir mi viaje", "Crear un grupo", "Unirme con una invitación"]


@pytest.mark.parametrize("caso, titular, empieza, primarios, opciones, hay, no_hay", [
    # with route: the headline (the distance left, big) first; the progress card is the screen's action (the only filled button is the next first step)
    ("c_viaje_personal", "Ana, te faltan 15 km para Dzibilchaltún", "Tu viaje a Progreso", ["Unirme a un grupo"], NUEVO[1:], {"card": ".sn-viaje .viaje-ruta"}, {"boton": ".sn-viaje .boton.grande"}),
    ("d_grupo_con_viaje", "Ana, al grupo le faltan 30 km para Dzibilchaltún", "Viaje a Progreso", [], NUEVO,
     {"card": ".sn-viaje .viaje-ruta", "resumen": ".chc-resumen"}, {}),
    # without route and without group: «¿A dónde vamos?» and the one primary «Elegir mi viaje»; the join-or-create card has none
    ("a_sin_nada", "Ana, ¿a dónde vamos?", "Tu viaje", ["Elegir mi viaje"], NUEVO, {"boton": ".sn-viaje .boton.grande", "crear": ".sn-sin-grupo .boton"},
     {"card": ".sn-viaje .viaje-ruta"}),
    # a group with no route first: its «Elegir ruta» is the only primary
    ("k_pastillas", "Ana, ¿a dónde va el grupo?", "Viaje del grupo", ["Elegir ruta"], NUEVO[1:], {"boton": ".sn-viaje .boton.grande", "resumen": ".chc-resumen"}, {}),
    # a group with a route and no personal trip: «Elegir mi viaje» is in the dialog, not at the bottom; no «Registrar caminata» button any more (logging by hand lives in the menu)
    ("e_sencillo", "Ana, al grupo le faltan 30 km para Dzibilchaltún", "Viaje a Progreso", [], NUEVO, {"card": ".sn-viaje .viaje-ruta"}, {}),
])
def test_viajes_arranca_por_el_titular(web_ctx, caso, titular, empieza, primarios, opciones, hay, no_hay):
    """P5: every state of Viajes starts with its headline (the distance left, the invitation to start...), never with a greeting; there is
    at most one primary action; no loose pills at the bottom; «+ Nuevo viaje» (end of the selector) opens the options that apply."""
    m, cl, _, _ = CASOS[caso](web_ctx)
    res = pintar(m.capturar(cl), ["#viaje"], {"#viaje": hay}, {"#viaje": no_hay}, guion=VIAJES_GUION)
    exigir(res, ["#viaje"])
    out = res["guion"]
    texto = out["texto"]
    assert out["titular"] == titular, out["titular"]
    resto = titular.removeprefix("Ana, ")
    inicial = next(i for i, c in enumerate(resto) if c.isalpha())
    assert out["sinNombre"] == resto[:inicial] + resto[inicial].upper() + resto[inicial + 1:], out["sinNombre"]   # no name: the phrase starts in upper case
    assert texto.startswith(empieza) or texto.startswith(titular), texto[:120]
    assert "Hola" not in texto[:60] and "ahí la llevas" not in texto[:60]   # the greeting is gone: the headline is the first line
    assert out["saludo"] == 0 and out["sueltas"] == 0
    assert out["primarios"] == primarios, out["primarios"]
    assert out["nuevo"] and out["nuevoTexto"].endswith("Nuevo viaje o grupo")
    assert out["opciones"] == opciones, out["opciones"]
    assert not any(res["pantallas"][0]["hayNo"].values())


def test_the_big_number_is_the_distance_left_and_a_card_from_old_data_keeps_todays_texts(web_ctx):
    """P5: the number is its own big element; data cached before this change (no `titular`) still paints the old card texts."""
    m, cl, _, _ = caso_c(web_ctx)
    captured = m.capturar(cl)
    res = pintar(captured, ["#viaje"], guion=VIAJES_GUION)
    assert res["errores"] == [] and res["guion"]["cifra"] == "15 km", res["guion"]
    for item in captured["/data.json"]["ui"]["sencillo"]["viajes"]:
        item.pop("titular", None)
    captured["/data.json"]["ui"]["sencillo"].pop("nuevo", None)
    res = pintar(captured, ["#viaje"], guion=VIAJES_GUION)
    assert res["errores"] == [], res["errores"]
    out = res["guion"]
    assert "Tu viaje a Progreso" in out["texto"] and "Faltan 15 km para Dzibilchaltún" in out["texto"] and out["cifra"] == ""
    assert out["opciones"] == NUEVO[1:]   # the same rule as Python's, computed from `puede_empezar`


def test_walkers_without_entreno_have_no_registrar_button(web_ctx):
    """The big «Registrar caminata» button is gone (menu entry «Anotar a mano»; a small link only with no connected source)."""
    m, cl, _, _ = caso_c(web_ctx)
    captured = m.capturar(cl)
    sin_entreno = {**captured, "/data.json": {**captured["/data.json"], "ui": {**captured["/data.json"]["ui"], "entreno": False}}}
    out = pintar(sin_entreno, ["#viaje"], guion=VIAJES_GUION)["guion"]
    assert "Registrar caminata" not in out["primarios"] and "Registrar caminata" not in out["texto"], out["primarios"]
    m, cl, _, _ = caso_a(web_ctx)
    captured = m.capturar(cl)
    sin_entreno = {**captured, "/data.json": {**captured["/data.json"], "ui": {**captured["/data.json"]["ui"], "entreno": False}}}
    out = pintar(sin_entreno, ["#viaje"], guion=VIAJES_GUION)["guion"]
    assert out["primarios"] == ["Elegir mi viaje"] and "Registrar caminata" not in out["texto"], out["primarios"]


def test_the_headline_is_in_miles_for_an_account_in_miles(web_ctx):
    m, cl, _, _ = caso_m(web_ctx)
    out = pintar(m.capturar(cl), ["#viaje"], guion=VIAJES_GUION)["guion"]
    assert re.search(r"te faltan [\d.]+ mi para ", out["titular"]), out["titular"]


GO = """
window.scrollTo = (x, y) => { window.scrollY = y; };
const go = async (hash) => { location.hash = hash; window.dispatchEvent(new window.Event("hashchange")); await asentar(30); };
"""


def test_scroll_is_remembered_per_main_tab_and_sub_screens_start_at_the_top(web_ctx):
    """P3: back to a main tab (Viajes, Semana, Plan, Progreso, Cuerpo) restores where you were; a sub-screen starts at 0 and
    going back from it restores the parent's position."""
    m, cl, _, _ = caso_d(web_ctx)
    guion = GO + """
const out = {};
await go("#viaje"); window.scrollY = 300;
await go("#viaje/mio"); out.mio = window.scrollY;
await go("#viaje"); out.viajeVuelta = window.scrollY;
window.scrollY = 300;
await go("#hoy"); out.hoyNuevo = window.scrollY; window.scrollY = 120;
await go("#plan"); out.plan = window.scrollY; window.scrollY = 45;
await go("#progreso/cuerpo"); out.cuerpo = window.scrollY; window.scrollY = 80;
await go("#progreso"); out.progreso = window.scrollY;
await go("#hoy"); out.hoyVuelta = window.scrollY;
await go("#plan"); out.planVuelta = window.scrollY;
await go("#progreso/cuerpo"); out.cuerpoVuelta = window.scrollY;
await go("#actividades"); out.actividades = window.scrollY;
await go("#viaje"); out.viajeFinal = window.scrollY;
return out;
"""
    res = pintar(m.capturar(cl), ["#viaje"], guion=guion)
    assert res["errores"] == [], "\n".join(res["errores"])[:3000]
    assert res["guion"] == {"mio": 0, "viajeVuelta": 300, "hoyNuevo": 0, "plan": 0, "cuerpo": 0, "progreso": 0, "hoyVuelta": 120,
                            "planVuelta": 45, "cuerpoVuelta": 80, "actividades": 0, "viajeFinal": 300}, res["guion"]


def test_viajes_is_not_rebuilt_when_nothing_it_paints_changed(web_ctx):
    """P3: coming back to Viajes with the same inputs keeps its nodes (no skeleton flash); a data repaint, another data object or
    another chosen trip paints it again."""
    m, cl, _, _ = caso_d(web_ctx)
    guion = GO + """
const out = {};
const raiz = () => document.getElementById("vista-viaje");
const marcar = () => { raiz().firstChild.marca = true; };
const marcada = () => !!(raiz().firstChild && raiz().firstChild.marca);
await go("#viaje"); marcar();
await go("#hoy");
await go("#viaje"); out.mismaVisita = marcada();
await go("#viaje/mio"); await go("#viaje"); out.trasSubpantalla = marcada();
marcar();
repintarVistas(); await asentar(20); out.trasRepintar = marcada();
marcar();
datos = JSON.parse(JSON.stringify(datos)); await go("#hoy"); await go("#viaje"); out.otrosDatos = marcada();
marcar();
await go("#viaje/tu"); out.otraElegida = marcada();
return out;
"""
    res = pintar(m.capturar(cl), ["#viaje"], guion=guion)
    assert res["errores"] == [], "\n".join(res["errores"])[:3000]
    assert res["guion"] == {"mismaVisita": True, "trasSubpantalla": False, "trasRepintar": False, "otrosDatos": False,
                            "otraElegida": False}, res["guion"]
