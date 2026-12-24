"""Merging two accounts into one person (docs/PLAN_CUENTAS.md, «unir dos cuentas»). Pure logic, no routes.

Rules: nothing is ever deleted (data rows stay on the absorbed account, recoverable by `deshacer`); only the sign-in
ways (emails, Google/Apple sub), push devices and group memberships move to the account that stays. Everything that moved
is written to `Fusion.movido`, so the undo reverses exactly that.

Judgment calls (also in the commit report):
- The 5-extra-emails cap does NOT apply to merges (nobody loses a way in); it only limits adding by hand.
- Different Google (or Apple) sub on both accounts: the merge is refused («quita uno primero»).
- A group where the absorbed account is the only member and the account that stays cannot take it (MAX_GRUPOS): refused,
  so a merge never orphans or deletes a group.
- A membership that moves does not change the group's size, so "full group" never blocks it; only MAX_GRUPOS of the one
  that stays does.
"""
import threading
from datetime import date, timedelta
from typing import Callable

import sqlalchemy as sa
from sqlalchemy import select
from sqlalchemy.orm import Session

from . import auth, invitaciones_persona
from .modelos import (Base, ChatMensaje, InvitacionPersona, CorreoCuenta, Dispositivo, Fusion, MiembroGrupo, Plan, PruebaCorreo, Sesion, SuscripcionPush,
                      Usuario, ViajeTramo, Premio, PremioKm, ahora)

DIAS_DESHACER = 30
MIN_PRUEBA_SUB = 30   # minutes a Google/Apple proof stays usable
_TURNO = threading.Lock()   # routes run in threads: merges (and undos) go one at a time inside this process

VACIA, DATOS, CONTENIDO = "vacia", "datos", "contenido"

# EVERY table with a foreign key to usuarios.id. "vacia" = does not count as data; "datos" = counts (any row); "contenido" = counts
# only if `_CONTENIDO[table]` says so. Unsure = "datos". tests/test_fusion.py fails when a new table is missing here.
CLASIFICACION: dict[str, str] = {
    # sessions, credentials, proofs, devices
    "sesiones": VACIA, "codigos_login": VACIA, "ligas_login": VACIA, "pruebas_correo": VACIA, "correos_cuenta": VACIA,
    "dispositivos": VACIA, "conexiones_fuente": VACIA, "suscripciones_push": VACIA, "oauth_codigos": VACIA, "oauth_tokens": VACIA, "invitaciones": VACIA,
    "fusiones": VACIA,
    # usage, consents, preferences, read markers, derived caches, logs of changes
    "uso_diario": VACIA, "consentimientos": VACIA, "avisos_ocultos": VACIA, "salidas_grupo": VACIA, "notificaciones_apagadas": VACIA,
    "notificaciones_enviadas": VACIA, "lecturas": VACIA, "lecturas_inbody": VACIA, "formatos_vistos": VACIA, "cache_data": VACIA,
    "cambios": VACIA, "source_diagnostics": VACIA, "bloqueos": VACIA, "reportes": VACIA, "fotos_perfil": VACIA,
    # settings alone never count (sign-up writes the time zone and the FC profile); what matters is the plan and the activity
    "ajustes": VACIA,
    # groups: membership and its marks
    "grupos": VACIA, "invitaciones_grupo": VACIA, "invitaciones_persona": VACIA, "miembros_grupo": VACIA, "chat_leido": VACIA, "chat_reacciones": VACIA,
    "reacciones_actividad": VACIA,
    # a trip row alone is a choice of route; km live in the tramos / activities
    "viajes": VACIA,
    # by content
    "planes": CONTENIDO, "viaje_tramos": CONTENIDO, "premios": CONTENIDO, "premios_km": CONTENIDO, "chat_mensajes": CONTENIDO,
    # real data
    "actividades_manuales": DATOS, "datos_garmin": DATOS, "inbody": DATOS, "resting_heart_rate": DATOS, "noches": DATOS, "sincronizaciones": DATOS,
    "subidas": DATOS, "logros": DATOS, "sellos": DATOS, "pasos_lugar": DATOS, "vestuario_puesto": DATOS, "coaches": DATOS,
    "comentarios_actividad": DATOS,
}


