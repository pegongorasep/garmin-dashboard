"""El tubo de datos: cada repo manda su paquete con un token OIDC de GitHub Actions (sin tokens extra).

Verificación: firma RS256 con el JWKS de GitHub (caché 1 h), `iss`, `aud` (= OIDC_AUDIENCE), `exp` y que el workflow
llamado sea `motor.yml` del repo de Pedro en `stable` o `main`. El repositorio debe estar vinculado antes mediante
la GitHub App."""
import gzip
import json
import logging
import re
import time
import zlib
from datetime import datetime, timedelta, timezone

import httpx
import jwt
from fastapi import APIRouter, Depends, Request
from fastapi.responses import JSONResponse
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from dashboard import paquete as paquete_mod

from . import avisos, cambios, datos, importar, registro, tube_farewell
from .deps import cuerpo, get_db
from .sources import dedupe
from .sources.standard import SOURCES
from .modelos import ActividadManual, Ajustes, Cambio, ConexionFuente, DatoGarmin, Sincronizacion, Subida, UsoDiario, Usuario, ahora

log = logging.getLogger("web.tubo")
ISSUER = "https://token.actions.githubusercontent.com"
WORKFLOW = "pegongorasep/garmin-dashboard/.github/workflows/motor.yml@"
REFS_OK = ("refs/tags/stable", "refs/heads/main")
DIAS_ACTIVIDADES = 120
DIAS_PRIMERA = 365
MAX_COMPRIMIDO = 10 * 1024 * 1024
MAX_DESCOMPRIMIDO = 12 * 1024 * 1024
JWKS_SEGUNDOS = 3600


class TuboError(Exception):
    def __init__(self, status: int, mensaje: str, extra: dict | None = None):
        super().__init__(mensaje)
        self.status, self.mensaje, self.extra = status, mensaje, extra or {}


def jwks_de_github(url: str) -> dict:
    r = httpx.get(url, timeout=10)
    r.raise_for_status()
    return r.json()


def _jwks(app, settings) -> dict:
    cache = app.state.__dict__.setdefault("jwks_cache", {"t": 0.0, "datos": None})
    if cache["datos"] is None or time.time() - cache["t"] > JWKS_SEGUNDOS:
        fetch = getattr(app.state, "jwks_fetch", None) or jwks_de_github
        cache["datos"], cache["t"] = fetch(settings.jwks_url), time.time()
    return cache["datos"]


def verificar_token(token: str, settings, jwks: dict) -> dict:
    """Claims del token de GitHub Actions o TuboError."""
    try:
        kid = jwt.get_unverified_header(token).get("kid")
        llaves = {k.key_id: k for k in jwt.PyJWKSet.from_dict(jwks).keys}
        if kid not in llaves:
            raise TuboError(401, "llave desconocida")
        claims = jwt.decode(token, llaves[kid].key, algorithms=["RS256"], audience=settings.oidc_audience,
                            issuer=ISSUER, options={"require": ["exp", "iss", "aud"]})
    except jwt.PyJWTError:
        raise TuboError(401, "token no válido") from None
    ref = claims.get("job_workflow_ref") or ""
    if not (ref.startswith(WORKFLOW) and ref.endswith(REFS_OK)):
        raise TuboError(403, "workflow no autorizado")
    if not claims.get("repository_id") or not claims.get("repository_owner"):
        raise TuboError(401, "token sin repositorio")
    return claims


def vincular(db: Session, u: Usuario, repo: str, repo_id: int, owner_id, descripcion: str) -> None:
    """Deja al usuario ligado a ese repo y registra el cambio de sistema. No hace commit."""
    u.repo, u.repo_id = repo, repo_id
    tube_farewell.forget(db, u.id, repo_id)
    try:
        u.github_owner_id = int(owner_id)
    except (TypeError, ValueError):
        pass
    db.add(Cambio(atleta_id=u.id, autor_id=None, via="sistema", visto=True, descripcion=descripcion,
                  antes=None, despues={"repo": repo, "repo_id": repo_id}))


