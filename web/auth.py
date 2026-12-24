"""Invitaciones, liga de entrada por correo, sesiones y CSRF. Todos los tokens se guardan solo como hash (SHA-256)."""
import hashlib
import hmac
import secrets
import threading
import time
from datetime import timedelta

from sqlalchemy import delete, func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from dashboard import i18n

from .modelos import CodigoLogin, CorreoCuenta, Dispositivo, Invitacion, LigaLogin, Sesion, SuscripcionPush, Usuario, ahora

COOKIE_SESION = "sesion"
COOKIE_CSRF = "csrf"
DIAS_INVITACION = 14
MIN_LIGA = 15
DIAS_SESION = 60
LIGAS_POR_HORA = 5
CODIGOS_POR_DIA = 12   # codes one account can be sent in 24 h (each allows 5 guesses)
CODIGOS_POR_IP = 30    # code checks per IP per hour
MAX_CORREOS_EXTRA = 5   # extra (verified) emails per account, besides the main one
MIN_CODIGO = 10
INTENTOS_CODIGO = 5
MENSAJE_LIGA = i18n.t("entrar.mensaje_liga")   # en español; la web lo pide en el idioma de la persona


def hash_token(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def nuevo_token() -> str:
    return secrets.token_urlsafe(32)


def normalizar_correo(correo: str) -> str:
    return (correo or "").strip().lower()


def correo_valido(correo: str) -> bool:
    c = normalizar_correo(correo)
    return len(c) <= 320 and c.count("@") == 1 and "." in c.split("@")[1] and " " not in c and not c.startswith("@")


# --- invitaciones ---

def crear_invitacion(db: Session, creada_por: int | None, nota: str | None = None) -> str:
    """Devuelve el token en claro (solo se ve aquí); en la base queda su hash."""
    token = nuevo_token()
    db.add(Invitacion(token_hash=hash_token(token), creada_por=creada_por, nota=nota,
                      expira=ahora() + timedelta(days=DIAS_INVITACION)))
    db.commit()
    return token


def invitacion_vigente(db: Session, token: str) -> Invitacion | None:
    inv = db.get(Invitacion, hash_token(token))
    if inv is None or inv.usada_en is not None or inv.expira < ahora():
        return None
    return inv


def aceptar_invitacion(db: Session, token: str, correo: str) -> Usuario | None:
    """Crea la cuenta y gasta la invitación. None si la invitación no vale o el correo ya tiene cuenta
    (en ese caso la invitación NO se gasta)."""
    return aceptar_invitacion_hash(db, hash_token(token), correo)


def aceptar_invitacion_hash(db: Session, token_hash: str, correo: str) -> Usuario | None:
    """Same as `aceptar_invitacion`, from the invitation's stored hash (a parked registration keeps only the hash)."""
    inv = db.get(Invitacion, token_hash)
    if inv is not None and (inv.usada_en is not None or inv.expira < ahora()):
        inv = None
    correo = normalizar_correo(correo)
    if inv is None or not correo_valido(correo) or buscar_por_correo(db, correo):
        return None
    # un solo uso aun con dos envíos a la vez: solo gana quien la marca
    tomada = db.execute(Invitacion.__table__.update().where(
        Invitacion.token_hash == inv.token_hash, Invitacion.usada_en.is_(None)).values(usada_en=ahora()))
    if tomada.rowcount != 1:
        db.rollback()
        return None
    usuario = Usuario(correo=correo)
    db.add(usuario)
    db.flush()
    if _es_extra_de_otro(db, correo):   # an extra email was added at the same moment: the invitation is not spent
        db.rollback()
        return None
    inv.usada_por, inv.usada_en = usuario.id, ahora()
    db.commit()
    return usuario


def crear_o_buscar(db: Session, correo: str) -> Usuario | None:
    """Registro abierto: la cuenta de ese correo; si no existe, la crea (el onboarding de siempre la espera).
    None si el correo no es válido. Dos envíos a la vez: gana uno y el otro encuentra la cuenta."""
    correo = normalizar_correo(correo)
    if not correo_valido(correo):
        return None
    u = buscar_por_correo(db, correo)
    if u is not None:
        return u
    try:
        u = Usuario(correo=correo)
        db.add(u)
        db.flush()
        if _es_extra_de_otro(db, correo):   # an extra email was added at the same moment
            db.rollback()
            return buscar_por_correo(db, correo)
        db.commit()
    except IntegrityError:
        db.rollback()
        return buscar_por_correo(db, correo)
    return u


class LimitePorIp:
    """Máximo `tope` usos por IP en `ventana` segundos; seguro con hilos y con memoria acotada."""
    MAX_IPS = 5000

    def __init__(self, tope: int = 20, ventana: int = 3600):
        self.tope, self.ventana = tope, ventana
        self._candado = threading.Lock()
        self._usos: dict[str, list[float]] = {}

    def permite(self, ip: str, reloj=time.monotonic) -> bool:
        ahora_ = reloj()
        with self._candado:
            if len(self._usos) >= self.MAX_IPS and ip not in self._usos:
                for k in [k for k, v in self._usos.items() if not v or v[-1] < ahora_ - self.ventana]:
                    del self._usos[k]
                if len(self._usos) >= self.MAX_IPS:
                    self._usos.clear()
            v = [t for t in self._usos.get(ip, ()) if t > ahora_ - self.ventana]
            if len(v) >= self.tope:
                self._usos[ip] = v
                return False
            v.append(ahora_)
            self._usos[ip] = v
            return True


def ip_de(request) -> str:
    """IP de quien pide. Cloud Run agrega la real al FINAL de X-Forwarded-For; lo de antes lo pudo escribir quien pide."""
    return request.headers.get("x-forwarded-for", "").split(",")[-1].strip() or (request.client.host if request.client else "")


def es_correo_prueba(correo: str) -> bool:
    """Cuenta de prueba: dominio terminado en `.test`, reservado (RFC 2606); nunca puede ser el correo de alguien."""
    return normalizar_correo(correo).partition("@")[2].endswith(".test")


def _buscar(db: Session, correo: str, con_borradas: bool) -> Usuario | None:
    """The account whose main email or whose extra email is `correo` (the single place that looks accounts up by email)."""
    correo = normalizar_correo(correo)
    filtro = [] if con_borradas else [Usuario.borrado.is_(None), Usuario.fusionada_en.is_(None)]
    u = db.scalar(select(Usuario).where(Usuario.correo == correo, *filtro))
    if u is not None:
        return u
    return db.scalar(select(Usuario).join(CorreoCuenta, CorreoCuenta.usuario_id == Usuario.id)
                     .where(CorreoCuenta.correo == correo, *filtro))


def buscar_por_correo(db: Session, correo: str) -> Usuario | None:
    """The non-deleted account of this email, main or extra (normalized)."""
    return _buscar(db, correo, False)


def _es_extra_de_otro(db: Session, correo: str) -> bool:
    return db.scalar(select(CorreoCuenta.id).where(CorreoCuenta.correo == correo)) is not None


def correo_libre(db: Session, correo: str) -> bool:
    """True if no account (even a soft-deleted one) uses this email, as main or extra."""
    correo = normalizar_correo(correo)
    return db.scalar(select(Usuario.id).where(Usuario.correo == correo)) is None and not _es_extra_de_otro(db, correo)


def agregar_correo(db: Session, usuario: Usuario, correo: str) -> bool:
    """Adds a verified extra email to the account (the caller already proved the person owns it). False if it is invalid,
    already used by any account (main or extra, this one included) or the account has MAX_CORREOS_EXTRA. Commits."""
    correo = normalizar_correo(correo)
    if not correo_valido(correo) or not correo_libre(db, correo):
        return False
    if db.scalar(select(func.count()).select_from(CorreoCuenta).where(CorreoCuenta.usuario_id == usuario.id)) >= MAX_CORREOS_EXTRA:
        return False
    try:
        db.add(CorreoCuenta(usuario_id=usuario.id, correo=correo, verificado_en=ahora()))
        db.commit()
    except IntegrityError:   # a race lost against another request: the unique column decides
        db.rollback()
        return False
    return True


def crear_admin(db: Session, correo: str) -> Usuario:
    correo = normalizar_correo(correo)
    u = _buscar(db, correo, True)
    if u is None:
        u = Usuario(correo=correo)
        db.add(u)
    u.es_admin, u.borrado = True, None
    if u.verificado is None:
        u.verificado = ahora()
    db.commit()
    return u


# --- liga de entrada ---

def crear_liga(db: Session, usuario: Usuario, limitar: bool = True) -> str | None:
    """Token de liga (15 min, un uso). None si ya pidió 5 en la última hora (`limitar=False`: ligas de prueba del admin)."""
    pedidas = db.scalar(select(func.count()).select_from(LigaLogin).where(
        LigaLogin.usuario_id == usuario.id, LigaLogin.creada > ahora() - timedelta(hours=1)))
    if limitar and pedidas >= LIGAS_POR_HORA:
        return None
    token = nuevo_token()
    db.add(LigaLogin(token_hash=hash_token(token), usuario_id=usuario.id, expira=ahora() + timedelta(minutes=MIN_LIGA)))
    db.commit()
    return token


def liga_vigente(db: Session, token: str) -> LigaLogin | None:
    liga = db.get(LigaLogin, hash_token(token))
    if liga is None or liga.usada_en is not None or liga.expira < ahora():
        return None
    return liga


def gastar_liga(db: Session, token: str) -> Usuario | None:
    """Marca la liga como usada y devuelve su usuario (None si no vale). Un solo uso, aun con dos clics a la vez."""
    liga = liga_vigente(db, token)
    if liga is None:
        return None
    r = db.execute(LigaLogin.__table__.update().where(
        LigaLogin.token_hash == liga.token_hash, LigaLogin.usada_en.is_(None)).values(usada_en=ahora()))
    db.commit()
    if r.rowcount != 1:
        return None
    u = db.get(Usuario, liga.usuario_id)
    return u if u and u.borrado is None and u.fusionada_en is None else None


# --- código de 6 dígitos por correo ---

_TURNO_CODIGO = threading.Lock()   # las rutas corren en hilos: sin él, una ráfaga a la vez se saltaría el límite por hora


def _hash_codigo(secret_key: str, usuario_id: int, codigo: str) -> str:
    return hmac.new(secret_key.encode(), f"{usuario_id}:{codigo}".encode(), hashlib.sha256).hexdigest()


def crear_codigo(db: Session, secret_key: str, usuario: Usuario) -> str | None:
    """Código de 6 dígitos (10 min, un uso, 5 intentos). None si ya pidió 5 en la última hora. Hace commit."""
    db.commit()   # nada retenido mientras se espera el turno
    with _TURNO_CODIGO:
        return _crear_codigo(db, secret_key, usuario)


def _crear_codigo(db: Session, secret_key: str, usuario: Usuario) -> str | None:
    pedidos = db.scalar(select(func.count()).select_from(CodigoLogin).where(
        CodigoLogin.usuario_id == usuario.id, CodigoLogin.creada > ahora() - timedelta(hours=1)))
    if pedidos >= LIGAS_POR_HORA:
        return None
    del_dia = db.scalar(select(func.count()).select_from(CodigoLogin).where(
        CodigoLogin.usuario_id == usuario.id, CodigoLogin.creada > ahora() - timedelta(hours=24)))
    if del_dia >= CODIGOS_POR_DIA:
        return None
    codigo = f"{secrets.randbelow(10**6):06d}"
    db.add(CodigoLogin(usuario_id=usuario.id, codigo_hash=_hash_codigo(secret_key, usuario.id, codigo),
                       expira=ahora() + timedelta(minutes=MIN_CODIGO)))
    db.commit()
    return codigo


def gastar_codigo(db: Session, secret_key: str, correo: str, codigo: str) -> Usuario | None:
    """Verifica el código más reciente vigente de ese correo. Cada fallo cuenta; con 5 se bloquea. Un solo uso."""
    u = buscar_por_correo(db, correo)
    if u is None:
        return None
    c = db.scalar(select(CodigoLogin).where(
        CodigoLogin.usuario_id == u.id, CodigoLogin.usada_en.is_(None), CodigoLogin.expira > ahora(),
        CodigoLogin.intentos < INTENTOS_CODIGO).order_by(CodigoLogin.id.desc()))
    if c is None:
        return None
    buenos = hmac.compare_digest(c.codigo_hash, _hash_codigo(secret_key, u.id, (codigo or "").strip()))
    cond = [CodigoLogin.id == c.id, CodigoLogin.usada_en.is_(None), CodigoLogin.intentos < INTENTOS_CODIGO]
    vals = {"usada_en": ahora()} if buenos else {"intentos": CodigoLogin.intentos + 1}
    r = db.execute(CodigoLogin.__table__.update().where(*cond).values(**vals))
    db.commit()
    return u if buenos and r.rowcount == 1 else None


# --- sesiones ---

def crear_sesion(db: Session, usuario: Usuario, idioma: str | None = None) -> str:
    """Valor para la cookie (en claro); en la base solo su hash. `idioma`: el de la página al entrar; se guarda en la cuenta si
    todavía no tiene uno (avisos y correos le llegan en el idioma que ya usa)."""
    valor = nuevo_token()
    if usuario.idioma not in i18n.idiomas() and idioma in i18n.idiomas():
        usuario.idioma = idioma
    if usuario.verificado is None:   # primera vez que entra de verdad: ya no es una cuenta sin verificar
        usuario.verificado = ahora()
    db.add(Sesion(id=hash_token(valor), usuario_id=usuario.id, expira=ahora() + timedelta(days=DIAS_SESION)))
    db.commit()
    return valor


def usuario_de_sesion(db: Session, valor: str | None) -> Usuario | None:
    """Usuario de la cookie; renueva la sesión (60 días desde el último uso, anotado a lo más cada hora). Una sola consulta."""
    if not valor:
        return None
    fila = db.execute(select(Sesion, Usuario).join(Usuario, Usuario.id == Sesion.usuario_id)
                      .where(Sesion.id == hash_token(valor))).first()
    if fila is None:
        return None
    s, u = fila
    if s.expira < ahora() or u.borrado is not None or u.fusionada_en is not None or u.suspendido is not None:
        return None
    if ahora() - s.ultima_vez > timedelta(hours=1):
        s.ultima_vez, s.expira = ahora(), ahora() + timedelta(days=DIAS_SESION)
        db.commit()
    return u


class MemoriaIdioma:
    """Idioma de la cuenta de cada sesión, en memoria (la guarda `app.state.memoria_idioma`; una por app). SOLO guarda el idioma: nunca
    autoriza (las rutas siguen pidiendo la sesión a la base). La clave es el hash del token, no el token; solo se guardan sesiones
    válidas; dura 5 minutos y, al llenarse (500), se vacía. Se olvida al cambiar el idioma, salir y borrar la cuenta."""
    MINUTOS = 5
    TOPE = 500

    def __init__(self, reloj=time.monotonic):
        self._reloj = reloj
        self._candado = threading.Lock()
        self._datos: dict[str, tuple[int, str | None, float]] = {}   # hash -> (usuario_id, idioma, vence)
        self._version = 0   # sube con cada olvido: una lectura que empezó antes no guarda su valor viejo

    def version(self) -> int:
        return self._version

    def leer(self, valor: str) -> tuple[bool, str | None]:
        """(está, idioma). `idioma` None = la cuenta no tiene uno válido."""
        h = hash_token(valor)
        with self._candado:
            e = self._datos.get(h)
            if e is None:
                return False, None
            if e[2] <= self._reloj():
                del self._datos[h]
                return False, None
            return True, e[1]

    def guardar(self, valor: str, usuario_id: int, idioma: str | None, version: int) -> None:
        with self._candado:
            if version != self._version:
                return
            if len(self._datos) >= self.TOPE:
                self._datos.clear()
            self._datos[hash_token(valor)] = (usuario_id, idioma, self._reloj() + self.MINUTOS * 60)

    def olvidar_persona(self, usuario_id: int) -> None:
        """Todas las sesiones de esa persona."""
        with self._candado:
            self._version += 1
            for h in [h for h, e in self._datos.items() if e[0] == usuario_id]:
                del self._datos[h]

    def olvidar_sesion(self, valor: str | None) -> None:
        if valor:
            with self._candado:
                self._version += 1
                self._datos.pop(hash_token(valor), None)


def cerrar_sesion(db: Session, valor: str | None) -> None:
    if valor:
        s = db.get(Sesion, hash_token(valor))
        db.execute(delete(SuscripcionPush).where(SuscripcionPush.sesion_id == hash_token(valor)))   # los avisos se van con la sesión
        db.execute(delete(Dispositivo).where(Dispositivo.sesion_id == hash_token(valor)))
        if s:
            db.delete(s)
        db.commit()


# --- CSRF (cookie aleatoria + campo = HMAC de la cookie con la SECRET_KEY) ---

def campo_csrf(secret_key: str, cookie: str) -> str:
    return hmac.new(secret_key.encode(), cookie.encode(), hashlib.sha256).hexdigest()


def csrf_valido(secret_key: str, cookie: str | None, campo: str | None) -> bool:
    return bool(cookie and campo) and hmac.compare_digest(campo_csrf(secret_key, cookie), campo)
