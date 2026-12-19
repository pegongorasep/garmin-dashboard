"""Conexión C8: API del botón «Sincronizar» y de la franja de avance (POST/GET /api/sync).
Reutiliza `conexion.disparar` y `conexion.estado_secreto`; nunca expone sincronizaciones programadas."""
import logging
from datetime import timedelta

from fastapi import APIRouter, Depends, Request
from fastapi.responses import JSONResponse
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from . import conexion, sincronizar
from .deps import actual, formulario, get_db, settings as get_settings
from .github_app import InstalacionPerdida
from .modelos import Sincronizacion, Usuario, ahora

log = logging.getLogger("web.sync")
DISPAROS_POR_HORA = 6
RECIENTE_S = 60          # cuánto sigue visible «✓ ¡Listo!»
SIN_AVISOS_S = 20        # sin avisos del motor: se mira la corrida en GitHub
CACHE_S = 10
ESPERA_SIGUIENTE_S = 180   # entre un mes del historial y el siguiente: GitHub tarda en arrancar la corrida
PORCENTAJE = {"arranca": 5, "prepara": 15, "busca": 25, "encuentra": 30, "detalles": 30, "salud": 80, "sube": 90,
              "termina": 100}
URL_APP = "/conectar/github?para=conectado"
ACCIONES = {   # error -> (clave de texto, clave del botón, url | None, post tipo | None)
    "sin_key": ("sync.err_sin_key", "sync.b_poner", "/bienvenida?paso=4", None),
    "nombre_mal": ("sync.err_nombre_mal", "sync.b_corregir", "/bienvenida?paso=4", None),
    "key_rechazada": ("sync.err_key_rechazada", "sync.b_garmin", "https://connect.garmin.com/", None),
    "otra": ("sync.err_otra", "sync.b_otra", None, "normal"),
}


def porcentaje(s: Sincronizacion, mes: int | None = None) -> float:
    """Con `mes` (historial por bloques) la barra cuenta todo el año: los meses hechos más lo que va el paso, entre BLOQUES.
    Nunca llega a 100 antes de `ok`."""
    if mes is not None:
        if s.estado == "ok":
            return 100
        pct = round((mes * 100 + _paso(s)) / sincronizar.BLOQUES, 1)
        return min(pct, 99.9)
    return _paso(s)


def _paso(s: Sincronizacion) -> int:
    if s.estado == "ok":
        return 100
    if s.paso == "detalles" and s.total:
        return 30 + round(45 * max(0, min(s.hechos or 0, s.total)) / s.total)
    return PORCENTAJE.get(s.paso or "arranca", 5) if s.estado != "esperando" else 5


def tope(s: Sincronizacion, mes: int | None = None) -> float:
    """Porcentaje donde empieza el paso siguiente: la barra gatea hacia él sin llegar (el JS solo anima entre `porcentaje` y `tope`)."""
    pct = _paso(s)
    if s.estado in ("ok", "error"):
        return porcentaje(s, mes)
    if s.estado != "esperando" and s.paso == "detalles" and s.total:
        i = max(0, min(s.hechos or 0, s.total))
        t = 30 + round(45 * (i + 1) / s.total) if i < s.total else PORCENTAJE["salud"]
    else:
        t = min((v for v in PORCENTAJE.values() if v > pct), default=100)
    return t if mes is None else round((mes * 100 + t) / sincronizar.BLOQUES, 1)


def texto(s: Sincronizacion, t, mes: int | None = None) -> str:
    if s.estado == "ok":
        n = s.nuevas or 0
        if s.tipo == "historial" and s.hasta:   # el último mes: sus `nuevas` no dicen nada del año
            return t("sync.al_dia")
        base = t("sync.listo_n", n=n) if n > 1 else t("sync.listo_1") if n == 1 else t("sync.al_dia")
        return base
    if s.estado == "error":
        return t(ACCIONES.get(s.error or "otra", ACCIONES["otra"])[0]) if not (
            s.tipo == "historial" and s.error == "otra") else t("sync.falta_historial")
    paso = s.paso if s.estado == "corriendo" and s.paso in PORCENTAJE else "arranca"
    if paso == "encuentra" and s.nuevas is not None:   # el tubo nuevo manda los ids: se cuenta solo lo nuevo
        n = s.nuevas
        out = t("sync.encuentra_nuevas_n", n=n) if n > 1 else t("sync.encuentra_nuevas_1") if n == 1 else t("sync.encuentra_nuevas_0")
    elif paso == "encuentra" and s.total is not None:
        out = t("sync.encuentra", total=s.total)
    elif paso == "detalles" and s.total:
        out = t("sync.detalles", hechos=min(s.hechos or 0, s.total), total=s.total)
    else:
        out = t("sync.p_" + ("sube" if paso == "termina" else paso))
    if s.tipo == "historial" and mes is not None:   # en todos los pasos: el mes en que va
        out += nota_mes(mes, t)
    elif s.tipo == "historial" and paso in ("busca", "encuentra", "detalles"):   # motor viejo: baja todo de golpe
        out += t("sync.nota_historial")
    return out