def _plan_editado(db: Session, uid: int) -> bool:
    """A plan generated at sign-up has version 1; any later edit or a new plan raises it."""
    return db.scalar(select(Plan.usuario_id).where(Plan.usuario_id == uid, Plan.version > 1)) is not None


def _tramos_con_km(db: Session, uid: int) -> bool:
    return db.scalar(select(ViajeTramo.id).where(ViajeTramo.usuario_id == uid, ViajeTramo.km_fijo > 0).limit(1)) is not None


def _premios(db: Session, uid: int) -> bool:
    return db.scalar(select(Premio.id).where(Premio.usuario_id == uid, Premio.zona != "_").limit(1)) is not None


def _premios_km(db: Session, uid: int) -> bool:
    return db.scalar(select(PremioKm.id).where(PremioKm.usuario_id == uid, PremioKm.km > 0).limit(1)) is not None


def _mensajes(db: Session, uid: int) -> bool:
    return db.scalar(select(ChatMensaje.id).where(ChatMensaje.autor_id == uid, ChatMensaje.tipo == "persona",
                                                  ChatMensaje.borrado.is_(False)).limit(1)) is not None


_CONTENIDO: dict[str, Callable[[Session, int], bool]] = {
    "planes": _plan_editado, "viaje_tramos": _tramos_con_km, "premios": _premios, "premios_km": _premios_km, "chat_mensajes": _mensajes}


def tablas_con_usuario() -> set[str]:
    """Every table (other than usuarios itself) with a foreign key to usuarios.id."""
    return {t.name for t in Base.metadata.tables.values() if t.name != "usuarios"
            and any(fk.column.table.name == "usuarios" for c in t.columns for fk in c.foreign_keys)}


def _columnas_usuario(tabla: str) -> list[sa.Column]:
    t = Base.metadata.tables[tabla]
    return [c for c in t.columns if any(fk.column.table.name == "usuarios" for fk in c.foreign_keys)]


def tiene_datos(db: Session, u: Usuario) -> bool:
    """True if the account holds anything that must not be lost silently (see CLASIFICACION). A Garmin/GitHub connection counts."""
    if u.repo_id is not None or u.gh_instalacion is not None:
        return True
    for tabla, clase in CLASIFICACION.items():
        if clase == DATOS:
            t = Base.metadata.tables[tabla]
            cond = sa.or_(*[c == u.id for c in _columnas_usuario(tabla)])
            if db.scalar(select(sa.literal(1)).select_from(t).where(cond).limit(1)) is not None:
                return True
        elif clase == CONTENIDO and _CONTENIDO[tabla](db, u.id):
            return True
    return False


def resumen(db: Session, u: Usuario) -> dict:
    """What the preview shows about an account."""
    from . import grupos, viaje_km
    acts = viaje_km.de_persona(db, u.id, date(1970, 1, 1))
    return {"id": u.id, "correo": u.correo, "creado": u.creado, "km": round(sum(km for _, km in acts), 1), "actividades": len(acts),
            "tiene_plan": db.get(Plan, u.id) is not None, "grupos": [g.nombre for g in grupos.grupos_de(db, u.id)],
            "conectada": u.repo_id is not None or u.gh_instalacion is not None, "tiene_datos": tiene_datos(db, u)}


class FusionError(Exception):
    """`codigo` is the suffix of the i18n key `fusion.no_<codigo>`."""
    def __init__(self, codigo: str):
        super().__init__(codigo)
        self.codigo = codigo


