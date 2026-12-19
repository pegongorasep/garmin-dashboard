"""The demo world for the store reviewers (docs/PLAN_TIENDAS.md, R1).

One reviewer account (`Settings.revisor_correo`, always a `.test` address that cannot receive mail) plus four invented people
(`@demo.test`) in their own group, with plan, runs, chat, photos, group trip, prizes and feed comments. Everything is built
relative to today, so there is always a «this week»; it is rebuilt from /admin, from the CLI (`demo-reiniciar`) and, by itself,
when the reviewer signs in with data older than `DIAS_MAX`.

The reviewer signs in with ONE fixed code whose sha256 is `Settings.revisor_codigo_hash` (empty = disabled). `gastar_codigo` is the
only place that accepts it, and only for that account. The code is never logged or stored; the hash compare is constant time.

Isolation comes from the existing rules: `.test` accounts get no email, no push and no `/admin/uso` or prize-report rows, nobody
real shares a group with them, and `grupos.es_demo` closes the group to real accounts even with an invite link."""
import hmac
import io
import logging
import threading
from datetime import datetime, timedelta

import sqlalchemy as sa
from fastapi import APIRouter, Depends, Request
from PIL import Image, ImageDraw
from sqlalchemy import select
from sqlalchemy.orm import Session

from dashboard import i18n

from . import admin, auth, chat, datos_prueba, feed, fotos_chat, grupos, hora, premios, reglas_uso, viaje_grupo
from .deps import actual, formulario, get_db, settings as get_settings
from .modelos import (CacheData, ChatMensaje, ChatReaccion, Comentario, Grupo, MiembroGrupo, Premio, ReaccionActividad, Usuario, ahora)

log = logging.getLogger(__name__)
router = APIRouter()

IDIOMA = "en"        # the reviewers read English; the demo texts live in the catalog (`demo.*`)
DIAS_MAX = 7         # older than this, the reviewer's sign-in rebuilds the world
DIAS_VIAJE = 14      # the group trip starts this many days ago
# (local part of the address, first name, last name, data profile of `datos_prueba.HISTORIALES`)
PERSONAS = (("ana", "Ana", "Demo", "constante"), ("beto", "Beto", "Demo", "empezando"),
            ("carla", "Carla", "Demo", "crossfit"), ("dani", "Dani", "Demo", "constante"))
REVISOR = ("Alex", "Reviewer", "constante")   # first name, last name, profile of the reviewer account
_TURNO = threading.Lock()   # one rebuild at a time (a single instance serves the web)


def activo(settings) -> bool:
    """True if the demo world exists as a feature: an address that is `.test` (so it can never be a real person's) and a code hash."""
    return bool(settings.revisor_correo and settings.revisor_codigo_hash and auth.es_correo_prueba(settings.revisor_correo))


def es_revisor(settings, correo: str) -> bool:
    return bool(settings.revisor_correo) and auth.normalizar_correo(correo) == auth.normalizar_correo(settings.revisor_correo) \
        and auth.es_correo_prueba(settings.revisor_correo)


# --- building the world ----------------------------------------------------------------------------------------------------------

def _usuario(db: Session, correo: str) -> Usuario:
    u = db.scalar(select(Usuario).where(Usuario.correo == correo))
    if u is None:
        u = Usuario(correo=correo, verificado=ahora())
        db.add(u)
        db.commit()
    return u


def _foto(color: tuple, semilla: int) -> bytes:
    """A small invented picture (sky, sun and hills) made here: no real photo is ever stored."""
    im = Image.new("RGB", (640, 480), color)
    d = ImageDraw.Draw(im)
    d.ellipse((440 - semilla * 20, 60, 540 - semilla * 20, 160), fill=(255, 224, 140))
    d.polygon([(0, 480), (0, 330), (200, 250), (400, 340), (640, 270), (640, 480)], fill=(70, 130, 90))
    d.polygon([(0, 480), (0, 400), (260, 360), (640, 420), (640, 480)], fill=(50, 100, 70))
    out = io.BytesIO()
    im.save(out, "PNG")
    return out.getvalue()