def nota_mes(mes: int, t) -> str:
    return t("sync.nota_bloque", n=mes + 1, total=sincronizar.BLOQUES)


def accion(s: Sincronizacion, t) -> dict | None:
    if s.estado != "error":
        return None
    err = s.error if s.error in ACCIONES else "otra"
    _, boton, url, post = ACCIONES[err]
    if s.tipo == "historial" and err == "otra":
        return {"texto": t("sync.b_reintentar"), "post": {"url": "/api/sync", "tipo": "historial"}}
    if url:
        return {"texto": t(boton), "url": url}
    return {"texto": t(boton), "post": {"url": "/api/sync", "tipo": post}}


def a_json(s: Sincronizacion, t, u: Usuario | None = None) -> dict:
    hace = None
    if s.terminada is not None:
        hace = max(0, int((ahora() - s.terminada).total_seconds()))
    mes = sincronizar.indice_mes(s, u, ahora().date()) if s.tipo == "historial" else None
    if mes is not None and s.estado == "ok" and u is not None and not u.historial_pendiente:
        mes = sincronizar.BLOQUES - 1   # el historial terminó (también antes del mes 12): se ve como el último mes
    return {"estado": s.estado, "tipo": s.tipo, "paso": s.paso, "hechos": s.hechos, "total": s.total,
            "nuevas": s.nuevas, "error": s.error, "texto": texto(s, t, mes), "porcentaje": porcentaje(s, mes), "tope": tope(s, mes),
            "terminada_hace_s": hace, "accion": accion(s, t), "mes": _mes_json(mes)}


def _mes_json(mes: int | None) -> dict | None:
    return {"n": mes + 1, "total": sincronizar.BLOQUES} if mes is not None else None


def _reciente(db: Session, uid: int) -> Sincronizacion | None:
    """La última terminada (no programada) dentro de RECIENTE_S."""
    s = db.scalar(select(Sincronizacion).where(
        Sincronizacion.usuario_id == uid, Sincronizacion.estado.in_(("ok", "error")),
        Sincronizacion.tipo != "programada").order_by(Sincronizacion.terminada.desc(), Sincronizacion.id.desc()).limit(1))
    if s is not None and s.terminada is not None and ahora() - s.terminada <= timedelta(seconds=RECIENTE_S):
        return s
    return None


def _corrida(cache: dict, gh, u: Usuario, s: Sincronizacion) -> dict | None:
    """La corrida de esta sincronización según GitHub (consulta cacheada CACHE_S por persona)."""
    ahora_t = ahora()
    previo = cache.get(u.id)
    if previo and (ahora_t - previo[0]).total_seconds() < CACHE_S:
        runs = previo[1]
    else:
        desde = (s.creada - timedelta(minutes=1)).strftime("%Y-%m-%dT%H:%M:%SZ")
        runs = gh.corridas(u.gh_instalacion, u.repo, desde=desde)
        cache[u.id] = (ahora_t, runs)
    if s.run_id is not None:
        return next((r for r in runs if r["id"] == s.run_id), None)
    marca = (s.creada - timedelta(seconds=30)).strftime("%Y-%m-%dT%H:%M:%SZ")
    candidatas = [r for r in runs if (r.get("created_at") or "") >= marca and r.get("event") == "workflow_dispatch"]
    return min(candidatas, key=lambda r: r["created_at"]) if candidatas else None