def decidir(db: Session, a: Usuario, b: Usuario) -> tuple[Usuario, Usuario, bool]:
    """(queda, absorbida, ambos_con_datos). One has data: that one. Both: the one with more activities (older on a tie); the
    person may choose the other. Neither: the older."""
    ra, rb = resumen(db, a), resumen(db, b)

    def mas_vieja(x: Usuario, y: Usuario) -> tuple[Usuario, Usuario]:
        return (x, y) if (x.creado, x.id) <= (y.creado, y.id) else (y, x)
    if ra["tiene_datos"] and not rb["tiene_datos"]:
        return a, b, False
    if rb["tiene_datos"] and not ra["tiene_datos"]:
        return b, a, False
    if not ra["tiene_datos"]:
        q, ab = mas_vieja(a, b)
        return q, ab, False
    if ra["actividades"] != rb["actividades"]:
        q, ab = (a, b) if ra["actividades"] > rb["actividades"] else (b, a)
    else:
        q, ab = mas_vieja(a, b)
    return q, ab, True


def _plan_grupos(db: Session, queda: Usuario, absorbida: Usuario) -> list[dict]:
    """What happens to each group of the absorbed account: ya_esta (the one that stays is already in: the absorbed leaves),
    pasa (the membership moves to the one that stays) or sale (it does not fit under MAX_GRUPOS: the absorbed leaves)."""
    from . import grupos
    suyos = {m.grupo_id for m in db.scalars(select(MiembroGrupo).where(MiembroGrupo.usuario_id == queda.id))}
    libres = grupos.MAX_GRUPOS - len(suyos)
    plan = []
    for m in db.scalars(select(MiembroGrupo).where(MiembroGrupo.usuario_id == absorbida.id).order_by(MiembroGrupo.unido, MiembroGrupo.id)):
        if m.grupo_id in suyos:
            plan.append({"grupo_id": m.grupo_id, "accion": "ya_esta", "miembro_id": m.id})
        elif libres > 0:
            libres -= 1
            plan.append({"grupo_id": m.grupo_id, "accion": "pasa", "miembro_id": m.id})
        else:
            plan.append({"grupo_id": m.grupo_id, "accion": "sale", "miembro_id": m.id})
    return plan


def razon_rechazo(db: Session, queda: Usuario, absorbida: Usuario, settings=None) -> str | None:
    """Why these two accounts must not be merged (code for `fusion.no_<codigo>`), or None."""
    if queda.id == absorbida.id:
        return "misma"
    for u in (queda, absorbida):
        if u.borrado is not None:
            return "borrada"
        if u.fusionada_en is not None:
            return "fusionada"
        if u.suspendido is not None:
            return "suspendida"
        if u.es_admin or (settings is not None and settings.admin_correo
                          and auth.normalizar_correo(u.correo) == auth.normalizar_correo(settings.admin_correo)):
            return "admin"
    if auth.es_correo_prueba(queda.correo) != auth.es_correo_prueba(absorbida.correo):
        return "prueba"
    if queda.google_sub and absorbida.google_sub and queda.google_sub != absorbida.google_sub:
        return "google_distinto"
    if queda.apple_sub and absorbida.apple_sub and queda.apple_sub != absorbida.apple_sub:
        return "apple_distinto"
    for g in _plan_grupos(db, queda, absorbida):
        if g["accion"] == "sale" and db.scalar(select(sa.func.count()).select_from(MiembroGrupo).where(MiembroGrupo.grupo_id == g["grupo_id"])) == 1:
            return "grupo_unico"
    return None


# --- proofs ---

def otra_de(db: Session, p: PruebaCorreo) -> Usuario | None:
    """The account a proof says the person controls (not the proof's own account): by email, or by Google/Apple sub."""
    if p.tipo == "correo":
        return auth.buscar_por_correo(db, p.correo)
    sub = p.correo.partition(":")[2]
    col = Usuario.google_sub if p.tipo == "google" else Usuario.apple_sub
    return db.scalar(select(Usuario).where(col == sub, Usuario.borrado.is_(None), Usuario.fusionada_en.is_(None)))


def crear_prueba_sub(db: Session, usuario: Usuario, tipo: str, sub: str, sesion: str | None) -> PruebaCorreo:
    """A verified proof that the signed-in person just signed in with `sub` (Google/Apple) of another account. Commits."""
    p = PruebaCorreo(usuario_id=usuario.id, correo=f"{tipo}:{sub}", tipo=tipo, codigo_hash="-", sesion_hash=sesion, verificado_en=ahora(),
                     expira=ahora() + timedelta(minutes=MIN_PRUEBA_SUB))
    db.add(p)
    db.commit()
    return p


