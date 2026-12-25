"""Web Push (N1): cifrado aes128gcm (RFC 8291), VAPID (RFC 8292) y envío. Lógica sin rutas.

- La llave VAPID sale de `SECRET_KEY` (HKDF con etiqueta fija): sin secretos nuevos. Si se rota, las suscripciones viejas fallan y se borran solas.
- El `sub` del JWT es `settings.base_url`, nunca el correo de una persona.
- Solo se manda a servidores de push conocidos (`host_permitido`), por https, sin redirecciones y con 3 s de tope en total.
- El interruptor es de la cuenta (`usuarios.notificaciones`, ver `estado`): solo con él encendido sale algo, a todos los
  dispositivos con una sesión vigente. Apagarlo no borra suscripciones.
- `notificar` nunca lanza. No guarda en logs endpoints, llaves ni cuerpos. No mantiene una transacción abierta mientras espera la red.
- En local (`BASE_URL` http://localhost) no manda nada, igual que no se mandan correos.
"""
import base64
import json
import logging
import os
import re
import threading
import time
from concurrent.futures import ThreadPoolExecutor, wait
from dataclasses import dataclass
from datetime import timedelta
from urllib.parse import urlsplit

import httpx
import jwt
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ec
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.hazmat.primitives.kdf.hkdf import HKDF
from sqlalchemy import delete, select
from sqlalchemy.exc import IntegrityError, SQLAlchemyError

from dashboard import i18n

from .db import deshacer
from .modelos import NotificacionApagada, NotificacionEnviada, Dispositivo, Sesion, SuscripcionPush, ahora

log = logging.getLogger("web.push")

TIPOS = ("social", "coach", "corrida", "semana", "domingo", "grupo", "grupo_hitos", "chat", "mencion", "invitacion_grupo")
MAX_POR_PERSONA = 10
DIAS_CLAVES = 60             # `notificaciones_enviadas` se poda al insertar
TOPE_S = 3.0                 # tiempo total de un envío (todos los dispositivos en paralelo)
VIDA_JWT = timedelta(hours=11)   # RFC 8292: máximo 24 h; aquí menos de 12
TTL_S = 86400
TTL_URGENTE_S = 3600   # chat: un mensaje de hace más de una hora ya no sirve como aviso
MAX_PAYLOAD = 3000           # bytes del JSON antes de cifrar
ETIQUETA_VAPID = b"ahilallevas/vapid/v1"
ORDEN_P256 = 0xFFFFFFFF00000000FFFFFFFFFFFFFFFFBCE6FAADA7179E84F3B9CAC2FC632551
_HOST_RE = re.compile(r"https://([a-z0-9.-]+)(/[\x21-\x7e]*)?")   # sin usuario, puerto, espacios, barras invertidas ni mayúsculas
_B64_RE = re.compile(r"[A-Za-z0-9_-]+")
_FIJOS = {"fcm.googleapis.com", "updates.push.services.mozilla.com"}
_SUFIJOS = (".push.apple.com", ".notify.windows.com")
_ESTADOS_BORRAR = (403, 404, 410)


# --- utilerías ---

def b64(datos: bytes) -> str:
    return base64.urlsafe_b64encode(datos).rstrip(b"=").decode()


def desb64(texto: str) -> bytes:
    """base64url sin relleno (o con él). Lanza ValueError si trae caracteres ajenos."""
    texto = (texto or "").rstrip("=")
    if not texto or not _B64_RE.fullmatch(texto):
        raise ValueError("base64 inválido")
    try:
        return base64.urlsafe_b64decode(texto + "=" * (-len(texto) % 4))
    except Exception as e:   # noqa: BLE001
        raise ValueError("base64 inválido") from e


def host_permitido(endpoint: str) -> bool:
    """https, sin puerto ni usuario, <= 1000 caracteres y solo servidores de push conocidos (`*.push.apple.com` pide el punto)."""
    if not isinstance(endpoint, str) or len(endpoint) > 1000:
        return False
    m = _HOST_RE.fullmatch(endpoint)
    if not m:
        return False
    host = m.group(1)
    if urlsplit(endpoint).hostname != host or host.endswith(".") or ".." in host:
        return False
    return host in _FIJOS or any(host.endswith(s) for s in _SUFIJOS)


