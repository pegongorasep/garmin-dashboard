"""«Formas de entrar»: the person's own sign-in methods (main email, extra emails, Google, Apple) and how to add an email.
Adding an email always goes through a code sent TO THAT EMAIL; the answer never says whether the email already has an account.
If it does, the proof is kept (verified) and the person is sent to the merge page (phase C3). Only the person themself (no coach view)."""
import hmac
import secrets
import threading
from datetime import timedelta

from fastapi import APIRouter, Depends, Request
from fastapi.responses import RedirectResponse
from sqlalchemy import func, select

from dashboard import i18n

from . import auth
from .deps import actual, formulario, get_db, render
from .modelos import CorreoCuenta, PruebaCorreo, ahora

router = APIRouter()

MIN_PRUEBA = 10            # minutes a code lives
MIN_PRUEBA_VERIFICADA = 30   # minutes a verified proof stays usable (merge page)
INTENTOS_PRUEBA = 5
ENVIOS_POR_HORA = 5        # per requester, and per target email
AVISOS = {"agregado", "ya_tuyo", "tope", "quitado", "principal", "google_ligada", "google_quitada", "apple_quitada",
          "no_apple", "no_se_pudo"}
_TURNO = threading.Lock()   # routes run in threads: without it a burst would skip the hourly limit


def es_relay(correo: str) -> bool:
    """Apple's hidden-email relay address."""
    return auth.normalizar_correo(correo).endswith("@privaterelay.appleid.com")


def _hash(secret_key: str, usuario_id: int, correo: str, codigo: str) -> str:
    return hmac.new(secret_key.encode(), f"{usuario_id}:{correo}:{codigo}".encode(), "sha256").hexdigest()


def _sesion_hash(request: Request) -> str | None:
    cookie = request.cookies.get(auth.COOKIE_SESION)
    return auth.hash_token(cookie) if cookie else None


def correos_de(db, usuario) -> list[CorreoCuenta]:
    return list(db.scalars(select(CorreoCuenta).where(CorreoCuenta.usuario_id == usuario.id).order_by(CorreoCuenta.id)))


def pedir_prueba(db, secret_key: str, usuario, correo: str, sesion: str | None) -> str | None:
    """New proof for (this account, this email): the plain 6-digit code, or None when a limit is hit (the caller still
    answers the same). Replaces any pending proof of the same pair. Commits."""
    db.commit()
    with _TURNO:
        desde = ahora() - timedelta(hours=1)
        propios = db.scalar(select(func.count()).select_from(PruebaCorreo).where(
            PruebaCorreo.usuario_id == usuario.id, PruebaCorreo.creado > desde))
        al_correo = db.scalar(select(func.count()).select_from(PruebaCorreo).where(
            PruebaCorreo.correo == correo, PruebaCorreo.creado > desde))
        if propios >= ENVIOS_POR_HORA or al_correo >= ENVIOS_POR_HORA:
            return None
        for vieja in db.scalars(select(PruebaCorreo).where(
                PruebaCorreo.usuario_id == usuario.id, PruebaCorreo.correo == correo, PruebaCorreo.usada_en.is_(None))):
            vieja.usada_en = ahora()   # one pending per pair (kept, so the hourly count still sees it)
        codigo = f"{secrets.randbelow(10**6):06d}"
        db.add(PruebaCorreo(usuario_id=usuario.id, correo=correo, sesion_hash=sesion,
                            codigo_hash=_hash(secret_key, usuario.id, correo, codigo), expira=ahora() + timedelta(minutes=MIN_PRUEBA)))
        db.commit()
        return codigo