def prueba_valida(db: Session, usuario: Usuario, prueba_id: int, sesion: str | None) -> PruebaCorreo | None:
    """A verified, unexpired, unused proof of this account made in THIS session (proofs with a session bound to another one fail)."""
    p = db.get(PruebaCorreo, prueba_id)
    if p is None or p.usuario_id != usuario.id or p.verificado_en is None or p.usada_en is not None or p.expira <= ahora():
        return None
    if p.sesion_hash is not None and p.sesion_hash != sesion:
        return None
    return p


# --- merge ---

def _bloquear(db: Session, *ids: int) -> None:
    db.expire_all()
    list(db.scalars(select(Usuario).where(Usuario.id.in_(ids)).order_by(Usuario.id).with_for_update().execution_options(populate_existing=True)))


def _salir_de_grupo(db: Session, m: MiembroGrupo, uid: int) -> dict:
    """The absorbed account leaves (km frozen like a normal leave). The membership row is recorded in full; the group is never deleted."""
    from . import grupos
    grupos._congelar_recibos(db, [uid])
    grupos._viaje().cierra(db, m.grupo_id, uid)
    guardado = {"grupo_id": m.grupo_id, "rol": m.rol, "pausado": m.pausado, "chat_silenciado": m.chat_silenciado, "unido": m.unido.isoformat()}
    gid = m.grupo_id
    db.delete(m)
    db.flush()
    resto = db.scalars(select(MiembroGrupo).where(MiembroGrupo.grupo_id == gid).order_by(MiembroGrupo.unido, MiembroGrupo.id)).all()
    if resto and not any(r.rol == "admin" for r in resto):
        resto[0].rol = "admin"
    return guardado