def llave_publica_valida(p256dh: str) -> bytes:
    """65 bytes, punto sin comprimir y en la curva P-256. Devuelve los bytes; ValueError si no."""
    b = desb64(p256dh)
    if len(b) != 65 or b[0] != 4:
        raise ValueError("llave pública inválida")
    try:
        ec.EllipticCurvePublicKey.from_encoded_point(ec.SECP256R1(), b)
    except Exception as e:   # noqa: BLE001
        raise ValueError("llave pública inválida") from e
    return b


def auth_valido(auth: str) -> bytes:
    b = desb64(auth)
    if len(b) != 16:
        raise ValueError("auth inválido")
    return b


# --- VAPID (RFC 8292) ---

def llave_vapid(secret_key: str) -> ec.EllipticCurvePrivateKey:
    """Llave P-256 derivada de SECRET_KEY: HKDF-SHA256 con etiqueta fija -> 48 bytes -> escalar en 1..n-1."""
    b = HKDF(algorithm=hashes.SHA256(), length=48, salt=None, info=ETIQUETA_VAPID).derive(secret_key.encode())
    return ec.derive_private_key(int.from_bytes(b, "big") % (ORDEN_P256 - 1) + 1, ec.SECP256R1())


def _punto(llave: ec.EllipticCurvePublicKey) -> bytes:
    return llave.public_bytes(serialization.Encoding.X962, serialization.PublicFormat.UncompressedPoint)


def clave_publica(settings) -> str:
    """La llave pública VAPID (applicationServerKey) en base64url, para el navegador."""
    return b64(_punto(llave_vapid(settings.secret_key).public_key()))


def origen_de(endpoint: str) -> str:
    p = urlsplit(endpoint)
    return f"{p.scheme}://{p.netloc}"


def cabecera_vapid(settings, endpoint: str, ahora_ts: int | None = None) -> str:
    """`Authorization: vapid t=<JWT ES256>, k=<llave pública>` con aud = origen del endpoint, exp < 12 h y sub = base_url."""
    import time
    llave = llave_vapid(settings.secret_key)
    t = int(time.time()) if ahora_ts is None else ahora_ts
    token = jwt.encode({"aud": origen_de(endpoint), "exp": t + int(VIDA_JWT.total_seconds()), "sub": settings.base_url}, llave, algorithm="ES256")
    return f"vapid t={token}, k={b64(_punto(llave.public_key()))}"


# --- cifrado aes128gcm (RFC 8291) ---

def cifrar(payload: bytes, p256dh: bytes, auth: bytes, *, sal: bytes | None = None, efimera: ec.EllipticCurvePrivateKey | None = None) -> bytes:
    """Cuerpo cifrado de un mensaje de Web Push. `sal` y `efimera` solo se inyectan en las pruebas (vector del apéndice A)."""
    sal = sal if sal is not None else os.urandom(16)
    efimera = efimera or ec.generate_private_key(ec.SECP256R1())
    ua = ec.EllipticCurvePublicKey.from_encoded_point(ec.SECP256R1(), p256dh)
    como = _punto(efimera.public_key())
    compartido = efimera.exchange(ec.ECDH(), ua)
    ikm = HKDF(algorithm=hashes.SHA256(), length=32, salt=auth, info=b"WebPush: info\x00" + p256dh + como).derive(compartido)
    cek = HKDF(algorithm=hashes.SHA256(), length=16, salt=sal, info=b"Content-Encoding: aes128gcm\x00").derive(ikm)
    nonce = HKDF(algorithm=hashes.SHA256(), length=12, salt=sal, info=b"Content-Encoding: nonce\x00").derive(ikm)
    cifrado = AESGCM(cek).encrypt(nonce, payload + b"\x02", None)   # 0x02: último registro, sin relleno
    return sal + (4096).to_bytes(4, "big") + bytes([len(como)]) + como + cifrado


def _ruta_propia(url: str) -> str:
    """Solo rutas propias: empiezan con / y no con //, sin barras invertidas ni espacios."""
    ok = isinstance(url, str) and 1 <= len(url) <= 200 and url.startswith("/") and not url.startswith("//") and "\\" not in url \
        and not any(c.isspace() or ord(c) < 32 for c in url)
    return url if ok else "/"


