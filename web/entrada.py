"""Cuentas y entrada: /salud, entrar (código o liga), invitaciones, idioma, salir y el aviso de privacidad."""
from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import RedirectResponse

from dashboard import i18n

from . import auth, demo_mundo, oauth, onboarding, registro_nuevo, reglas_uso
from .deps import actual, formulario, get_db, idioma_de_pagina, pagina_suspendida, poner_sesion, render
from .modelos import Invitacion, Usuario
from .privacidad import VERSION_AVISO

router = APIRouter()


def _mandar_codigo(request: Request, db, usuario, idioma: str = "es", para: str | None = None) -> None:
    """The code goes to `para` (the address the person typed, main or extra of this account); default the main email."""
    settings = request.app.state.settings
    codigo = auth.crear_codigo(db, settings.secret_key, usuario)
    if codigo:
        request.app.state.enviar(settings, para or usuario.correo, i18n.t("correo.codigo_asunto", idioma),
                                 i18n.t("correo.codigo_texto", idioma, codigo=codigo))


def _es_su_correo(db, usuario, correo: str) -> bool:
    """True if `correo` (main or extra) belongs to this signed-in account."""
    u = auth.buscar_por_correo(db, correo)
    return u is not None and u.id == usuario.id


@router.get("/salud")
def salud():
    return {"ok": True}   # sin tocar la base: Cloud Run lo usa como sonda de arranque


@router.get("/entrar")
def entrar_form(request: Request, usuario=Depends(actual)):
    if usuario:
        return RedirectResponse("/", 303)
    return render(request, "entrar.html")

@router.post("/entrar")
def entrar(request: Request, form=Depends(formulario), db=Depends(get_db)):
    correo_in = str(form.get("correo", ""))
    solo_existente = form.get("existente") == "1"   # «Ya tengo cuenta» (web/registro_nuevo.py): never a new address, no checkbox
    if request.app.state.settings.exigir_reglas and form.get("reglas") != "on" and not solo_existente:   # the sign-up checkbox (browsers enforce it too)
        return render(request, "entrar.html", status=400, error=request.state.t("reg.err_casilla"))
    limite = request.app.state.__dict__.setdefault("limite_codigos_ip", auth.LimitePorIp())
    if limite.permite(auth.ip_de(request)):
        correo = auth.normalizar_correo(correo_in)
        u = auth.buscar_por_correo(db, correo)
        if u is None and not solo_existente and auth.correo_valido(correo):
            if registro_nuevo.preguntar(correo):   # a new address: the code waits in a parked registration, nothing is created yet
                cfg = request.app.state.settings
                codigo = registro_nuevo.pedir_codigo(db, cfg.secret_key, correo, reglas=form.get("reglas") == "on")
                if codigo:
                    request.app.state.enviar(cfg, correo, i18n.t("correo.codigo_asunto", request.state.idioma),
                                             i18n.t("correo.codigo_texto", request.state.idioma, codigo=codigo))
            else:
                u = auth.crear_o_buscar(db, correo)   # test accounts keep the instant sign-up
        if u:
            if form.get("reglas") == "on":
                reglas_uso.aceptar_si_nueva(db, u)
            _mandar_codigo(request, db, u, u.idioma or request.state.idioma, auth.normalizar_correo(correo_in))
    return render(request, "entrar.html", mensaje=request.state.t("entrar.mensaje_liga"), correo=auth.normalizar_correo(str(form.get("correo", ""))))   # siempre lo mismo

@router.post("/entrar/codigo")
def entrar_codigo(request: Request, form=Depends(formulario), usuario=Depends(actual), db=Depends(get_db)):
    correo_in = str(form.get("correo", ""))
    limite = request.app.state.__dict__.setdefault("limite_intentos_codigo_ip", auth.LimitePorIp(tope=auth.CODIGOS_POR_IP))
    if not limite.permite(auth.ip_de(request)):
        return render(request, "entrar.html", status=429, mensaje=request.state.t("entrar.mensaje_liga"),
                      correo=auth.normalizar_correo(correo_in), error=request.state.t("entrar.muchos_intentos"))
    u = demo_mundo.gastar_codigo(db, request, correo_in, str(form.get("codigo", "")))
    if u is None:
        if usuario and _es_su_correo(db, usuario, correo_in):
            # doble envío: el primero ya entró y el código es de un solo uso; no se crea otra sesión
            resp = RedirectResponse(oauth.destino_login(request.cookies.get(oauth.COOKIE_VOLVER, ""), onboarding.completo(db, usuario)), 303)
            resp.delete_cookie(oauth.COOKIE_VOLVER, path="/")
            return resp
        token = registro_nuevo.gastar_codigo(db, request.app.state.settings.secret_key, correo_in, str(form.get("codigo", "")))
        if token:   # right code for an address with no account: ask «¿Es tu primera vez?» before creating anything
            resp = RedirectResponse(f"/cuenta/nueva/{token}", 303)
            registro_nuevo._cookie(resp, token, request.app.state.settings)
            return resp
        return render(request, "entrar.html", status=400, mensaje=request.state.t("entrar.mensaje_liga"),
                      correo=auth.normalizar_correo(correo_in), error=request.state.t("entrar.codigo_mal"))
    if u.suspendido is not None:
        return pagina_suspendida(request)
    normal = oauth.destino_login(request.cookies.get(oauth.COOKIE_VOLVER, ""), onboarding.completo(db, u))
    resp = registro_nuevo.vincular(db, request, u, normal) or RedirectResponse(normal, 303)   # «Ya tengo cuenta»: attach the parked identity
    poner_sesion(resp, auth.crear_sesion(db, u, idioma_de_pagina(request)), request.app.state.settings)
    resp.delete_cookie(oauth.COOKIE_VOLVER, path="/")
    return resp