def revisar_corrida(app, settings, cache: dict, db: Session, u: Usuario, viva: Sincronizacion) -> None:
    """Viva sin avisos del motor: si la corrida ya terminó mal, la sincronización termina en `otra`."""
    if (ahora() - viva.actualizada).total_seconds() <= SIN_AVISOS_S or not conexion._gh_listo(u):
        return
    db.commit()   # suelta la conexión mientras responde GitHub
    try:
        r = _corrida(cache, conexion.app_de(app, settings), u, viva)
    except InstalacionPerdida:
        conexion.soltar_instalacion(db, u)
        return
    except Exception as e:   # noqa: BLE001  GitHub caído: se sigue mostrando lo que hay
        log.warning("no se pudo leer la corrida de %s: %s", u.id, getattr(e, "status", type(e).__name__))
        return
    if r and r.get("status") == "completed" and r.get("conclusion") in ("failure", "cancelled", "timed_out"):
        db.refresh(viva)
        if viva.estado in sincronizar.VIVAS:
            sincronizar.terminar(db, viva, ok=False, error="otra")


def sync_ui(settings, u: Usuario) -> dict | None:
    """`ui.sync` del data.json: None (sin la GitHub App configurada) deja el default de siempre."""
    if not settings.app_github or not u.repo_id:   # without the tube (phone sources) there is no sync button, bar or authorize prompt
        return None
    listo = conexion._gh_listo(u)
    return {"puede": listo, "url_autorizar": URL_APP if u.repo_id and not listo else None, "historial_pendiente": bool(u.historial_pendiente),
            "key_rechazada": u.key_rechazada_desde is not None,
            "migrar": bool(u.repo_id and not u.gh_instalacion),
            "repo": u.repo or None}   # C11b: conectado a la manera vieja: se le guía a autorizar


def _historial_fallido(db: Session, u: Usuario) -> Sincronizacion | None:
    """«Falta tu historial»: la comprobación salió bien y la última bajada del historial terminó en error (sin límite de tiempo)."""
    if not u.historial_pendiente:
        return None
    s = db.scalar(select(Sincronizacion).where(Sincronizacion.usuario_id == u.id, Sincronizacion.tipo == "historial")
                  .order_by(Sincronizacion.id.desc()).limit(1))
    return s if s is not None and s.estado == "error" else None


def _entre_meses(db: Session, settings, u: Usuario, t) -> dict | None:
    """Entre un mes del historial y el siguiente aún no hay sincronización viva: sin esto la franja vería un hueco y dejaría de
    preguntar. Con el último mes bien terminado: un estado vivo («esperando») por ESPERA_SIGUIENTE_S; pasado ese tiempo, el
    error «Falta tu historial» con Reintentar. Solo con la GitHub App y sin escribir nada."""
    if not (u.historial_pendiente and settings.app_github and conexion._gh_listo(u)):
        return None
    ult = db.scalar(select(Sincronizacion).where(Sincronizacion.usuario_id == u.id, Sincronizacion.tipo.in_(("historial", "comprobacion")))
                    .order_by(Sincronizacion.id.desc()).limit(1))
    if ult is not None and ult.estado in sincronizar.VIVAS:   # nació entre la consulta de la viva y esta
        return a_json(ult, t, u)
    if ult is None or ult.estado != "ok":
        return None
    hechos = sincronizar.hechos_de(u, ahora().date())
    hace = max(0, int((ahora() - (ult.terminada or ult.actualizada)).total_seconds()))
    pct = round(hechos * 100 / sincronizar.BLOQUES, 1)
    base = {"tipo": "historial", "hechos": None, "total": None, "nuevas": None, "terminada_hace_s": None, "mes": _mes_json(hechos),
            "porcentaje": pct, "tope": pct}
    if hace < ESPERA_SIGUIENTE_S:
        return {**base, "estado": "esperando", "paso": None, "error": None, "accion": None,
                "tope": round((hechos * 100 + PORCENTAJE["arranca"]) / sincronizar.BLOQUES, 1),
                "texto": t("sync.p_arranca") + nota_mes(hechos, t)}
    return {**base, "estado": "error", "paso": None, "error": "otra", "texto": t("sync.falta_historial"), "terminada_hace_s": hace,
            "accion": {"texto": t("sync.b_reintentar"), "post": {"url": "/api/sync", "tipo": "historial"}}}