def usuario_del_token(db: Session, claims: dict) -> Usuario:
    """Busca al dueño de un repo ya vinculado. La autorización de repos nuevos ocurre mediante GitHub App."""
    try:
        repo_id = int(claims["repository_id"])
    except (TypeError, ValueError):
        raise TuboError(401, "token sin repositorio") from None
    u = db.scalar(select(Usuario).where(Usuario.repo_id == repo_id, Usuario.borrado.is_(None), Usuario.fusionada_en.is_(None)))
    if u is None:
        raise TuboError(403, "repo no vinculado")
    return u


def _entero(v):
    try:
        return int(v)
    except (TypeError, ValueError):
        return None


def tuvo_subida_ok(db: Session, usuario_id: int) -> bool:
    return db.scalar(select(Subida.id).where(Subida.usuario_id == usuario_id, Subida.ok.is_(True)).limit(1)) is not None


def con_reloj(db: Session, ids) -> set[int]:
    """Quiénes tienen Garmin conectado (alguna subida ok): el reloj del monito. Una consulta; solo ids."""
    ids = list(ids)
    if not ids:
        return set()
    return set(db.scalars(select(Subida.usuario_id).where(Subida.usuario_id.in_(ids), Subida.ok.is_(True)).distinct()))


def ultima_subida(db: Session, usuario_id: int):
    return db.scalar(select(Subida.fecha).where(Subida.usuario_id == usuario_id, Subida.ok.is_(True))
                     .order_by(Subida.fecha.desc()).limit(1))


USE_DAYS = 14   # a tube counts as «in use» when it uploaded in this window


def usage(db: Session, now: datetime) -> dict:
    """How many people still depend on the tube (counts only): the signal to delete it is `using` == 0. Test, deleted and merged accounts do not count."""
    if now.tzinfo is not None:
        now = now.astimezone(timezone.utc).replace(tzinfo=None)   # the tables keep naive UTC
    since = now - timedelta(days=USE_DAYS)
    linked = {u.id for u in db.scalars(select(Usuario).where(Usuario.borrado.is_(None), Usuario.fusionada_en.is_(None), Usuario.repo_id.is_not(None)))
              if not u.correo.lower().partition("@")[2].endswith(".test")}
    last = {u: f for u, f in db.execute(select(Subida.usuario_id, func.max(Subida.fecha)).where(Subida.ok.is_(True)).group_by(Subida.usuario_id)) if u in linked}
    using = {u for u, f in last.items() if f >= since}
    phone = set(db.scalars(select(ConexionFuente.usuario_id).where(ConexionFuente.revoked_at.is_(None), ConexionFuente.last_used_at >= since)))
    phone |= set(db.scalars(select(ActividadManual.usuario_id).where(ActividadManual.origen.in_(SOURCES), ActividadManual.creada >= since)))
    opens = set(db.scalars(select(UsoDiario.usuario_id).where(UsoDiario.evento == "abrir", UsoDiario.dia >= since.date())))
    return {"days": USE_DAYS, "linked": len(linked), "using": len(using), "with_phone": len(using & phone),
            "only_tube": len(using - phone), "only_tube_opens": len((using - phone) & opens),
            "still_running": tube_farewell.count_still_running(db, now)}


def report(db: Session, now: datetime) -> str:
    """The same counts as text, for `web.cli tubo-reporte`."""
    r = usage(db, now)
    return "\n".join([f"tubo conectado: {r['linked']}", f"subieron algo en {r['days']} días: {r['using']}", f"  ya tienen también el celular: {r['with_phone']}",
                      f"  dependen solo del tubo: {r['only_tube']} (abren la app: {r['only_tube_opens']})",
                      f"desconectados cuya copia sigue corriendo: {r['still_running']}",
                      "se puede borrar: " + ("sí" if r["using"] == 0 else "no")])


def instrucciones_de(db: Session, u: Usuario) -> dict:
    primera = not tuvo_subida_ok(db, u.id)
    return {"vinculado": True, "historial_desde": u.historial_desde or ((ahora().date() - timedelta(days=DIAS_PRIMERA)).isoformat() if primera else None),
            "dias_actividades": DIAS_PRIMERA if primera else DIAS_ACTIVIDADES}


