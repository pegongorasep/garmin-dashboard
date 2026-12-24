"""«¿Es tu primera vez en Ahí la Llevas?»: no sign-in creates an account by accident.

Every sign-in that WOULD create an account (emailed code, Google, Apple; web or native app; with or without an invitation) parks the
verified identity in `registros_pendientes` and sends the person to `/cuenta/nueva/<token>`:
- «Sí, soy nuevo» creates the account exactly as before (same invitation / open sign-up / reglas rules) and signs in;
- «Ya tengo cuenta» lets them prove the OLD account (code / Google / Apple) in this same flow, and the pending identity (email, Google
  or Apple `sub`) is attached to it (`vincular`), never creating another account.

Safety: the token is bound to the browser that proved the identity (cookie `registro_nuevo`; in the app, the app's own WebView),
so a link sent to someone else does nothing; attaching needs «Ya tengo cuenta» chosen AND a fresh proof of the old account in the
same flow (`vincular` is only called by the sign-in handlers right after a successful proof). `.test` addresses never get the question.
Native apps announce support with `nuevo_ok` (docs/CONTRATO_APP.md); the app opens the page in its WebView and exchanges a one-use
`liga` for its session at `/app/listo` -> `POST /api/app/liga`."""
import hmac
import secrets
from datetime import timedelta

from fastapi import APIRouter, Depends, Request
from fastapi.responses import RedirectResponse, Response
from sqlalchemy import func, select

from dashboard import i18n

from . import auth, google, oauth, onboarding, reglas_uso
from .deps import actual, formulario, get_db, idioma_de_pagina, pagina_suspendida, poner_sesion, render
from .formas_entrar import es_relay
from .modelos import RegistroPendiente, Usuario, ahora

router = APIRouter()

COOKIE = "registro_nuevo"
MIN_CODIGO = 10          # minutes an emailed code lives
MIN_REGISTRO = 30        # minutes a verified registration waits for the answer
INTENTOS = 5
ENVIOS_POR_HORA = 5      # emailed codes per address
METODOS = ("correo", "google", "apple")


def preguntar(correo: str) -> bool:
    """Whether a sign-in with this address must ask the question first (test accounts and the like never do)."""
    return not auth.es_correo_prueba(correo)


def _hash_codigo(secret_key: str, correo: str, codigo: str) -> str:
    return hmac.new(secret_key.encode(), f"nuevo:{correo}:{codigo}".encode(), "sha256").hexdigest()


def _cookie(resp: Response, token: str, cfg) -> None:
    resp.set_cookie(COOKIE, token, max_age=MIN_REGISTRO * 60, httponly=True, secure=cfg.cookie_segura, samesite="lax", path="/")


def _hash_inv(invitacion: str | None) -> str | None:
    return auth.hash_token(invitacion) if invitacion else None


# --- parking ---

def abrir(db, metodo: str, correo: str, sub: str | None = None, invitacion: str | None = None, reglas: bool = False,
          desde_app: bool = False) -> str:
    """Parks an identity already verified by Google/Apple. Returns the plain token for `/cuenta/nueva/<token>`."""
    token = auth.nuevo_token()
    db.add(RegistroPendiente(token_hash=auth.hash_token(token), metodo=metodo, correo=auth.normalizar_correo(correo), sub=sub,
                             invitacion_hash=_hash_inv(invitacion), reglas=reglas, desde_app=desde_app,
                             verificado_en=ahora(), expira=ahora() + timedelta(minutes=MIN_REGISTRO)))
    db.commit()
    return token


def pedir_codigo(db, secret_key: str, correo: str, invitacion: str | None = None, reglas: bool = False,
                 desde_app: bool = False) -> str | None:
    """Emailed code for an address with no account: the plain 6 digits, or None when the hourly limit is hit (the caller answers the
    same either way). Nothing is created for the person yet; the code waits in a parked row."""
    correo = auth.normalizar_correo(correo)
    db.commit()
    with auth._TURNO_CODIGO:
        pedidos = db.scalar(select(func.count()).select_from(RegistroPendiente).where(
            RegistroPendiente.correo == correo, RegistroPendiente.metodo == "correo",
            RegistroPendiente.creado > ahora() - timedelta(hours=1)))
        if pedidos >= ENVIOS_POR_HORA:
            return None
        for vieja in db.scalars(select(RegistroPendiente).where(
                RegistroPendiente.correo == correo, RegistroPendiente.metodo == "correo",
                RegistroPendiente.verificado_en.is_(None), RegistroPendiente.usado_en.is_(None))):
            vieja.usado_en = ahora()   # one live code per address (kept, so the hourly count still sees it)
        codigo = f"{secrets.randbelow(10**6):06d}"
        db.add(RegistroPendiente(metodo="correo", correo=correo, invitacion_hash=_hash_inv(invitacion), reglas=reglas, desde_app=desde_app,
                                 codigo_hash=_hash_codigo(secret_key, correo, codigo), expira=ahora() + timedelta(minutes=MIN_CODIGO)))
        db.commit()
        return codigo


