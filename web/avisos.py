"""N2 y N3: avisos push de Juntos (reacciones y comentarios) y de cambios hechos por otra persona o por la IA. Lógica sin rutas.

Todo corre DESPUÉS de que la acción principal ya se guardó (commit) y nunca lanza: si algo falla, la acción no cambia.
Los nombres son los mismos que ya se ven en Juntos (`grupos.nombre_de`, solo si quien recibe ve a esa persona). Nunca sale el texto
del comentario ni el nombre de la actividad. Cada aviso va en el idioma de la cuenta de quien lo recibe.
"""
import hashlib
import logging
from datetime import timedelta

from sqlalchemy import select

from dashboard import i18n

from . import grupos, permisos, push
from .modelos import Cambio, Comentario, NotificacionEnviada, Usuario, ahora

log = logging.getLogger("web.avisos")

URL_JUNTOS = "/#juntos"
ESPERA_COACH = timedelta(minutes=10)    # máximo un aviso de cambios por atleta en este lapso
CLAVE_COACH = "coach:"
PENDIENTES = "avisar_cambios"           # llave de `db.info`: ids de cambios que esperan su aviso


def _nombre(db, recibe: Usuario, autor: Usuario, idioma: str) -> str:
    """El nombre del autor tal como lo vería quien recibe en Juntos; si no lo ve, «Alguien»."""
    return grupos.nombre_de(autor) if permisos.puede_ver_social(db, recibe, autor.id) else i18n.t("notif.alguien", idioma)


def reaccion(db, settings, reactor: Usuario, dueno_id: int, clave: str, mandar=None) -> int:
    """Una reacción NUEVA avisa al dueño de la actividad (no a uno mismo). Una sola vez por reactor y actividad."""
    try:
        if dueno_id == reactor.id:
            return 0
        dueno = db.get(Usuario, dueno_id)
        if dueno is None:
            return 0
        texto = lambda idioma: (i18n.t("notif.prueba_t", idioma), i18n.t("notif.reaccion_x", idioma, nombre=_nombre(db, dueno, reactor, idioma)))   # noqa: E731
        return push.notificar(db, settings, dueno, "social", texto, URL_JUNTOS, f"reac:{clave}"[:60], clave=f"reac:{reactor.id}:{clave}", mandar=mandar)
    except Exception as e:   # noqa: BLE001
        log.warning("avisos: reacción (%s)", type(e).__name__)
        return 0


def comentario(db, settings, autor: Usuario, dueno_id: int, clave: str, mandar=None) -> int:
    """Un comentario nuevo avisa al dueño y a quienes ya comentaron ahí, menos al autor, y solo a quien todavía puede ver esa actividad.
    Un solo lote de envío para todos (3 s en total)."""
    from . import feed   # aquí adentro: feed -> calculo -> cambios -> avisos
    try:
        ids = {dueno_id, *db.scalars(select(Comentario.autor_id).where(Comentario.clave == clave, Comentario.dueno_id == dueno_id))}
        ids.discard(autor.id)
        avisos = []
        for uid in sorted(ids):
            u = db.get(Usuario, uid)
            if u is None or u.borrado is not None or not any(d.id == dueno_id for d in feed.duenos_visibles(db, u)):
                continue
            k = "notif.comentario_x" if uid == dueno_id else "notif.comentario_tambien_x"
            texto = lambda idioma, u=u, k=k: (i18n.t("notif.prueba_t", idioma), i18n.t(k, idioma, nombre=_nombre(db, u, autor, idioma)))   # noqa: E731
            avisos.append(push.Aviso(u, "social", texto, URL_JUNTOS, f"com:{clave}"[:60]))
        return push.notificar_varios(db, settings, avisos, mandar) if avisos else 0
    except Exception as e:   # noqa: BLE001
        log.warning("avisos: comentario (%s)", type(e).__name__)
        return 0


# --- cambios del coach o de la IA ---

def anotar_cambio(db, c: Cambio) -> None:
    """Lo llama `aplicar_cambio` tras su commit: anota que ese cambio merece aviso (otra persona lo hizo, o fue la IA).
    No hace red; quien cierra la sesión (`enviar_pendientes`) lo manda."""
    if c.autor_id is not None and c.via in ("web", "coach", "ia") and (c.autor_id != c.atleta_id or c.via == "ia"):
        db.info.setdefault(PENDIENTES, []).append(c.id)


