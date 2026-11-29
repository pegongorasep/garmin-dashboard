"""N2 y N3: avisos push de Juntos (reacciones y comentarios) y de cambios hechos por otra persona o por la IA. Lógica sin rutas.

Todo corre DESPUÉS de que la acción principal ya se guardó (commit) y nunca lanza: si algo falla, la acción no cambia.
Los nombres son los mismos que ya se ven en Juntos (`grupos.nombre_de`, solo si quien recibe ve a esa persona). Nunca sale el texto
del comentario ni el nombre de la actividad. Cada aviso va en el idioma de la cuenta de quien lo recibe.
"""
import hashlib
import logging
from datetime import timedelta, timezone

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


def cumple_sesion(data: dict, actividad: dict) -> bool:
    """¿Esa corrida completa con certeza una sesión del plan? Solo lee el `data.json` ya calculado (sin ids): en su día tiene que
    haber exactamente una corrida con esos minutos (el motor asigna las sesiones por fecha y minutos), con esos km, y con una
    sesión «hecha»; y ninguna otra corrida de esa semana sin sesión (pudo quitársela). Ante cualquier duda, no."""
    dia = str(actividad.get("startTimeLocal") or "")[:10]
    minutos = round(actividad["duration"] / 60)
    km = (actividad.get("distance") or 0) / 1000
    km = round(km, 2) if km >= 0.05 else None   # como `actividades_del_dia`
    semana = next((s for s in data.get("semanas_hoy") or [] if any(d.get("fecha") == dia for d in s.get("dias") or [])), None)
    if semana is None:
        return False
    corridas = [(d.get("fecha"), x) for d in semana.get("dias") or [] for x in d.get("actividades") or [] if x.get("cat") == "run"]
    iguales = [x for f, x in corridas if f == dia and x.get("minutos") == minutos]
    if len(iguales) != 1 or iguales[0].get("km") != km or (iguales[0].get("sesion") or {}).get("estado") != "hecha":
        return False
    # Con la semana llena, una corrida nueva puede quedarse la sesión de otra (que pasa a extra): no cumplió nada nuevo.
    return all(x.get("sesion") for _, x in corridas if x is not iguales[0])


def _sesion_cumplida(db, settings, u: Usuario, actividad: dict, ahora_utc) -> bool:
    """`cumple_sesion` con el data.json recién calculado. Un fallo del cálculo deja el aviso simple."""
    from . import calculo   # aquí adentro: calculo -> cambios -> avisos
    try:
        if not settings.cookie_segura or not push.puede_recibir(db, u, "corrida"):   # nadie lo recibiría: no se calcula
            return False
        return cumple_sesion(calculo.calcular_base(db, u, ahora_utc), actividad)
    except Exception as e:   # noqa: BLE001
        log.warning("avisos: sesión de la corrida (%s)", type(e).__name__)
        try:
            db.rollback()
        except Exception:   # noqa: BLE001
            pass
        return False


def corrida(db, settings, u: Usuario, nuevas: list, mandar=None, ahora_utc=None) -> int:
    """Un solo aviso por subida con las corridas nuevas («Ya llegó tu corrida: 5.2 km»; si es una y completa una sesión, agrega
    «sesión cumplida»; varias: «Llegaron 2 corridas nuevas»). La clave es un hash de sus ids (sin ids de Garmin en claro). Nunca lanza."""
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
            if _sesion_cumplida(db, settings, u, nuevas[0], ahora_utc):
                k = "notif.corrida_sesion_km_x" if km else "notif.corrida_sesion_x"
            else:
                k = "notif.corrida_km_x" if km else "notif.corrida_x"

            def texto(idioma):
                return i18n.t("notif.prueba_t", idioma), i18n.t(k, idioma, km=km)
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
        corrida(db, request.app.state.settings, u, corridas_nuevas(db, u, actividades, previas, hoy), request.app.state.mandar_push,
                request.app.state.reloj().astimezone(timezone.utc).replace(tzinfo=None))
    except Exception as e:   # noqa: BLE001
        log.warning("avisos: corrida llegada (%s)", type(e).__name__)