def _chat(db: Session, settings, g: Grupo, gente: dict, ahora_utc: datetime) -> list[ChatMensaje]:
    """The group's chat: people's messages (one with a mention, two with a photo), automatic notices and reactions."""
    t = lambda clave, **v: i18n.t(f"demo.chat.{clave}", IDIOMA, **v)   # noqa: E731
    ana, beto, carla, dani, yo = (gente[k] for k in ("ana", "beto", "carla", "dani", "revisor"))
    fotos = []
    for semilla, color in ((1, (150, 195, 235)), (2, (240, 190, 150))):
        jpeg, ancho, alto = fotos_chat.recodificar(_foto(color, semilla))
        fotos.append((fotos_chat.guardar(settings, g.id, jpeg), ancho, alto))
    guion = [  # (author, text, photo or None, hours ago)
        (ana, t("hola"), None, 30), (beto, t("beto"), None, 29), (carla, t("bienvenida", mencion=f"@{{{yo.id}}}"), None, 28),
        (yo, t("gracias"), None, 27), (dani, t("foto1"), fotos[0], 6), (ana, t("domingo"), fotos[1], 3), (yo, t("ultimo", mencion=f"@{{{ana.id}}}"), None, 1)]
    mensajes = []
    for autor, texto, foto, horas in guion:
        m = ChatMensaje(grupo_id=g.id, autor_id=autor.id, tipo="persona", texto=texto, creado=ahora_utc - timedelta(hours=horas))
        if foto:
            m.foto_clave, m.foto_ancho, m.foto_alto = foto
        db.add(m)
        db.flush()
        mensajes.append(m)
    reacciones = ((0, beto, "👏"), (0, carla, "🔥"), (4, ana, "❤️"), (4, yo, "🚀"), (5, beto, "💪"), (5, yo, "🏆"), (5, dani, "👏"))
    for i, quien, emoji in reacciones:
        db.add(ChatReaccion(mensaje_id=mensajes[i].id, usuario_id=quien.id, emoji=emoji, creada=ahora_utc - timedelta(hours=1)))
    db.commit()
    chat.auto(db, ana.id, [g.id], {"tipo": "corrida", "km": 6.4}, f"demo:corrida:{ana.id}")
    chat.auto(db, carla.id, [g.id], {"tipo": "caminata", "km": 3.2}, f"demo:caminata:{carla.id}")
    chat.auto(db, None, [g.id], {"tipo": "ciudad", "lugar": "Izamal", "lugar_en": "Izamal"}, "demo:ciudad:izamal")
    return mensajes


def _feed(db: Session, settings, gente: dict, ahora_utc: datetime) -> None:
    """Comments and reactions on the latest activities of the invented people and of the reviewer."""
    t = lambda clave: i18n.t(f"demo.comentario.{clave}", IDIOMA)   # noqa: E731
    textos = [t("c1"), t("c2"), t("c3"), t("c4")]
    emojis = ("👏", "🔥", "💪", "🚀")
    k = 0
    for dueno in gente.values():
        acts = feed.actividades_de(db, dueno, settings.secret_key, True)[:2]
        otros = [u for u in gente.values() if u.id != dueno.id]
        for a in acts:
            for j, quien in enumerate(otros[:3]):
                db.add(ReaccionActividad(clave=a["clave"], dueno_id=dueno.id, de_id=quien.id, emoji=emojis[(k + j) % len(emojis)]))
            db.add(Comentario(clave=a["clave"], dueno_id=dueno.id, autor_id=otros[k % len(otros)].id, texto=textos[k % len(textos)],
                              creado=ahora_utc - timedelta(hours=2 + k)))
            k += 1
    db.commit()