@router.get("/entrar/liga/{token}")
def liga_form(request: Request, token: str, usuario=Depends(actual), db=Depends(get_db)):
    # GET solo muestra el botón: los escáneres de correo abren las ligas y gastarían el token
    vigente = auth.liga_vigente(db, token)
    destino = db.get(Usuario, vigente.usuario_id) if vigente else None
    # con otra cuenta abierta se avisa: entrar la cierra (en Android la app instalada comparte la sesión del navegador)
    otra = {"actual": usuario.correo, "nuevo": destino.correo} if usuario and destino and usuario.id != destino.id else None
    return render(request, "liga.html", no_valida=vigente is None, otra=otra)

@router.post("/entrar/liga/{token}")
def liga(request: Request, token: str, form=Depends(formulario), db=Depends(get_db)):
    u = auth.gastar_liga(db, token)
    if u is None:
        return render(request, "liga.html", status=400, no_valida=True)
    if u.suspendido is not None:
        return pagina_suspendida(request)
    volver = request.cookies.get(oauth.COOKIE_VOLVER, "")
    resp = RedirectResponse(oauth.volver_seguro(volver), 303)   # conexión de una IA a medias
    poner_sesion(resp, auth.crear_sesion(db, u, idioma_de_pagina(request)), request.app.state.settings)
    resp.delete_cookie(oauth.COOKIE_VOLVER, path="/")
    return resp

@router.get("/invitacion/{token}")
def invitacion_form(request: Request, token: str, usuario=Depends(actual), db=Depends(get_db)):
    inv = auth.invitacion_vigente(db, token)
    if inv is None and usuario:
        usada = db.get(Invitacion, auth.hash_token(token))
        if usada is not None and usada.usada_por == usuario.id:
            return RedirectResponse("/", 303)
    return render(request, "invitacion.html", no_valida=inv is None, nota=inv.nota if inv else None, token=token)

@router.post("/invitacion/{token}")
def invitacion(request: Request, token: str, form=Depends(formulario), usuario=Depends(actual), db=Depends(get_db)):
    correo_in = str(form.get("correo", ""))
    if auth.invitacion_vigente(db, token) is None:
        if usuario and _es_su_correo(db, usuario, correo_in):
            return RedirectResponse("/", 303)   # doble envío: ya se creó la cuenta y ya hay sesión
        return render(request, "invitacion.html", status=400, no_valida=True)
    if not auth.correo_valido(correo_in):
        return render(request, "invitacion.html", status=400, nota=None, token=token, error=request.state.t("invitacion.correo_invalido"))
    if request.app.state.settings.exigir_reglas and form.get("reglas") != "on":
        return render(request, "invitacion.html", status=400, nota=None, token=token, error=request.state.t("reg.err_casilla"))
    correo = auth.normalizar_correo(correo_in)
    u = auth.buscar_por_correo(db, correo)
    if u is None and registro_nuevo.preguntar(correo):   # a new address: the invitation is spent only after «Sí, soy nuevo»
        cfg = request.app.state.settings
        codigo = registro_nuevo.pedir_codigo(db, cfg.secret_key, correo, invitacion=token, reglas=form.get("reglas") == "on")
        if codigo:
            request.app.state.enviar(cfg, correo, i18n.t("correo.codigo_asunto", request.state.idioma),
                                     i18n.t("correo.codigo_texto", request.state.idioma, codigo=codigo))
    elif u is None:
        u = auth.aceptar_invitacion(db, token, correo_in)   # test accounts keep the instant sign-up
    if u:
        if form.get("reglas") == "on":
            reglas_uso.aceptar_si_nueva(db, u)
        _mandar_codigo(request, db, u, u.idioma or request.state.idioma, auth.normalizar_correo(correo_in))
    return render(request, "invitacion.html", mensaje=request.state.t("entrar.mensaje_liga"), correo=auth.normalizar_correo(correo_in))   # igual exista o no la cuenta

@router.post("/idioma")
def cambiar_idioma(request: Request, form=Depends(formulario), usuario=Depends(actual), db=Depends(get_db)):
    nuevo = str(form.get("idioma", ""))
    if nuevo not in i18n.idiomas():
        raise HTTPException(400, "Idioma no válido")
    if usuario:
        usuario.idioma = nuevo
        db.commit()
        request.app.state.memoria_idioma.olvidar_persona(usuario.id)   # todas sus sesiones ven el idioma nuevo en la siguiente petición
    resp = RedirectResponse(oauth.ruta_relativa(str(form.get("siguiente", "/"))), 303)
    resp.set_cookie("idioma", nuevo, max_age=365 * 86400, httponly=True, secure=request.app.state.settings.cookie_segura, samesite="lax", path="/")
    return resp

@router.get("/salir")
def salir_form(request: Request):
    return render(request, "salir.html")

@router.post("/salir")
def salir(request: Request, form=Depends(formulario), db=Depends(get_db)):
    auth.cerrar_sesion(db, request.cookies.get(auth.COOKIE_SESION))
    request.app.state.memoria_idioma.olvidar_sesion(request.cookies.get(auth.COOKIE_SESION))
    resp = RedirectResponse("/", 303)
    resp.delete_cookie(auth.COOKIE_SESION, path="/")
    # Limpia la caché HTTP, no la copia de data.json del service worker (Cache Storage): esa la borran sw.js al ver este POST
    # y actualizar.js en la página sin sesión que sigue. Sin "storage": quitaría el worker, las notificaciones y localStorage.
    resp.headers["Clear-Site-Data"] = '"cache"'
    return resp

@router.get("/privacidad")
def privacidad(request: Request):
    return render(request, "privacidad.html", version=VERSION_AVISO)