# --- N4: te faltan sesiones (una vez por semana, lo dispara `python -m web.cli notificar-semana`) ---

MARCAS_SIN_AVISO = ("enfermedad", "viaje")   # `lesion` ya llega como «enfermedad» (`construir/semanas.marcas_semana`)
TARJETAS_SIN_AVISO = ("sin_plan", "plan_terminado", "pausa")


def pendientes_semana(data: dict):
    """(lunes ISO, sesiones pendientes) de la semana en curso, o None si no toca avisar: sin plan, plan terminado o en pausa,
    semana marcada con enfermedad/lesión/viaje, o nada pendiente. Solo lee el `data.json` ya calculado (las reglas viven en el motor)."""
    if ((data.get("hoy") or {}).get("tarjeta") or {}).get("tipo") in TARJETAS_SIN_AVISO:
        return None
    semanas, idx = data.get("semanas_hoy") or [], data.get("semana_hoy_idx") or 0
    actual = semanas[idx] if 0 <= idx < len(semanas) else None
    if not actual or not actual.get("plan") or actual.get("estado") != "actual":
        return None
    marcada = next((w for w in (data.get("plan") or {}).get("semanas") or [] if w.get("n") == actual.get("n")), None) or {}
    if set(marcada.get("marcas") or [marcada.get("marca")]) & set(MARCAS_SIN_AVISO):
        return None
    n = sum(1 for s in actual.get("sesiones") or [] if s.get("estado") == "pendiente")
    return (actual["inicio"], n) if n else None


def aviso_semana(u: Usuario, lunes: str, n: int) -> push.Aviso:
    def texto(idioma):
        return i18n.t("notif.prueba_t", idioma), i18n.t("notif.semana_uno_x" if n == 1 else "notif.semana_x", idioma, n=n)
    return push.Aviso(u, "semana", texto, URL_HOY, "semana", clave=f"semana:{lunes}")


def semana(db, settings, ahora_utc=None, ensayo: bool = False, mandar=None) -> dict:
    """Aviso semanal «Te faltan N sesiones». Devuelve SOLO cuentas: revisadas, con_pendientes, avisadas, errores.
    Primero filtra por notificaciones encendidas y suscripción vigente (consulta barata) y solo calcula a esas personas. Con `ensayo` no manda ni guarda nada.
    Idempotente: la clave `semana:<lunes>` impide repetir. Una persona que falla (log solo con el tipo de error) no detiene a las demás."""
    from . import calculo
    from .modelos import NotificacionApagada, Sesion, SuscripcionPush
    cuentas = {"revisadas": 0, "con_pendientes": 0, "avisadas": 0, "errores": 0}
    ahora_utc = ahora_utc or ahora()
    ids = sorted(set(db.scalars(
        select(Usuario.id).join(SuscripcionPush, SuscripcionPush.usuario_id == Usuario.id)
        .join(Sesion, Sesion.id == SuscripcionPush.sesion_id)
        .where(Usuario.borrado.is_(None), Usuario.notificaciones.is_(True), Sesion.usuario_id == Usuario.id, Sesion.expira > ahora())
        .where(~select(NotificacionApagada.usuario_id).where(NotificacionApagada.usuario_id == Usuario.id, NotificacionApagada.tipo == "semana").exists()))))
    for uid in ids:
        cuentas["revisadas"] += 1
        try:
            u = db.get(Usuario, uid)
            p = pendientes_semana(calculo.calcular(db, u, ahora_utc))
            if p is None:
                continue
            cuentas["con_pendientes"] += 1
            if not ensayo and push.notificar_varios(db, settings, [aviso_semana(u, *p)], mandar):
                cuentas["avisadas"] += 1
        except Exception as e:   # noqa: BLE001
            log.warning("avisos: semana (%s)", type(e).__name__)
            cuentas["errores"] += 1
            try:
                db.rollback()
            except Exception:   # noqa: BLE001
                pass
    return cuentas