PASOS = ("arranca", "prepara", "busca", "encuentra", "detalles", "salud", "sube", "termina")
ERRORES = ("sin_key", "nombre_mal", "key_rechazada", "otra")
MAX_CUENTA = 100000
MAX_REGISTRO = 4096   # bytes del registro que manda el workflow al terminar


def _entero_acotado(v):
    """Entero 0..MAX_CUENTA o None (los booleanos no cuentan)."""
    if isinstance(v, bool) or not isinstance(v, int) or not 0 <= v <= MAX_CUENTA:
        return None
    return v


def sinc_del_run(db: Session, u: Usuario, claims: dict):
    """Sincronización viva de esa corrida; si la corrida no se conoce, la viva sin corrida asignada. Si la corrida ya tuvo
    una sincronización y ninguna sigue viva (ya la cerró la subida), None: un aviso tardío no debe caer en la del mes siguiente."""
    from . import sincronizar
    run_id = _entero(claims.get("run_id"))
    if run_id is not None:
        s = db.scalar(select(Sincronizacion).where(Sincronizacion.usuario_id == u.id, Sincronizacion.run_id == run_id,
                                                   Sincronizacion.estado.in_(sincronizar.VIVAS))
                      .order_by(Sincronizacion.id.desc()).limit(1))
        if s is not None:
            return s
        if db.scalar(select(Sincronizacion.id).where(Sincronizacion.usuario_id == u.id, Sincronizacion.run_id == run_id).limit(1)):
            return None
    sincronizar.actual(db, u.id, incluir_programadas=True)   # caduca las vivas viejas
    programada = claims.get("event_name") == "schedule"
    vivas = [x for x in sincronizar._vivas(db, u.id, True) if (x.tipo == "programada") == programada
             and (run_id is None or x.run_id is None or x.run_id == run_id)]
    return vivas[0] if vivas else None


def avisar_key_rechazada(enviar, settings, u: Usuario) -> None:
    """Correo único del incidente «Garmin rechazó tu key» (con liga a /garmin/key). Nunca tumba la petición."""
    from dashboard import i18n
    idioma = u.idioma or "es"
    try:
        enviar(settings, u.correo, i18n.t("conexion.key_asunto", idioma),
               i18n.t("conexion.key_texto", idioma, liga=settings.base_url.rstrip("/") + "/garmin/key"))
    except Exception:   # noqa: BLE001
        log.warning("no se mandó el correo de key rechazada a %s", u.id, exc_info=True)


def instrucciones_v2(db: Session, u: Usuario, claims: dict, version: int = 2) -> dict:
    """Instrucciones del motor nuevo: según la sincronización viva (o una nueva), con rangos por tipo. Desde el motor 3
    el historial llega por bloques de un mes (`actividades_hasta`), del más nuevo al más viejo."""
    from . import sincronizar
    run_id = _entero(claims.get("run_id"))
    primera = not tuvo_subida_ok(db, u.id)
    sinc = sinc_del_run(db, u, claims)
    if sinc is None:
        if u.historial_pendiente:
            tipo = "historial"
        elif claims.get("event_name") == "schedule":
            tipo = "programada"
        else:
            tipo = "normal"
        sinc = Sincronizacion(usuario_id=u.id, tipo=tipo, estado="esperando")
        db.add(sinc)
        db.flush()
    if run_id is not None:
        sinc.run_id = run_id
    sincronizar.avanzar(db, sinc, "prepara")
    dias, semanas = sincronizar.rango(sinc.tipo, db, u)
    if primera and sinc.tipo != "comprobacion":
        dias, semanas = DIAS_PRIMERA, 16
    desde = u.historial_desde
    if not desde and (sinc.tipo == "historial" or (primera and sinc.tipo != "comprobacion")):
        desde = (ahora().date() - timedelta(days=DIAS_PRIMERA)).isoformat()
    out = {"vinculado": True, "historial_desde": desde, "dias_actividades": dias, "semanas_salud": semanas}
    if sinc.tipo == "historial" and version >= 3:
        sinc.hasta, semanas = sincronizar.bloque(u, ahora().date())
        out.update(dias_actividades=sincronizar.BLOQUE_DIAS, semanas_salud=semanas, actividades_hasta=sinc.hasta)
        db.commit()
    return out