def fusionar(db: Session, queda: Usuario, absorbida: Usuario, metodo: str, por_admin: bool = False, *, settings=None,
             prueba: PruebaCorreo | None = None, hoy: date | None = None, reloj=None) -> Fusion:
    """Folds `absorbida` into `queda` in ONE transaction (see the module docstring). `prueba` (if given) is spent atomically here.
    Raises FusionError before changing anything. The returned Fusion carries the plain undo token in `.token` (never stored)."""
    from . import grupos
    qid, aid = queda.id, absorbida.id
    db.commit()
    with _TURNO:
        try:
            _bloquear(db, qid, aid)
            queda, absorbida = db.get(Usuario, qid), db.get(Usuario, aid)
            razon = razon_rechazo(db, queda, absorbida, settings)
            if razon:
                raise FusionError(razon)
            if prueba is not None:
                gastada = db.execute(PruebaCorreo.__table__.update().where(
                    PruebaCorreo.id == prueba.id, PruebaCorreo.usada_en.is_(None)).values(usada_en=ahora()))
                if gastada.rowcount != 1:
                    raise FusionError("prueba_vencida")
            hoy = hoy or ahora().date()
            movido: dict = {"queda_google_sub": queda.google_sub, "queda_apple_sub": queda.apple_sub}
            # emails: the absorbed main email takes a slot in correos_cuenta (queda's), its own column gets a tombstone
            original = absorbida.correo
            tumba = f"fusionada+{aid}@invalid"
            absorbida.correo = tumba
            db.flush()
            fila = CorreoCuenta(usuario_id=qid, correo=original, verificado_en=absorbida.verificado or ahora())
            db.add(fila)
            extras = list(db.scalars(select(CorreoCuenta).where(CorreoCuenta.usuario_id == aid).order_by(CorreoCuenta.id)))
            for e in extras:
                e.usuario_id = qid
            db.flush()
            movido["correo_principal"] = {"original": original, "tumba": tumba, "correo_cuenta_id": fila.id}
            movido["correos_extra"] = [e.id for e in extras]
            # Google / Apple
            for campo in ("google_sub", "apple_sub"):
                sub = getattr(absorbida, campo)
                movido[campo] = None
                if sub and not getattr(queda, campo):
                    setattr(absorbida, campo, None)
                    db.flush()
                    setattr(queda, campo, sub)
                    movido[campo] = sub
            # devices
            disp = list(db.scalars(select(Dispositivo).where(Dispositivo.usuario_id == aid)))
            subs = list(db.scalars(select(SuscripcionPush).where(SuscripcionPush.usuario_id == aid)))
            for d in disp + subs:
                d.usuario_id = qid
            movido["dispositivos"], movido["suscripciones"] = [d.id for d in disp], [s.id for s in subs]
            # groups
            movido["grupos"] = []
            for g in _plan_grupos(db, queda, absorbida):
                m = db.get(MiembroGrupo, g["miembro_id"])
                if g["accion"] == "pasa":
                    grupos._congelar_recibos(db, [aid])
                    grupos._viaje().cierra(db, g["grupo_id"], aid)   # its km freeze under the absorbed account (grey), like leaving
                    m.usuario_id = qid
                    db.flush()
                    grupos._viaje().entra(db, g["grupo_id"], qid, hoy, reloj)
                    movido["grupos"].append({"grupo_id": g["grupo_id"], "accion": "pasa", "miembro_id": m.id})
                else:
                    movido["grupos"].append({"accion": g["accion"], **_salir_de_grupo(db, m, aid)})
            # pending invitations to or from the absorbed account are cancelled (not moved); the undo does not bring them back
            movido["invitaciones_canceladas"] = list(db.scalars(select(InvitacionPersona.id).where(
                InvitacionPersona.estado == "pendiente", sa.or_(InvitacionPersona.de_id == aid, InvitacionPersona.para_id == aid))))
            invitaciones_persona.cancelar(db, de_id=aid)
            invitaciones_persona.cancelar(db, para_id=aid)
            # sessions of the absorbed account close (devices were moved above and keep their own session id)
            movido["sesiones_cerradas"] = db.execute(sa.delete(Sesion).where(Sesion.usuario_id == aid)).rowcount
            absorbida.fusionada_en = qid
            token = auth.nuevo_token()
            f = Fusion(queda_id=qid, absorbida_id=aid, metodo="admin" if por_admin else metodo, movido=movido,
                       deshacer_token_hash=auth.hash_token(token))
            db.add(f)
            db.commit()
        except Exception:
            db.rollback()
            raise
    f.token = token
    return f


def _libre_para(db: Session, correo: str, ignorar_fila: int | None, uid: int) -> bool:
    otro = db.scalar(select(Usuario.id).where(Usuario.correo == correo, Usuario.id != uid))
    fila = db.scalar(select(CorreoCuenta.id).where(CorreoCuenta.correo == correo, CorreoCuenta.id != (ignorar_fila or 0)))
    return otro is None and fila is None


def fusion_por_token(db: Session, token: str) -> Fusion | None:
    """The merge an undo link points at (not undone, younger than DIAS_DESHACER), or None."""
    f = db.scalar(select(Fusion).where(Fusion.deshacer_token_hash == auth.hash_token(token or "")))
    if f is None or f.deshecha_en is not None or f.creado < ahora() - timedelta(days=DIAS_DESHACER):
        return None
    return f