def gastar_codigo(db, secret_key: str, correo: str, codigo: str, desde_app: bool = False) -> str | None:
    """Checks the newest live parked code of this address (every miss counts; the 5th kills it). Right = the registration is verified
    and its plain token comes back; None if wrong or dead."""
    correo = auth.normalizar_correo(correo)
    p = db.scalar(select(RegistroPendiente).where(
        RegistroPendiente.correo == correo, RegistroPendiente.metodo == "correo", RegistroPendiente.verificado_en.is_(None),
        RegistroPendiente.usado_en.is_(None), RegistroPendiente.expira > ahora(),
        RegistroPendiente.intentos < INTENTOS).order_by(RegistroPendiente.id.desc()))
    if p is None or p.codigo_hash is None:
        return None
    buenos = hmac.compare_digest(p.codigo_hash, _hash_codigo(secret_key, correo, (codigo or "").strip()))
    token = auth.nuevo_token()
    cond = [RegistroPendiente.id == p.id, RegistroPendiente.verificado_en.is_(None), RegistroPendiente.intentos < INTENTOS]
    vals = {"verificado_en": ahora(), "token_hash": auth.hash_token(token), "desde_app": desde_app,
            "expira": ahora() + timedelta(minutes=MIN_REGISTRO)} if buenos else {"intentos": RegistroPendiente.intentos + 1}
    r = db.execute(RegistroPendiente.__table__.update().where(*cond).values(**vals))
    db.commit()
    return token if buenos and r.rowcount == 1 else None


def de_token(db, token: str) -> RegistroPendiente | None:
    """The verified, unexpired registration of this token (spent ones too: the relay step and a double click need them)."""
    if not token:
        return None
    p = db.scalar(select(RegistroPendiente).where(RegistroPendiente.token_hash == auth.hash_token(token)))
    if p is None or p.verificado_en is None or p.expira <= ahora():
        return None
    return p


def _de_navegador(request: Request, token: str) -> bool:
    """Is this the browser that proved the identity? (cookie = token)"""
    return hmac.compare_digest(request.cookies.get(COOKIE, ""), token) if request.cookies.get(COOKIE) else False


def cookie_para_app(token: str, cfg) -> dict:
    """What the native app sets in its WebView cookie store BEFORE opening the question page (the same cookie a browser gets):
    the identity stays bound to the device that proved it, so a link forwarded to anyone else is refused."""
    return {"name": COOKIE, "value": token, "path": "/", "max_age": MIN_REGISTRO * 60, "secure": bool(cfg.cookie_segura)}


def _propia(request: Request, db, token: str) -> RegistroPendiente | None:
    """The registration if this request carries its cookie (always: browsers get it when they prove the identity, the apps set it
    from the native answer). Anyone else holding the link gets nothing, whatever their User-Agent."""
    p = de_token(db, token)
    return p if p is not None and _de_navegador(request, token) else None


def en_curso(request: Request, db) -> RegistroPendiente | None:
    """The live «Ya tengo cuenta» flow of this browser, if any (the person chose it and the identity is still unspent)."""
    token = request.cookies.get(COOKIE, "")
    p = de_token(db, token)
    if p is None or p.usado_en is not None or p.tiene_cuenta_en is None:
        return None
    return p


# --- creating the account (answer «soy nuevo») ---