def armar_payload(titulo: str, cuerpo: str, url: str, tag: str) -> bytes:
    """JSON corto {titulo, cuerpo, url, tag}, siempre < 3 KB."""
    d = {"titulo": str(titulo)[:80], "cuerpo": str(cuerpo)[:200], "url": _ruta_propia(url), "tag": str(tag or "")[:60]}
    b = json.dumps(d, ensure_ascii=False, separators=(",", ":")).encode()
    if len(b) > MAX_PAYLOAD:
        d["cuerpo"] = ""
        b = json.dumps(d, ensure_ascii=False, separators=(",", ":")).encode()
    return b[:MAX_PAYLOAD] if len(b) > MAX_PAYLOAD else b


def con_tipo(payload: bytes, tipo: str) -> bytes:
    """Agrega `tipo` (≤ 20 caracteres) a los datos de la notificación: `sw.js` lo manda a /api/uso al tocarla. Si no cabe, queda como estaba."""
    try:
        d = json.loads(payload)
        d["tipo"] = str(tipo or "")[:20]
        b = json.dumps(d, ensure_ascii=False, separators=(",", ":")).encode()
        return b if len(b) <= MAX_PAYLOAD else payload
    except ValueError:
        return payload


# --- envío ---

@dataclass
class Envio:
    endpoint: str
    cabeceras: dict
    cuerpo: bytes
    apns: bool = False  # iOS: HTTP/2 to APNs, the JWT is already in the headers
    fcm: bool = False   # N3: el token de acceso se pone al mandar (en el hilo del envío), no al preparar


URL_METADATA = "http://metadata.google.internal/computeMetadata/v1/instance/service-accounts/default/token"
_candado_token = threading.Lock()
_token_fcm: dict = {"valor": "", "vence": 0.0}


def token_acceso(cliente: httpx.Client | None = None) -> str:
    """Token OAuth de la cuenta de servicio de Cloud Run (servidor de metadatos), en caché hasta un minuto antes de vencer. "" si falla."""
    with _candado_token:
        if _token_fcm["valor"] and time.monotonic() < _token_fcm["vence"]:
            return _token_fcm["valor"]
        try:
            r = (cliente or httpx).get(URL_METADATA, headers={"Metadata-Flavor": "Google"}, timeout=TOPE_S)
            d = r.json() if r.status_code == 200 else {}
            _token_fcm["valor"] = str(d.get("access_token", ""))
            _token_fcm["vence"] = time.monotonic() + max(0, int(d.get("expires_in", 0)) - 60)
        except Exception as e:   # noqa: BLE001
            log.warning("push: token de FCM (%s)", type(e).__name__)
            _token_fcm["valor"] = ""
        return _token_fcm["valor"]


def _uno_fcm(cliente: httpx.Client, e: Envio) -> int | None:
    """FCM HTTP v1. Devuelve 404 si el token ya no sirve (404 o UNREGISTERED; un INVALID_ARGUMENT puede ser del mensaje y no borra); un 403/401 propio no borra nada."""
    acceso = token_acceso(cliente)
    if not acceso:
        return None
    r = cliente.post(e.endpoint, content=e.cuerpo, headers={**e.cabeceras, "Authorization": f"Bearer {acceso}"})
    if r.status_code == 404 or (r.status_code == 400 and "UNREGISTERED" in r.text):
        return 404
    return 401 if r.status_code == 403 else r.status_code


def _uno_apns(cliente: httpx.Client, e: Envio) -> int | None:
    """APNs. Returns 404 when the token is dead (410, or 400 BadDeviceToken, or 400/410 Unregistered), which deletes the row."""
    r = cliente.post(e.endpoint, content=e.cuerpo, headers=e.cabeceras)
    razon = ""
    if r.status_code in (400, 410):
        try:
            razon = str(r.json().get("reason", ""))
        except ValueError:
            razon = ""
    if r.status_code == 410 or razon in APNS_RAZONES_BORRAR:
        return 404
    return 401 if r.status_code == 403 else r.status_code


def _uno(cliente: httpx.Client, e: Envio) -> int | None:
    try:
        if e.apns:
            return _uno_apns(cliente, e)
        if e.fcm:
            return _uno_fcm(cliente, e)
        return cliente.post(e.endpoint, content=e.cuerpo, headers=e.cabeceras).status_code
    except Exception as e:   # noqa: BLE001  (red, TLS, tiempo: nunca truena; sin detalles en el log)
        log.warning("push: envío a un dispositivo (%s)", type(e).__name__)
        return None