def deshacer(db: Session, fusion: Fusion, *, hoy: date | None = None, reloj=None) -> Fusion:
    """Reverses exactly what `fusion.movido` lists. Raises FusionError «ya_deshecha» if already undone, «no_se_puede» if one of the
    accounts is gone or the original main email was taken meanwhile. Whatever the person removed from the account that stays in
    the meantime (an email, a membership) is not forced back."""
    from . import grupos
    fid = fusion.id
    db.commit()
    with _TURNO:
        try:
            db.expire_all()
            fusion = db.get(Fusion, fid, populate_existing=True)
            if fusion.deshecha_en is not None:
                raise FusionError("ya_deshecha")
            mv = fusion.movido
            _bloquear(db, fusion.queda_id, fusion.absorbida_id)
            queda, absorbida = db.get(Usuario, fusion.queda_id), db.get(Usuario, fusion.absorbida_id)
            if queda is None or absorbida is None or queda.borrado is not None or absorbida.borrado is not None \
                    or absorbida.fusionada_en != queda.id:
                raise FusionError("no_se_puede")
            hoy = hoy or ahora().date()
            qid, aid = queda.id, absorbida.id
            cp = mv["correo_principal"]
            if not _libre_para(db, cp["original"], cp["correo_cuenta_id"], aid):
                raise FusionError("no_se_puede")
            fila = db.get(CorreoCuenta, cp["correo_cuenta_id"])
            if fila is not None and fila.usuario_id == qid and fila.correo == cp["original"]:
                db.delete(fila)
            db.flush()
            absorbida.correo = cp["original"]
            for eid in mv["correos_extra"]:
                e = db.get(CorreoCuenta, eid)
                if e is not None and e.usuario_id == qid:
                    e.usuario_id = aid
            for campo in ("google_sub", "apple_sub"):
                sub = mv.get(campo)
                if sub and getattr(queda, campo) == sub and not getattr(absorbida, campo):
                    setattr(queda, campo, None)
                    db.flush()
                    setattr(absorbida, campo, sub)
            for modelo, ids in ((Dispositivo, mv["dispositivos"]), (SuscripcionPush, mv["suscripciones"])):
                for i in ids:
                    d = db.get(modelo, i)
                    if d is not None and d.usuario_id == qid:
                        d.usuario_id = aid
            for g in mv["grupos"]:
                gid = g["grupo_id"]
                if g["accion"] == "pasa":
                    m = db.get(MiembroGrupo, g["miembro_id"])
                    if m is not None and m.usuario_id == qid:
                        grupos._congelar_recibos(db, [qid])
                        grupos._viaje().cierra(db, gid, qid)
                        m.usuario_id = aid
                        db.flush()
                        grupos._viaje().entra(db, gid, aid, hoy, reloj)
                elif g["accion"] in ("ya_esta", "sale"):
                    from datetime import datetime
                    existe = db.get(grupos.Grupo, gid) is not None
                    ya = db.scalar(select(MiembroGrupo.id).where(MiembroGrupo.grupo_id == gid, MiembroGrupo.usuario_id == aid))
                    hay_lugar = existe and db.scalar(select(sa.func.count()).select_from(MiembroGrupo).where(MiembroGrupo.grupo_id == gid)) < grupos.MAX_MIEMBROS \
                        and len(grupos.grupos_de(db, aid)) < grupos.MAX_GRUPOS
                    if existe and ya is None and hay_lugar:
                        db.add(MiembroGrupo(grupo_id=gid, usuario_id=aid, rol=g["rol"], pausado=g["pausado"], chat_silenciado=g["chat_silenciado"],
                                            unido=datetime.fromisoformat(g["unido"])))
                        db.flush()
                        grupos._viaje().entra(db, gid, aid, hoy, reloj)
            absorbida.fusionada_en = None
            fusion.deshecha_en = ahora()
            fusion.deshacer_token_hash = None   # the link is one-use
            db.commit()
        except Exception:
            db.rollback()
            raise
    return fusion


def correos_de_aviso(fusion: Fusion, queda: Usuario) -> list[str]:
    """The two main emails that get «tus cuentas se unieron»: the one that stays and the absorbed account's original one."""
    return list(dict.fromkeys([queda.correo, fusion.movido["correo_principal"]["original"]]))


def avisar(settings, enviar, fusion: Fusion, queda: Usuario) -> None:
    """Mails both main emails «Tus cuentas se unieron… toca aquí para deshacerlo» with the one-use undo link (needs `fusion.token`)."""
    from dashboard import i18n
    idioma = queda.idioma or "es"
    url = f"{settings.base_url}/cuenta/deshacer-union/{fusion.token}"
    for correo in correos_de_aviso(fusion, queda):
        enviar(settings, correo, i18n.t("correo.union_asunto", idioma), i18n.t("correo.union_texto", idioma, url=url))