router = APIRouter()


def estado_de(request: Request, db: Session, settings, usuario: Usuario) -> dict:
    """Lo que pinta la franja de `usuario`: {"sinc": {...} | None}. Lo usan /api/sync (la propia) y /admin/sync/<id>."""
    if not usuario.repo_id:   # phone sources: no tube, so never a bar
        return {"sinc": None}
    viva = sincronizar.actual(db, usuario.id)
    if viva is not None:
        cache = request.app.state.__dict__.setdefault("sync_cache", {})   # uno por app
        revisar_corrida(request.app, settings, cache, db, usuario, viva)
        if not conexion._gh_listo(usuario):   # se soltó la instalación: se responde como sin app
            return {"sinc": None}
        db.refresh(viva)
    s = viva if viva is not None and viva.estado in sincronizar.VIVAS else None
    if s is None:
        entre = _entre_meses(db, settings, usuario, request.state.t)
        if entre is not None:
            return {"sinc": entre}
        s = _reciente(db, usuario.id) or _historial_fallido(db, usuario)
    return {"sinc": a_json(s, request.state.t, usuario) if s is not None else None}


def pedir_de(request: Request, db: Session, settings, usuario: Usuario, pedido: str | None, *, limite: bool = True, sin_app=None):
    """Pide una sincronización de `usuario` (botón propio o el admin). `limite=False` (admin): sin el tope de 6 por hora.
    `sin_app` = la respuesta cuando no hay GitHub App (la propia manda a autorizar)."""
    t = request.state.t
    sin_app = sin_app or JSONResponse({"error": "sin_app", "url": URL_APP}, status_code=409)
    if not conexion._gh_listo(usuario):
        return sin_app
    viva = sincronizar.actual(db, usuario.id)
    if viva is not None:
        return {"sinc": a_json(viva, t, usuario), "nueva": False}
    tipo = "historial" if usuario.historial_pendiente else "treinta" if pedido == "treinta" else "normal"
    desde = ahora() - timedelta(hours=1)
    hechos = db.scalar(select(func.count()).select_from(Sincronizacion).where(
        Sincronizacion.usuario_id == usuario.id, Sincronizacion.tipo != "programada", Sincronizacion.creada > desde,
        ~((Sincronizacion.tipo == "historial") & (Sincronizacion.estado == "ok"))))   # los meses del historial que llegan solos no cuentan
    if limite and hechos >= DISPAROS_POR_HORA:
        return JSONResponse({"error": "limite", "texto": t("sync.limite")}, status_code=429)
    gh = conexion.app_de(request.app, settings)
    db.commit()   # suelta la conexión mientras responde GitHub
    try:
        secreto, _ = conexion.estado_secreto(gh.secretos(usuario.gh_instalacion, usuario.repo))
    except InstalacionPerdida:
        conexion.soltar_instalacion(db, usuario)
        return sin_app
    except Exception as e:   # noqa: BLE001
        log.warning("no se pudieron leer los secretos de %s: %s", usuario.id, getattr(e, "status", type(e).__name__))
        secreto = "otra"
    if secreto != "listo":
        sinc, _ = sincronizar.pedir(db, usuario, tipo)
        sincronizar.terminar(db, sinc, ok=False, error={"falta": "sin_key", "nombre_mal": "nombre_mal"}.get(secreto, "otra"))
        return {"sinc": a_json(sinc, t, usuario), "nueva": True}
    sinc = conexion.disparar(db, usuario, tipo, gh)
    if sinc is None:   # desinstalaron la app: disparar soltó la instalación
        return sin_app
    return {"sinc": a_json(sinc, t, usuario), "nueva": True}


@router.get("/api/sync")
def api_sync_estado(request: Request, usuario=Depends(actual), db=Depends(get_db), settings=Depends(get_settings)):
    if usuario is None:
        return JSONResponse({"error": "Entra primero."}, status_code=401)
    return estado_de(request, db, settings, usuario)


@router.post("/api/sync")
def api_sync_pedir(request: Request, form=Depends(formulario), usuario=Depends(actual), db=Depends(get_db), settings=Depends(get_settings)):
    if usuario is None:
        return JSONResponse({"error": "Entra primero."}, status_code=401)
    return pedir_de(request, db, settings, usuario, form.get("tipo"))