def construir(db: Session, settings, ahora_utc: datetime) -> dict:
    """Builds (or rebuilds from zero) the whole world relative to `ahora_utc`. Returns the ids: {"revisor": ..., "ana": ..., ...}."""
    hoy = hora.hoy_de(ahora_utc, None)
    perfiles = [(settings.revisor_correo, *REVISOR)] + [(f"{c}@{grupos.DOMINIO_DEMO}", n, a, h) for c, n, a, h in PERSONAS]
    cuentas = [(_usuario(db, correo), nombre, apellido, hist) for correo, nombre, apellido, hist in perfiles]
    for u, *_ in cuentas:   # the group goes away with its last member; photos and everything of each one with them
        datos_prueba.reiniciar(db, u)
    for u, nombre, apellido, hist in cuentas:
        u.nombre, u.apellido, u.idioma, u.verificado = nombre, apellido, IDIOMA, ahora()
        db.commit()
        datos_prueba.llenar(db, u, hist, set(datos_prueba.PARTES), hoy, apellido)
        reglas_uso.aceptar(db, u)   # the rules are accepted for them: the reviewer never meets that gate
    ids = {"revisor": cuentas[0][0].id, **{c: u.id for (u, *_), (c, *_) in zip(cuentas[1:], PERSONAS)}}
    gente = {k: db.get(Usuario, i) for k, i in ids.items()}
    g = Grupo(nombre=i18n.t("demo.grupo", IDIOMA), creado_por=ids["ana"], creado=ahora_utc)
    db.add(g)
    db.flush()
    for orden, k in enumerate(("ana", "beto", "carla", "dani", "revisor")):
        db.add(MiembroGrupo(grupo_id=g.id, usuario_id=ids[k], rol="admin" if k == "ana" else "miembro",
                            unido=ahora_utc - timedelta(days=DIAS_VIAJE + 1, minutes=-orden)))
    db.flush()
    viaje_grupo.elegir(db, g.id, "yucatan", "izamal", hoy - timedelta(days=DIAS_VIAJE))
    db.commit()
    _chat(db, settings, g, gente, ahora_utc)
    _feed(db, settings, gente, ahora_utc)
    for uid in ids.values():
        premios.revisar(db, uid, hoy)
    if db.scalar(select(Premio.id).where(Premio.usuario_id == ids["revisor"], Premio.zona == "yucatan", Premio.clave == "baile1")) is None:
        premios._insertar(db, ids["revisor"], "yucatan", "baile1", hoy, avisado=True)   # the reviewer always has a dance to see
    db.execute(sa.delete(CacheData).where(CacheData.usuario_id.in_(list(ids.values()))))
    db.commit()
    return ids


def _fresco(db: Session, u: Usuario, ahora_utc: datetime) -> bool:
    return any(grupos.es_demo(db, g.id) and g.creado > ahora_utc - timedelta(days=DIAS_MAX) for g in grupos.grupos_de(db, u.id))


def al_dia(db: Session, settings, ahora_utc: datetime) -> Usuario:
    """The reviewer account with a world not older than `DIAS_MAX` days (rebuilt if missing or old)."""
    u = _usuario(db, auth.normalizar_correo(settings.revisor_correo))
    if not _fresco(db, u, ahora_utc):
        with _TURNO:   # a second sign-in waiting here finds it fresh
            db.expire_all()
            if not _fresco(db, u, ahora_utc):
                construir(db, settings, ahora_utc)
                db.expire_all()
    return u


# --- the reviewer's code -------------------------------------------------------------------------------------------------------

def gastar_codigo(db: Session, request: Request, correo: str, codigo: str) -> Usuario | None:
    """Replaces `auth.gastar_codigo` in both code forms: the reviewer address takes the fixed code; any other address, the emailed code.
    Attempts on the reviewer account are limited per IP; nothing about the code is ever logged."""
    settings = request.app.state.settings
    if not es_revisor(settings, correo):
        return auth.gastar_codigo(db, settings.secret_key, correo, codigo)
    if not activo(settings):
        return None   # disabled: this account never has an emailed code (no inbox), so nothing can open it
    limite = request.app.state.__dict__.setdefault("limite_revisor_ip", auth.LimitePorIp(tope=10))
    if not limite.permite(auth.ip_de(request)):
        return None
    dado = auth.hash_token((codigo or "").strip()).encode()
    if not hmac.compare_digest(dado, settings.revisor_codigo_hash.strip().lower().encode()):
        return None
    return al_dia(db, settings, _ahora(request))


def _ahora(request: Request) -> datetime:
    return request.app.state.reloj().replace(tzinfo=None)


# --- admin -------------------------------------------------------------------------------------------------------------------------

@router.post("/admin/demo/reiniciar")
def reiniciar(request: Request, form=Depends(formulario), usuario=Depends(actual), db: Session = Depends(get_db), settings=Depends(get_settings)):
    quien = admin.admin_de(usuario, settings)
    t = request.state.t
    if not (settings.revisor_correo and auth.es_correo_prueba(settings.revisor_correo)):
        return admin.pagina(request, db, quien, demo_error=t("admin.demo_sin_correo"))
    with _TURNO:
        construir(db, settings, _ahora(request))
    return admin.pagina(request, db, quien, demo_mensaje=t("admin.demo_lista"))