def gastar_prueba(db, secret_key: str, usuario, correo: str, codigo: str, sesion: str | None) -> PruebaCorreo | None:
    """Checks the newest live proof of (this account, this email). Every miss counts; the 5th kills it. Right code = the
    proof is marked verified (kept, valid MIN_PRUEBA_VERIFICADA minutes). None if wrong/dead."""
    p = db.scalar(select(PruebaCorreo).where(
        PruebaCorreo.usuario_id == usuario.id, PruebaCorreo.correo == correo, PruebaCorreo.usada_en.is_(None),
        PruebaCorreo.verificado_en.is_(None), PruebaCorreo.expira > ahora(),
        PruebaCorreo.intentos < INTENTOS_PRUEBA).order_by(PruebaCorreo.id.desc()))
    if p is None:
        return None
    buenos = (p.sesion_hash is None or (sesion is not None and hmac.compare_digest(p.sesion_hash, sesion))) and \
        hmac.compare_digest(p.codigo_hash, _hash(secret_key, usuario.id, correo, (codigo or "").strip()))
    cond = [PruebaCorreo.id == p.id, PruebaCorreo.verificado_en.is_(None), PruebaCorreo.intentos < INTENTOS_PRUEBA]
    vals = {"verificado_en": ahora(), "expira": ahora() + timedelta(minutes=MIN_PRUEBA_VERIFICADA)} if buenos \
        else {"intentos": PruebaCorreo.intentos + 1}
    r = db.execute(PruebaCorreo.__table__.update().where(*cond).values(**vals))
    db.commit()
    if not (buenos and r.rowcount == 1):
        return None
    db.refresh(p)
    return p


def prueba_verificada(db, usuario, prueba_id: int) -> PruebaCorreo | None:
    """A verified, unexpired, unused proof of this account (phase C3 uses it for the merge page)."""
    p = db.get(PruebaCorreo, prueba_id)
    if p is None or p.usuario_id != usuario.id or p.verificado_en is None or p.usada_en is not None or p.expira <= ahora():
        return None
    return p


def puede_quitar_apple(db, usuario) -> bool:
    """Unlinking Apple must not strand the person: if every email is an Apple relay one, Apple is the only way in."""
    correos = [usuario.correo] + [c.correo for c in correos_de(db, usuario)]
    return any(not es_relay(c) for c in correos)


def _pagina(request, db, usuario, aviso: str = "", error: str = "", pendiente: str = "", status: int = 200):
    extras = correos_de(db, usuario)
    return render(request, "formas_entrar.html", status=status, atleta=usuario, pref="", extras=extras,
                  google_ligada=bool(usuario.google_sub), apple_ligada=bool(usuario.apple_sub),
                  puede_agregar=len(extras) < auth.MAX_CORREOS_EXTRA,
                  puede_quitar_apple=puede_quitar_apple(db, usuario),
                  ok=request.state.t("formas.av_" + aviso) if aviso in AVISOS else "", error=error, pendiente=pendiente)


@router.get("/cuenta/formas")
def formas(request: Request, m: str = "", usuario=Depends(actual), db=Depends(get_db)):
    if usuario is None:
        return RedirectResponse("/entrar", 303)
    return _pagina(request, db, usuario, aviso=m)


@router.post("/cuenta/formas/agregar")
def agregar(request: Request, form=Depends(formulario), usuario=Depends(actual), db=Depends(get_db)):
    if usuario is None:
        return RedirectResponse("/entrar", 303)
    correo = auth.normalizar_correo(str(form.get("correo", "")))
    if not auth.correo_valido(correo):
        return _pagina(request, db, usuario, error=request.state.t("formas.correo_invalido"), status=400)
    cfg = request.app.state.settings
    codigo = pedir_prueba(db, cfg.secret_key, usuario, correo, _sesion_hash(request))
    if codigo:   # same mail whether the address is free, this account's or another's
        idioma = usuario.idioma or request.state.idioma
        request.app.state.enviar(cfg, correo, i18n.t("correo.prueba_asunto", idioma), i18n.t("correo.prueba_texto", idioma, codigo=codigo))
    return _pagina(request, db, usuario, pendiente=correo)   # always the same answer (also when a limit stopped the mail)