def mandar_http(envios: list[Envio]) -> list[int | None]:
    """Manda todos en paralelo, sin redirecciones, con `TOPE_S` en total. Código HTTP de cada uno (None = no llegó)."""
    if not envios:
        return []
    pool = ThreadPoolExecutor(max_workers=min(len(envios), MAX_POR_PERSONA))
    try:
        with httpx.Client(follow_redirects=False, timeout=TOPE_S, http2=any(e.apns for e in envios)) as cliente:
            futuros = [pool.submit(_uno, cliente, e) for e in envios]
            wait(futuros, timeout=TOPE_S)
            return [f.result() if f.done() else None for f in futuros]
    finally:
        pool.shutdown(wait=False, cancel_futures=True)


def estado(usuario) -> str:
    """El interruptor «Notificaciones» de la cuenta: "sin_elegir" | "encendidas" | "apagadas"."""
    return {None: "sin_elegir", True: "encendidas", False: "apagadas"}[usuario.notificaciones]


def idioma_de(usuario) -> str:
    return usuario.idioma if usuario.idioma in i18n.idiomas() else i18n.DEFECTO


@dataclass
class Aviso:
    """Un aviso para una persona: lo que `notificar` recibe, en un solo objeto (para mandar varios en un lote)."""
    usuario: object
    tipo: str
    texto_de: object
    url: str
    tag: str
    clave: str | None = None
    urgente: bool = False   # `Urgency: high` y TTL corto (chat): Android en reposo no la retrasa


def notificar(db, settings, usuario, tipo: str, texto_de, url: str, tag: str, clave: str | None = None, mandar=None, urgente: bool = False) -> int:
    """Avisa a los dispositivos de `usuario` y devuelve cuántos aceptaron el aviso. Nunca lanza. Hace commit.

    - Con las notificaciones de la cuenta apagadas (o nunca encendidas) no sale nada, tampoco la de prueba.
    - `tipo`: social | coach | corrida | semana | domingo | grupo | chat (respeta el interruptor de ese tipo) o "prueba" (no tiene tipo).
    - `texto_de(idioma) -> (titulo, cuerpo)`: arma el texto en el idioma de la cuenta de quien lo recibe.
    - `url`: ruta propia a la que lleva el toque; `tag`: agrupa o reemplaza avisos del mismo asunto.
    - `clave`: si se da, el aviso sale una sola vez por persona (inserción única); sin ella no se deduplica.
    - `urgente`: la cabecera `Urgency` sale `high` y el TTL `TTL_URGENTE_S` (lo demás: `normal` y un día).
    - `mandar(envios) -> [códigos]`: cámbialo en pruebas (`app.state.mandar_push`); por defecto `mandar_http`.
    """
    return notificar_varios(db, settings, [Aviso(usuario, tipo, texto_de, url, tag, clave, urgente)], mandar)


def notificar_varios(db, settings, avisos: list, mandar=None) -> int:
    """Como `notificar` para varias personas: prepara todo (interruptor, sesión, dedupe) y manda UN solo lote en paralelo,
    con `TOPE_S` en total (no 3 s por persona). Devuelve cuántos envíos aceptaron. Nunca lanza. Hace commit."""
    mandar = mandar or mandar_http
    preparados = []   # (destinos, envios) de cada aviso
    for a in avisos:
        try:
            p = _preparar(db, settings, a)
        except Exception as e:   # noqa: BLE001
            _falla(db, e)
            continue
        if p:
            preparados.append(p)
    todos = [e for _, envios in preparados for e in envios if e is not None]
    try:
        if todos:
            db.commit()   # nada abierto mientras se espera la red (un destinatario con el aviso apagado deja su lectura abierta)
        codigos = iter(mandar(todos) if todos else [])
        resultado = [[next(codigos, None) if e is not None else None for e in envios] for _, envios in preparados]
        muertos = [d for (destinos, _), cs in zip(preparados, resultado) for d, c in zip(destinos, cs) if c in _ESTADOS_BORRAR]
        if muertos:
            db.execute(delete(SuscripcionPush).where(SuscripcionPush.id.in_([d[1] for d in muertos if d[0] == "web"])))
            db.execute(delete(Dispositivo).where(Dispositivo.id.in_([d[1] for d in muertos if d[0] in ("fcm", "apns")])))
            db.commit()
        return sum(1 for cs in resultado for c in cs if c is not None and 200 <= c < 300)
    except Exception as e:   # noqa: BLE001
        _falla(db, e)
        return 0