def enviar_pendientes(db, settings, mandar=None) -> None:
    """Manda los avisos anotados en esta sesión. Nunca lanza. Máximo uno por atleta cada 10 minutos."""
    ids = db.info.pop(PENDIENTES, None)
    if not ids:
        return
    for cid in ids:
        try:
            _cambio(db, settings, cid, mandar)
        except Exception as e:   # noqa: BLE001
            log.warning("avisos: cambio (%s)", type(e).__name__)
            try:
                db.rollback()
            except Exception:   # noqa: BLE001
                pass


def _cambio(db, settings, cambio_id: int, mandar) -> None:
    c = db.get(Cambio, cambio_id)
    if c is None or c.autor_id is None:
        return
    atleta, autor = db.get(Usuario, c.atleta_id), db.get(Usuario, c.autor_id)
    if atleta is None or autor is None:
        return
    reciente = db.scalar(select(NotificacionEnviada.id).where(
        NotificacionEnviada.usuario_id == atleta.id, NotificacionEnviada.clave.like(CLAVE_COACH + "%"),
        NotificacionEnviada.fecha > ahora() - ESPERA_COACH).limit(1))
    if reciente is not None:
        return
    from . import cambios
    nombre = cambios.nombre_de(db, autor.id)
    if c.via == "ia":
        k = "notif.coach_x_ia" if autor.id == atleta.id else "notif.coach_x_ia_de"
    else:
        k = "notif.coach_x_coach"
    texto = lambda idioma: (i18n.t("notif.coach_t", idioma), i18n.t(k, idioma, nombre=nombre))   # noqa: E731
    push.notificar(db, settings, atleta, "coach", texto, f"/historial#c{c.id}", "coach", clave=f"{CLAVE_COACH}{c.id}", mandar=mandar)


# --- N3: ya llegó tu corrida ---

RUN_TYPES = ("running", "treadmill_running", "trail_running", "track_running")   # los de `defaults.yaml`
URL_HOY = "/"


def corridas_nuevas(db, u: Usuario, actividades: list, previas: set, hoy) -> list:
    """Las corridas del paquete que no estaban en la base y cuya fecha local es hoy o ayer (en la zona de la persona)."""
    dias = {hoy.isoformat(), (hoy - timedelta(days=1)).isoformat()}
    vistas, nuevas = set(), []
    for a in actividades or []:
        i = str(a.get("id"))
        if i in previas or i in vistas or (a.get("activityType") or {}).get("typeKey") not in RUN_TYPES:
            continue
        vistas.add(i)
        if str(a.get("startTimeLocal") or "")[:10] in dias:
            nuevas.append(a)
    return nuevas


def corrida(db, settings, u: Usuario, nuevas: list, mandar=None) -> int:
    """Un solo aviso por subida con las corridas nuevas («Ya llegó tu corrida: 5.2 km»; varias: «2 corridas nuevas»).
    La clave es un hash de sus ids (sin ids de Garmin en claro). Nunca lanza."""
    try:
        if not nuevas:
            return 0
        ids = sorted(str(a["id"]) for a in nuevas)
        clave = "corrida:" + hashlib.sha256("|".join(ids).encode()).hexdigest()[:24]
        if len(nuevas) > 1:
            def texto(idioma):
                return i18n.t("notif.prueba_t", idioma), i18n.t("notif.corrida_varias_x", idioma, n=len(nuevas))
        else:
            metros = nuevas[0].get("distance")
            km = f"{metros / 1000:.1f}" if isinstance(metros, (int, float)) and not isinstance(metros, bool) and metros > 0 else None

            def texto(idioma):
                return i18n.t("notif.prueba_t", idioma), i18n.t("notif.corrida_km_x" if km else "notif.corrida_x", idioma, km=km)
        return push.notificar(db, settings, u, "corrida", texto, URL_HOY, "corrida", clave=clave, mandar=mandar)
    except Exception as e:   # noqa: BLE001
        log.warning("avisos: corrida (%s)", type(e).__name__)
        return 0


def corrida_llegada(db, request, u: Usuario, actividades: list, previas: set, avisar: bool) -> None:
    """Lo que llama el tubo tras guardar la subida. `avisar` ya dice si aplica (no es la primera ni la pidió la persona).
    Nunca lanza."""
    from . import ajustes_web   # aquí adentro: ajustes_web -> onboarding -> tubo -> avisos
    try:
        if not avisar:
            return
        hoy = ajustes_web.hoy_de(request.app.state.reloj, ajustes_web.crudo_de(db, u) or {})
        corrida(db, request.app.state.settings, u, corridas_nuevas(db, u, actividades, previas, hoy), request.app.state.mandar_push)
    except Exception as e:   # noqa: BLE001
        log.warning("avisos: corrida llegada (%s)", type(e).__name__)