def _descomprimir(cuerpo: bytes, encabezado: str) -> bytes:
    if len(cuerpo) > MAX_COMPRIMIDO:
        raise TuboError(413, "paquete demasiado grande")
    if "gzip" not in (encabezado or "").lower():
        if len(cuerpo) > MAX_DESCOMPRIMIDO:
            raise TuboError(413, "paquete demasiado grande")
        return cuerpo
    try:
        d = zlib.decompressobj(16 + zlib.MAX_WBITS)
        salida = d.decompress(cuerpo, MAX_DESCOMPRIMIDO + 1)
    except (zlib.error, gzip.BadGzipFile):
        raise TuboError(400, "gzip no válido") from None
    if len(salida) > MAX_DESCOMPRIMIDO or d.unconsumed_tail:
        raise TuboError(413, "paquete demasiado grande")
    return salida


def _importar_personales(db, u, pers) -> None:
    """Primera subida: si la web aún no tiene ajustes de esta persona, importa su config/plan/InBody. Nunca pisa y nunca
    tumba la subida (un config inválido se salta y queda en el log)."""
    if not pers or db.get(Ajustes, u.id) is not None:
        return
    try:
        nuevo, _ = importar.cambio_de_personales(pers.get("config"), pers.get("plan"), pers.get("inbody"))
        if nuevo:
            cambios.aplicar_cambio(db, u, None, "sistema", "Importado desde el repo en la primera subida", nuevo)
    except Exception:   # noqa: BLE001
        db.rollback()
        log.warning("no se importaron los archivos personales de %s", u.id, exc_info=True)


router = APIRouter()


def autenticar(request: Request, db: Session) -> Usuario:
    settings = request.app.state.settings
    auth = request.headers.get("authorization", "")
    if not auth.lower().startswith("bearer "):
        raise TuboError(401, "falta el token")
    try:
        claims = verificar_token(auth[7:].strip(), settings, _jwks(request.app, settings))
    except TuboError:
        raise
    except Exception:   # JWKS inalcanzable u otro fallo: no se adivina
        log.exception("no se pudo verificar el token")
        raise TuboError(503, "no se pudo verificar el token") from None
    request.state.claims = claims
    try:
        u = usuario_del_token(db, claims)
    except TuboError as e:
        if e.status == 403:   # a copy we already let go is still running: remember it, answer as always
            try:
                tube_farewell.stamp_attempt(db, int(claims["repository_id"]), request.app.state.reloj())
            except Exception:   # noqa: BLE001
                db.rollback()
                log.warning("tubo: attempt not stamped", exc_info=True)
        raise
    db.commit()   # suelta la conexión: lo que sigue es leer el cuerpo, que llega por la red
    return u

def error(e: TuboError):
    return JSONResponse({"error": e.mensaje, **e.extra}, status_code=e.status)

def _contexto_aviso(db, u: Usuario, request: Request):
    """(¿push personal «ya llegó tu corrida»?, ¿avisos al grupo y chat?, ids de actividades que ya estaban). Nada en la primera
    subida buena (es el historial). El push personal no va si la persona pidió la sincronización desde la web (está viendo la
    app); lo del grupo va siempre: `previas` deja solo lo nuevo y chat/grupo solo toman hoy y ayer."""
    if not tuvo_subida_ok(db, u.id):
        return False, False, set()
    sinc = sinc_del_run(db, u, request.state.claims)
    personal = sinc is None or sinc.tipo == "programada"
    previas = set(db.scalars(select(DatoGarmin.clave).where(DatoGarmin.usuario_id == u.id, DatoGarmin.tipo == "actividad")))
    return personal, True, previas