def _falla(db, e) -> None:
    if isinstance(e, SQLAlchemyError):
        deshacer(db, "push: no se pudo avisar", e, log)
    else:
        log.warning("push: no se pudo avisar (%s)", type(e).__name__)


PAUSA_DIAS = 7


def en_pausa(usuario) -> bool:
    """¿Los avisos de la persona están pausados ahora? (`usuarios.notificaciones_pausa_hasta` en el futuro)."""
    hasta = usuario.notificaciones_pausa_hasta
    return hasta is not None and hasta > ahora()


def _quiere(db, usuario, tipo: str) -> bool:
    """¿La persona recibe ese tipo? Cuenta viva, interruptor de la cuenta encendido, sin pausa vigente («Pausar avisos 7 días»; la prueba
    que ella misma pide sí sale) y el tipo sin apagar."""
    if usuario.borrado is not None or usuario.notificaciones is not True:
        return False
    if tipo != "prueba" and en_pausa(usuario):
        return False
    return tipo == "prueba" or db.get(NotificacionApagada, (usuario.id, tipo)) is None


def _vigentes(usuario_id: int):
    """Sus suscripciones ligadas a una sesión suya que no ha vencido."""
    return select(SuscripcionPush).join(Sesion, Sesion.id == SuscripcionPush.sesion_id).where(
        SuscripcionPush.usuario_id == usuario_id, Sesion.usuario_id == usuario_id, Sesion.expira > ahora())


def _vigentes_fcm(usuario_id: int):
    """Sus dispositivos de la app nativa ligados a una sesión suya vigente."""
    return select(Dispositivo).join(Sesion, Sesion.id == Dispositivo.sesion_id).where(
        Dispositivo.usuario_id == usuario_id, Sesion.usuario_id == usuario_id, Sesion.expira > ahora())


def puede_recibir(db, usuario, tipo: str, settings=None) -> bool:
    """¿Un aviso de ese tipo tendría a quién llegar? Para no calcular un texto caro en balde."""
    if not _quiere(db, usuario, tipo):
        return False
    if db.scalars(_vigentes(usuario.id).limit(1)).first() is not None:
        return True
    if settings is not None and not (settings.fcm_proyecto or settings.apns_activo):
        return False
    return db.scalars(_vigentes_fcm(usuario.id).limit(1)).first() is not None


def _preparar(db, settings, a: Aviso):
    """Todo lo de la base antes de la red: (destinos, envios) o None si no hay a quién mandar. Hace commit."""
    if not settings.cookie_segura:   # local (http://localhost): nada sale de esta compu
        return None
    if a.tipo not in TIPOS and a.tipo != "prueba":
        raise ValueError("tipo desconocido")
    usuario = a.usuario
    uid, idioma = usuario.id, idioma_de(usuario)
    if not _quiere(db, usuario, a.tipo):
        return None
    filas = db.execute(_vigentes(uid)).scalars().all()
    destinos = [("web", f.id, f.endpoint, f.p256dh, f.auth) for f in filas]
    malos = [d[1] for d in destinos if not host_permitido(d[2])]
    destinos = [d for d in destinos if d[1] not in malos]
    if malos:
        db.execute(delete(SuscripcionPush).where(SuscripcionPush.id.in_(malos)))
    if settings.fcm_proyecto or settings.apns_activo:
        for f in db.execute(_vigentes_fcm(uid)).scalars().all():
            if f.plataforma in APNS_HOSTS:
                if settings.apns_activo:
                    destinos.append(("apns", f.id, f.plataforma, f.token, None))
            elif settings.fcm_proyecto:
                destinos.append(("fcm", f.id, f.plataforma, f.token, None))
    if not destinos:
        db.commit()
        return None
    if a.clave:
        try:
            with db.begin_nested():
                db.execute(delete(NotificacionEnviada).where(NotificacionEnviada.fecha < ahora() - timedelta(days=DIAS_CLAVES)))
                db.add(NotificacionEnviada(usuario_id=uid, clave=a.clave[:120]))
        except IntegrityError:
            db.commit()
            return None
    with i18n.usar_unidad(usuario.unidades):   # the distances of the text come out in the unit of whoever receives it
        titulo, cuerpo = a.texto_de(idioma)
    payload = con_tipo(armar_payload(titulo, cuerpo, a.url, a.tag), a.tipo)
    db.commit()   # se suelta la transacción antes de tocar la red

    envios = []
    for clase, _, endpoint, p256dh, auth in destinos:
        if clase == "apns":
            try:
                envios.append(_envio_apns(settings, endpoint, p256dh, a, payload))
            except Exception as e:   # noqa: BLE001  (bad key: that device is skipped)
                log.warning("push: armar el envío de APNs (%s)", type(e).__name__)
                envios.append(None)
            continue
        if clase == "fcm":
            envios.append(_envio_fcm(settings, endpoint, p256dh, titulo, cuerpo, a, payload))
            continue
        try:
            envios.append(Envio(endpoint, {"Authorization": cabecera_vapid(settings, endpoint), "Content-Encoding": "aes128gcm",
                                            "Content-Type": "application/octet-stream", "TTL": str(TTL_URGENTE_S if a.urgente else TTL_S),
                                            "Urgency": "high" if a.urgente else "normal"},
                                cifrar(payload, desb64(p256dh), desb64(auth))))
        except Exception as e:   # noqa: BLE001  (llaves guardadas dañadas: ese dispositivo se salta)
            log.warning("push: armar el envío de un dispositivo (%s)", type(e).__name__)
            envios.append(None)
    return destinos, envios