def crear_cuenta(db, p: RegistroPendiente) -> tuple[Usuario | None, str]:
    """Creates the account as the sign-in would have (same invitation / open sign-up / reglas rules). (user, "") or (None, i18n key).
    The registration is claimed first so two clicks create one account."""
    tomada = db.execute(RegistroPendiente.__table__.update().where(
        RegistroPendiente.id == p.id, RegistroPendiente.usado_en.is_(None)).values(usado_en=ahora()))
    db.commit()
    if tomada.rowcount != 1:
        return None, "nuevo.ya_usado"
    u, clave = None, "nuevo.no_se_pudo"
    if p.metodo == "correo":
        if p.invitacion_hash:
            u = auth.aceptar_invitacion_hash(db, p.invitacion_hash, p.correo) or auth.buscar_por_correo(db, p.correo)
            clave = "nuevo.invitacion_ya"
        else:
            u = auth.crear_o_buscar(db, p.correo)
        if u is not None and p.reglas:
            reglas_uso.aceptar_si_nueva(db, u)
    elif p.metodo == "google":
        u, clave = google.usuario_de_google(db, p.sub or "", p.correo, None, invitacion_hash=p.invitacion_hash or "")
    elif p.metodo == "apple":
        from . import apple
        u = apple.user_from_apple(db, {"sub": p.sub, "email": p.correo, "email_verified": True})
        clave = "apple.cuenta_otra"
    if u is None:
        p.usado_en = None   # nothing was created: the person can try again
        db.commit()
        return None, clave
    p.usuario_id = u.id
    db.commit()
    return u, ""


# --- «Ya tengo cuenta»: attach to the old account right after it was proven ---

def _liga_app(db, u: Usuario, siguiente: str = "") -> str:
    liga = auth.crear_liga(db, u, limitar=False)
    return f"/app/listo?c={liga}" + (f"&next={siguiente}" if siguiente else "")


def vincular(db, request: Request, u: Usuario, normal: str) -> RedirectResponse | None:
    """To call ONLY right after `u` was proven in a sign-in (code, Google, Apple). If this browser is in a «Ya tengo cuenta» flow,
    attaches the parked identity to `u` and returns where to go (`normal` when it worked, an explanation otherwise; the app gets its
    handoff page). None = no such flow: the caller continues as usual."""
    p = en_curso(request, db)
    if p is None or (ahora() - p.tiene_cuenta_en) > timedelta(minutes=MIN_REGISTRO):
        return None
    error = _unir(db, u, p)
    tomada = db.execute(RegistroPendiente.__table__.update().where(
        RegistroPendiente.id == p.id, RegistroPendiente.usado_en.is_(None)).values(usado_en=ahora(), usuario_id=u.id if not error else None))
    db.commit()
    if tomada.rowcount != 1:
        return None
    if p.desde_app:
        resp = RedirectResponse(_liga_app(db, u), 303)
    else:
        resp = RedirectResponse("/cuenta/formas?m=" + error if error else normal, 303)
    resp.delete_cookie(COOKIE, path="/")
    return resp


def _unir(db, u: Usuario, p: RegistroPendiente) -> str:
    """Attaches the parked identity to `u`: "" when done, else the `formas.av_*` key that explains why not."""
    if p.metodo == "correo":
        dueno = auth.buscar_por_correo(db, p.correo)
        if dueno is not None and dueno.id == u.id:
            return ""
        if auth.agregar_correo(db, u, p.correo):
            return ""
        return "tope" if db.scalar(select(func.count()).select_from(auth.CorreoCuenta).where(
            auth.CorreoCuenta.usuario_id == u.id)) >= auth.MAX_CORREOS_EXTRA else "no_se_pudo"
    campo = "google_sub" if p.metodo == "google" else "apple_sub"
    actual_ = getattr(u, campo)
    if actual_ and actual_ != p.sub:
        return "nuevo_otro_" + p.metodo
    otra = db.scalar(select(Usuario.id).where(getattr(Usuario, campo) == p.sub, Usuario.id != u.id,
                                              Usuario.borrado.is_(None), Usuario.fusionada_en.is_(None)))
    if otra is not None:
        return "no_se_pudo"
    setattr(u, campo, p.sub)
    db.commit()
    return ""


def parar(request: Request, db, metodo: str, correo: str, sub: str | None, invitacion: str | None, desde_app: bool = False):
    """A sign-in that would create an account: park it and send the person to the question."""
    token = abrir(db, metodo, correo, sub, invitacion, desde_app=desde_app)
    resp = RedirectResponse(f"/cuenta/nueva/{token}", 303)
    _cookie(resp, token, request.app.state.settings)
    return resp


# --- pages ---

def _no_vale(request: Request):
    return render(request, "mensaje.html", status=400, titulo=request.state.t("nuevo.no_vale_t"), texto=request.state.t("nuevo.no_vale_x"),
                  sin_volver=True)