def _cerrar_sinc(db, u, request, ok, nuevas=None, fin=False):
    from . import sincronizar
    settings = request.app.state.settings
    try:
        sinc = sinc_del_run(db, u, request.state.claims)
        if sinc is not None:
            tipo = sinc.tipo
            sincronizar.terminar(db, sinc, ok=ok, error=None if ok else "otra", nuevas=nuevas, fin=fin)
            # tras la comprobación se pide el primer bloque del historial y tras cada bloque, el siguiente (si falta);
            # si uno falla queda en error y lo retoma la siguiente corrida (programada o el botón Sincronizar)
            if ok and tipo in ("comprobacion", "historial") and u.historial_pendiente:
                if settings.app_github and u.gh_instalacion:
                    from . import conexion
                    conexion.disparar(db, u, "historial", conexion.app_de(request.app, settings))
                else:
                    registro.renglon("WARNING", "historial sin siguiente mes: no hay GitHub App", u.id, {"tipo": tipo, "causa": "sin_app"})
    except Exception:   # noqa: BLE001  cerrar la sincronización nunca tumba la subida
        db.rollback()
        log.warning("no se cerró la sincronización de %s", u.id, exc_info=True)

@router.post("/api/tubo/instrucciones")
def instrucciones(request: Request, db=Depends(get_db)):
    try:
        u = autenticar(request, db)
        version = _entero(request.headers.get("x-motor-version", "").strip())
        if version is None:
            try:
                pedido = json.loads(cuerpo(request) or b"null")
            except ValueError:
                pedido = None
            version = _entero(pedido.get("motor_version")) if isinstance(pedido, dict) else None
        if version is None or version < 2:
            return instrucciones_de(db, u)   # motor viejo: exactamente lo de siempre
        return instrucciones_v2(db, u, request.state.claims, version)
    except TuboError as e:
        return error(e)

MAX_IDS_AVANCE = 400
_ID_OPACO = re.compile(r"[0-9a-f]{16}")   # el formato de `paquete.id_opaco`


def _ids_validos(ids) -> bool:
    return (isinstance(ids, list) and len(ids) <= MAX_IDS_AVANCE
            and all(isinstance(i, str) and _ID_OPACO.fullmatch(i) for i in ids))


@router.post("/api/tubo/avance")
def avance(request: Request, db=Depends(get_db)):
    from . import sincronizar
    try:
        u = autenticar(request, db)
        try:
            c = json.loads(cuerpo(request) or b"null")
        except ValueError:
            c = None
        if not isinstance(c, dict) or c.get("paso") not in PASOS:
            raise TuboError(422, "avance no válido")
        nums = {}
        for k in ("hechos", "total"):
            if c.get(k) is not None:
                nums[k] = _entero_acotado(c[k])
                if nums[k] is None:
                    raise TuboError(422, "avance no válido")
        err = c.get("error")
        if err is not None and not isinstance(err, str):
            raise TuboError(422, "avance no válido")
        ids = c.get("ids") if c["paso"] == "encuentra" else None
        if not _ids_validos(ids):
            ids = None   # un id malo no rompe el avance: se ignoran todos y el texto es el de siempre
    except TuboError as e:
        return error(e)
    if ids is not None:
        # una sola consulta: cuántas de las que Garmin lista aún no están guardadas
        guardadas = set(db.scalars(select(DatoGarmin.clave).where(
            DatoGarmin.usuario_id == u.id, DatoGarmin.tipo == "actividad", DatoGarmin.clave.in_(ids))))
        nums["nuevas"] = len(set(ids) - guardadas)
    sinc = sinc_del_run(db, u, request.state.claims)
    nuevo_incidente = False
    if err == "key_rechazada":
        nuevo_incidente = u.key_rechazada_desde is None   # uno por incidente, haya o no sincronización
    if sinc is not None:
        sincronizar.avanzar(db, sinc, c["paso"], **nums)
        if err:
            sincronizar.terminar(db, sinc, ok=False, error=err if err in ERRORES else "otra")
    elif err == "key_rechazada":
        sincronizar.marcar_key_rechazada(u)
        db.commit()
    if nuevo_incidente:
        avisar_key_rechazada(request.app.state.enviar, request.app.state.settings, u)
    return {"ok": True}