def _envio_fcm(settings, plataforma: str, token: str, titulo: str, cuerpo: str, a: Aviso, payload: bytes) -> Envio:
    """Mensaje FCM HTTP v1: `notification` {title, body} y `data` {url, tipo, tag} (el contrato de la app, REQUISITOS_NATIVA §8)."""
    d = json.loads(payload)
    tag = d.get("tag", "")
    msg = {"token": token, "notification": {"title": d["titulo"], "body": d["cuerpo"]},
           "data": {"url": d["url"], "tipo": d.get("tipo", ""), "tag": tag},
           "android": {"priority": "HIGH" if a.urgente else "NORMAL", "ttl": f"{TTL_URGENTE_S if a.urgente else TTL_S}s",
                       "notification": {"tag": tag} if tag else {}},
           "apns": {"headers": {"apns-priority": "10" if a.urgente else "5", **({"apns-collapse-id": tag[:64]} if tag else {})}}}
    return Envio(f"https://fcm.googleapis.com/v1/projects/{settings.fcm_proyecto}/messages:send", {"Content-Type": "application/json"},
                 json.dumps({"message": msg}, ensure_ascii=False).encode(), fcm=True)


# --- APNs (iOS, directo, sin Firebase) ---

APNS_TOPIC = "com.ahilallevas.app"
APNS_HOSTS = {"ios": "https://api.push.apple.com", "ios-dev": "https://api.sandbox.push.apple.com"}
APNS_RAZONES_BORRAR = ("BadDeviceToken", "Unregistered", "DeviceTokenNotForTopic")
VIDA_JWT_APNS_S = 50 * 60   # Apple wants a fresh token every 20-60 min
_HEX_RE = re.compile(r"[0-9a-fA-F]{20,200}")
_candado_apns = threading.Lock()
_jwt_apns: dict = {"clave": None, "valor": "", "vence": 0.0}


def jwt_apns(settings, ahora_ts: float | None = None) -> str:
    """ES256 provider token (kid = key id, iss = team id), cached ~50 min per (key, key id, team)."""
    t = time.time() if ahora_ts is None else ahora_ts
    clave = (settings.apns_key, settings.apns_key_id, settings.apns_team_id)
    with _candado_apns:
        if _jwt_apns["clave"] == clave and t < _jwt_apns["vence"]:
            return _jwt_apns["valor"]
        valor = jwt.encode({"iss": settings.apns_team_id, "iat": int(t)}, settings.apns_key, algorithm="ES256",
                           headers={"kid": settings.apns_key_id})
        _jwt_apns.update(clave=clave, valor=valor, vence=t + VIDA_JWT_APNS_S)
        return valor