@router.post("/cuenta/formas/codigo")
def codigo(request: Request, form=Depends(formulario), usuario=Depends(actual), db=Depends(get_db)):
    if usuario is None:
        return RedirectResponse("/entrar", 303)
    correo = auth.normalizar_correo(str(form.get("correo", "")))
    p = gastar_prueba(db, request.app.state.settings.secret_key, usuario, correo, str(form.get("codigo", "")), _sesion_hash(request))
    if p is None:
        return _pagina(request, db, usuario, error=request.state.t("formas.codigo_mal"), pendiente=correo, status=400)
    dueno = auth.buscar_por_correo(db, correo)
    if dueno is not None and dueno.id == usuario.id:
        p.usada_en = ahora()
        db.commit()
        return RedirectResponse("/cuenta/formas?m=ya_tuyo", 303)
    if auth.correo_libre(db, correo):
        p.usada_en = ahora()
        db.commit()
        ok = auth.agregar_correo(db, usuario, correo)
        if not ok:
            full = len(correos_de(db, usuario)) >= auth.MAX_CORREOS_EXTRA
            return RedirectResponse("/cuenta/formas?m=" + ("tope" if full else "no_se_pudo"), 303)
        return RedirectResponse("/cuenta/formas?m=agregado", 303)
    return RedirectResponse(f"/cuenta/unir/{p.id}", 303)   # belongs to another account (or a deleted one): never added here


@router.get("/cuenta/unir/{prueba_id}")
def unir(request: Request, prueba_id: int, usuario=Depends(actual), db=Depends(get_db)):
    """Placeholder until phase C3 builds the merge page."""
    if usuario is None:
        return RedirectResponse("/entrar", 303)
    p = prueba_verificada(db, usuario, prueba_id)
    if p is None:
        return RedirectResponse("/cuenta/formas?m=no_se_pudo", 303)
    return render(request, "mensaje.html", titulo=request.state.t("formas.unir_titulo"), texto=request.state.t("formas.unir_pronto"))


@router.post("/cuenta/formas/quitar")
def quitar(form=Depends(formulario), usuario=Depends(actual), db=Depends(get_db)):
    if usuario is None:
        return RedirectResponse("/entrar", 303)
    fila = _fila_extra(db, usuario, form)
    if fila is None:
        return RedirectResponse("/cuenta/formas?m=no_se_pudo", 303)
    db.delete(fila)
    db.commit()
    return RedirectResponse("/cuenta/formas?m=quitado", 303)


@router.post("/cuenta/formas/principal")
def hacer_principal(form=Depends(formulario), usuario=Depends(actual), db=Depends(get_db)):
    """Swap: the chosen extra email becomes the main one and the old main becomes an extra (one transaction)."""
    if usuario is None:
        return RedirectResponse("/entrar", 303)
    fila = _fila_extra(db, usuario, form)
    if fila is None:
        return RedirectResponse("/cuenta/formas?m=no_se_pudo", 303)
    fila.correo, usuario.correo = usuario.correo, fila.correo
    db.commit()
    return RedirectResponse("/cuenta/formas?m=principal", 303)


@router.post("/cuenta/formas/google/quitar")
def quitar_google(form=Depends(formulario), usuario=Depends(actual), db=Depends(get_db)):
    if usuario is None:
        return RedirectResponse("/entrar", 303)
    usuario.google_sub = None   # the main email always remains a way in
    db.commit()
    return RedirectResponse("/cuenta/formas?m=google_quitada", 303)


@router.post("/cuenta/formas/apple/quitar")
def quitar_apple(form=Depends(formulario), usuario=Depends(actual), db=Depends(get_db)):
    if usuario is None:
        return RedirectResponse("/entrar", 303)
    if not puede_quitar_apple(db, usuario):
        return RedirectResponse("/cuenta/formas?m=no_apple", 303)
    usuario.apple_sub = None
    db.commit()
    return RedirectResponse("/cuenta/formas?m=apple_quitada", 303)


def _fila_extra(db, usuario, form) -> CorreoCuenta | None:
    try:
        fila = db.get(CorreoCuenta, int(form.get("id", "")))
    except (TypeError, ValueError):
        return None
    return fila if fila is not None and fila.usuario_id == usuario.id else None