@router.post("/api/tubo/subida")
def subida(request: Request, db=Depends(get_db)):
    try:
        u = autenticar(request, db)
        crudo = _descomprimir(cuerpo(request), request.headers.get("content-encoding", ""))
        try:
            pq = json.loads(crudo)
        except ValueError:
            raise TuboError(400, "JSON no válido") from None
    except TuboError as e:
        return error(e)
    problemas = paquete_mod.validar(pq)
    motor = pq.get("motor") if isinstance(pq, dict) and isinstance(pq.get("motor"), str) else None
    if problemas:
        db.add(Subida(usuario_id=u.id, motor=motor, bytes=len(crudo), ok=False, error="; ".join(problemas)[:2000]))
        db.commit()
        registro.renglon("WARNING", "tubo: subida rechazada", u.id, {"problemas": len(problemas), "motor": _entero(motor)},
                         request.state.claims)   # solo la cuenta: el texto de los problemas puede nombrar claves del paquete
        _cerrar_sinc(db, u, request, False)
        return JSONResponse({"error": "paquete no válido", "problemas": problemas}, status_code=422)
    try:
        # N3: lo previo a guardar (qué corridas ya estaban, si hubo una subida buena, si la pidió la persona desde la web)
        avisar, grupo, previas = _contexto_aviso(db, u, request)
    except Exception as e:   # noqa: BLE001
        log.warning("tubo: contexto del aviso de corrida (%s)", type(e).__name__)
        avisar, grupo, previas = False, False, set()
    try:
        cuentas = datos.guardar_paquete(db, u.id, pq)
    except Exception as e:   # no se guarda a medias
        db.rollback()
        log.exception("falló guardar el paquete de %s", u.id)
        db.add(Subida(usuario_id=u.id, motor=motor, bytes=len(crudo), ok=False, error=type(e).__name__))
        db.commit()
        _cerrar_sinc(db, u, request, False)
        return JSONResponse({"error": "no se pudo guardar"}, status_code=500)
    db.commit()   # el paquete queda guardado antes de importar (un rollback ahí no debe tirarlo)
    _importar_personales(db, u, pq.get("personales"))
    db.add(Subida(usuario_id=u.id, motor=motor, bytes=len(crudo), ok=True))
    u.key_rechazada_desde = None   # una subida buena: la key vuelve a servir
    u.historial_desde = None   # el pedido pendiente se cumplió con esta subida
    db.commit()
    try:   # N4: llegó una actividad de Garmin que se encima con una salida de la app: la salida se oculta
        dedupe.hide_duplicates(db, u.id)
    except Exception:   # noqa: BLE001
        log.warning("no se revisaron las salidas de %s", u.id, exc_info=True)
    try:   # N3: «ya llegó tu corrida»; pase lo que pase, la respuesta al tubo es la misma
        avisos.corrida_llegada(db, request, u, (pq.get("archivos") or {}).get("activities"), previas, avisar, grupo)
    except Exception:   # noqa: BLE001
        log.warning("no se avisó la corrida de %s", u.id, exc_info=True)
    fin = request.headers.get("x-historial-fin", "").strip() == "1"   # el motor ya no encontró nada más viejo
    _cerrar_sinc(db, u, request, True, (cuentas.get("actividad") or {}).get("nuevos"), fin)
    return {"ok": True}


@router.post("/api/tubo/registro")
def registro_del_tubo(request: Request, db=Depends(get_db)):
    """El registro técnico que manda el workflow al terminar: solo campos de la lista blanca, a un renglón de log.
    No escribe en la base. Nunca falla por el contenido: lo raro se descarta."""
    try:
        u = autenticar(request, db)
        if _entero(request.headers.get("content-length")) is not None and int(request.headers["content-length"]) > MAX_REGISTRO:
            raise TuboError(413, "registro demasiado grande")
        crudo = cuerpo(request)
        if len(crudo) > MAX_REGISTRO:
            raise TuboError(413, "registro demasiado grande")
        try:
            c = json.loads(crudo or b"null")
        except ValueError:
            raise TuboError(400, "JSON no válido") from None
    except TuboError as e:
        return error(e)
    registro.del_tubo(u.id, request.state.claims, c)
    return {"ok": True}