def _envio_apns(settings, plataforma: str, token: str, a: Aviso, payload: bytes) -> Envio | None:
    """APNs alert: `aps` {alert, sound, thread-id} plus the custom keys `url`, `tipo`, `tag` (the app opens `url`). None if it cannot be sent."""
    if plataforma not in APNS_HOSTS or not _HEX_RE.fullmatch(token or ""):
        return None
    d = json.loads(payload)
    tag = d.get("tag", "")
    aps = {"alert": {"title": d["titulo"], "body": d["cuerpo"]}, "sound": "default", **({"thread-id": tag} if tag else {})}
    cuerpo = json.dumps({"aps": aps, "url": d["url"], "tipo": d.get("tipo", ""), "tag": tag}, ensure_ascii=False, separators=(",", ":")).encode()
    ttl = TTL_URGENTE_S if a.urgente else TTL_S
    cab = {"authorization": f"bearer {jwt_apns(settings)}", "apns-topic": APNS_TOPIC, "apns-push-type": "alert",
           "apns-priority": "10" if a.urgente else "5", "apns-expiration": str(int(time.time()) + ttl), "content-type": "application/json",
           **({"apns-collapse-id": tag[:64]} if tag else {})}
    return Envio(f"{APNS_HOSTS[plataforma]}/3/device/{token}", cab, cuerpo, apns=True)


# --- dispositivos nativos ---

# "ios-dev" = an iOS device registered with a sandbox APNs token (debug builds); "ios" = production APNs.
PLATAFORMAS = ("android", "ios", "ios-dev")


def registrar_dispositivo(db, usuario_id: int, sesion_id: str, token: str, plataforma: str) -> None:
    """Upsert por token (si era de otra cuenta, cambia de dueño). Máximo 10 por persona. Hace commit."""
    fila = db.scalar(select(Dispositivo).where(Dispositivo.token == token))
    if fila is None:
        db.add(Dispositivo(usuario_id=usuario_id, sesion_id=sesion_id, token=token, plataforma=plataforma))
    else:
        fila.usuario_id, fila.sesion_id, fila.plataforma, fila.ultimo_uso = usuario_id, sesion_id, plataforma, ahora()
    db.flush()
    todos = db.scalars(select(Dispositivo).where(Dispositivo.usuario_id == usuario_id).order_by(Dispositivo.ultimo_uso.desc(), Dispositivo.id.desc())).all()
    for viejo in todos[MAX_POR_PERSONA:]:
        db.delete(viejo)
    db.commit()


def quitar_dispositivo(db, usuario_id: int, token: str) -> None:
    db.execute(delete(Dispositivo).where(Dispositivo.token == token, Dispositivo.usuario_id == usuario_id))
    db.commit()


# --- suscripciones ---

def suscribir(db, usuario_id: int, sesion_id: str, endpoint: str, p256dh: str, auth: str) -> None:
    """Valida y guarda (upsert por endpoint: si era de otra cuenta, cambia de dueño; si ya estaba igual, no escribe).
    Máximo 10 por persona. Hace commit. ValueError si algo es inválido."""
    if not host_permitido(endpoint):
        raise ValueError("endpoint no permitido")
    llave_publica_valida(p256dh)
    auth_valido(auth)
    fila = db.scalar(select(SuscripcionPush).where(SuscripcionPush.endpoint == endpoint))
    if fila is None:
        db.add(SuscripcionPush(usuario_id=usuario_id, sesion_id=sesion_id, endpoint=endpoint, p256dh=p256dh, auth=auth))
    elif (fila.usuario_id, fila.sesion_id, fila.p256dh, fila.auth) != (usuario_id, sesion_id, p256dh, auth):
        fila.usuario_id, fila.sesion_id, fila.p256dh, fila.auth, fila.creada = usuario_id, sesion_id, p256dh, auth, ahora()
    db.flush()
    todas = db.scalars(select(SuscripcionPush).where(SuscripcionPush.usuario_id == usuario_id)
                       .order_by(SuscripcionPush.creada.desc(), SuscripcionPush.id.desc())).all()
    for vieja in todas[MAX_POR_PERSONA:]:
        db.delete(vieja)
    db.commit()


def liberar(db, usuario_id: int, endpoint: str) -> None:
    """Equipo compartido: este navegador ahora lo usa `usuario_id` sin notificaciones encendidas; si su suscripción era de otra
    cuenta, deja de recibir aquí. Las propias se conservan. Hace commit."""
    db.execute(delete(SuscripcionPush).where(SuscripcionPush.endpoint == endpoint, SuscripcionPush.usuario_id != usuario_id))
    db.commit()