@router.get("/cuenta/nueva/{token}")
def pregunta(request: Request, token: str, db=Depends(get_db)):
    p = _propia(request, db, token)
    if p is None or p.usado_en is not None:
        return _no_vale(request)
    return render(request, "cuenta_nueva.html", token=token, p=p, via=request.state.t("nuevo.via_" + p.metodo), relay=es_relay(p.correo))


@router.post("/cuenta/nueva/{token}/crear")
def crear(request: Request, token: str, form=Depends(formulario), usuario=Depends(actual), db=Depends(get_db)):
    p = _propia(request, db, token)
    if p is None:
        return _no_vale(request)
    if p.usado_en is not None:   # double click: already created, and this browser has the session
        if usuario is not None and usuario.id == p.usuario_id:
            return RedirectResponse("/", 303)
        return _no_vale(request)
    u, clave = crear_cuenta(db, p)
    if u is None:
        return render(request, "mensaje.html", status=400, titulo=request.state.t("nuevo.no_vale_t"), texto=request.state.t(clave), sin_volver=True)
    if u.suspendido is not None:
        return pagina_suspendida(request)
    cfg = request.app.state.settings
    valor = auth.crear_sesion(db, u, idioma_de_pagina(request))
    if p.metodo == "apple" and es_relay(p.correo):   # optional step: a real email to sign in from the web or Android too
        resp = render(request, "cuenta_nueva_correo.html", token=token)
        poner_sesion(resp, valor, cfg)
        _cookie(resp, token, cfg)
        return resp
    resp = _terminar(request, db, u, p)
    poner_sesion(resp, valor, cfg)
    return resp


def _terminar(request: Request, db, u: Usuario, p: RegistroPendiente, formas: bool = False) -> RedirectResponse:
    if p.desde_app:
        resp = RedirectResponse(_liga_app(db, u, "/cuenta/formas" if formas else ""), 303)
    elif formas:
        resp = RedirectResponse("/cuenta/formas", 303)
    else:
        volver = request.cookies.get(oauth.COOKIE_VOLVER, "")
        # a new account does the first-start steps first; the group invitation waits in the cookie until Inicio hands it back
        resp = RedirectResponse("/" if oauth.LIGA_GRUPO.fullmatch(volver) else oauth.destino_login(volver, onboarding.completo(db, u)), 303)
    resp.delete_cookie(COOKIE, path="/")
    if not oauth.LIGA_GRUPO.fullmatch(request.cookies.get(oauth.COOKIE_VOLVER, "")):
        resp.delete_cookie(oauth.COOKIE_VOLVER, path="/")
    return resp


@router.post("/cuenta/nueva/{token}/correo")
def correo_opcional(request: Request, token: str, form=Depends(formulario), usuario=Depends(actual), db=Depends(get_db)):
    """The optional «¿Agregas un correo?» step after a new Apple account with a hidden email."""
    p = _propia(request, db, token)
    if p is None or usuario is None or p.usuario_id != usuario.id:
        return _no_vale(request)
    return _terminar(request, db, usuario, p, formas=form.get("accion") == "agregar")


@router.post("/cuenta/nueva/{token}/tengo")
def tengo_cuenta(request: Request, token: str, form=Depends(formulario), db=Depends(get_db)):
    p = _propia(request, db, token)
    if p is None or p.usado_en is not None:
        return _no_vale(request)
    p.tiene_cuenta_en = ahora()
    db.commit()
    resp = RedirectResponse(f"/cuenta/nueva/{token}/entrar", 303)
    return resp


@router.get("/cuenta/nueva/{token}/entrar")
def entrar_vieja(request: Request, token: str, db=Depends(get_db)):
    p = _propia(request, db, token)
    if p is None or p.usado_en is not None or p.tiene_cuenta_en is None:
        return _no_vale(request)
    t = request.state.t
    quien = {"correo": p.correo, "google": t("nuevo.quien_google", correo=p.correo), "apple": t("nuevo.quien_apple")}[p.metodo]
    return render(request, "cuenta_nueva_entrar.html", token=token, p=p, quien=quien, web=not p.desde_app)


@router.get("/app/listo")
def app_listo(request: Request, c: str = "", next: str = ""):
    """The app's WebView lands here after the flow; the app intercepts it, exchanges `c` for a session (`POST /api/app/liga`) and
    carries on. In a normal browser it just says so (the one-use `c` is not spent by this page)."""
    return render(request, "mensaje.html", titulo=i18n.t("nuevo.listo_t", request.state.idioma), texto=i18n.t("nuevo.listo_x", request.state.idioma),
                  sin_volver=True)
