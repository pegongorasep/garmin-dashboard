"""G1: perfil de la persona (nombre, apellido, foto opcional).

La foto se recodifica con Pillow (256x256, recorte al centro, WebP): eso borra el EXIF/GPS. Se guarda en la base y solo
la sirve la ruta autenticada `/perfil/foto/{id}` (la dueña, su coach y quienes comparten grupo).
"""
import io

from fastapi import APIRouter, Depends, Request
from fastapi.responses import RedirectResponse, Response
from PIL import Image, ImageOps, UnidentifiedImageError
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from . import auth, oauth, onboarding, permisos, usuario_nombre, usuario_web
from .deps import actual, formulario, get_db, render
from .modelos import Ajustes, Consentimiento, FotoPerfil, ahora
from .privacidad import VERSION_AVISO

MAX_BYTES = 5 * 1024 * 1024
LADO = 256
FORMATOS = {"JPEG", "PNG", "WEBP"}
MAX_PIXELES = 50_000_000
COLORES = 6   # clases av-0..av-5 (tokens del sistema de diseño)
Image.MAX_IMAGE_PIXELS = MAX_PIXELES
MAX_PIXELES_DECODIFICADOS = 25_000_000   # what we accept to hold in memory (75 MB as RGB)


class FotoInvalida(ValueError):
    """`args[0]` es la clave i18n del error."""


def iniciales(u) -> str:
    """Dos letras: nombre + apellido. Sin nombre, la inicial del correo."""
    n, a = (u.nombre or "").strip(), (u.apellido or "").strip()
    if n or a:
        return ((n[:1]) + (a[:1])).upper()
    return (u.correo or "?")[:1].upper()


def color_de(usuario_id: int) -> int:
    """Color estable (0..COLORES-1) derivado del id."""
    return usuario_id % COLORES


def tiene_foto(db: Session, usuario_id: int) -> bool:
    return db.get(FotoPerfil, usuario_id) is not None


def con_foto(db: Session, ids) -> set[int]:
    """Cuáles de `ids` tienen foto, con una sola consulta (sin traer los bytes)."""
    ids = list(ids)
    if not ids:
        return set()
    return set(db.scalars(select(FotoPerfil.usuario_id).where(FotoPerfil.usuario_id.in_(ids))).all())


def urls_foto(db: Session, ids) -> dict[int, str]:
    """{id: dirección de su foto} de quienes tienen (una consulta). Quien llama decide a quién se le puede mandar."""
    return {i: f"/perfil/foto/{i}" for i in con_foto(db, ids)}


def procesar_foto(datos: bytes) -> bytes:
    """Valida y recodifica. Lanza FotoInvalida('perfil.err_...')."""
    if len(datos) > MAX_BYTES:
        raise FotoInvalida("perfil.err_grande")
    try:
        with Image.open(io.BytesIO(datos)) as im:
            if im.format not in FORMATOS:
                raise FotoInvalida("perfil.err_formato")
            im.draft("RGB", (LADO * 2, LADO * 2))   # a JPEG decodes already reduced; other formats ignore it
            # Pillow only warns between 1x and 2x MAX_IMAGE_PIXELS, and a few KB can declare that canvas.
            if im.width * im.height > MAX_PIXELES_DECODIFICADOS:
                raise FotoInvalida("perfil.err_grande")
            im = ImageOps.exif_transpose(im)
            im = ImageOps.fit(im.convert("RGB"), (LADO, LADO), Image.Resampling.LANCZOS)
    except FotoInvalida:
        raise
    except (UnidentifiedImageError, Image.DecompressionBombError, OSError, ValueError):
        raise FotoInvalida("perfil.err_formato")
    salida = io.BytesIO()
    im.save(salida, "WEBP", quality=80, method=6)   # sin pasar exif=: no se guarda ningún metadato
    return salida.getvalue()


def guardar_foto(db: Session, usuario_id: int, datos: bytes) -> None:
    f = db.get(FotoPerfil, usuario_id)
    if f is None:
        db.add(FotoPerfil(usuario_id=usuario_id, contenido=datos, tipo="image/webp", actualizada=ahora()))
    else:
        f.contenido, f.tipo, f.actualizada = datos, "image/webp", ahora()


def quitar_foto(db: Session, usuario_id: int) -> None:
    f = db.get(FotoPerfil, usuario_id)
    if f is not None:
        db.delete(f)

router = APIRouter()


def pantalla(request, usuario, db, status=200, error=None, valores=None):
    prueba = auth.es_correo_prueba(usuario.correo)
    if valores is None:
        valores = {"nombre": usuario.nombre or "", "apellido": usuario.apellido or "", "usuario": usuario.usuario or ""}
        if not usuario.nombre and usuario_nombre.es_de_correo(usuario.usuario, usuario.correo):
            valores["usuario"] = ""   # a handle guessed from the email is not shown as if the person had typed it: empty, with a labelled suggestion
        if prueba and not usuario.nombre:   # llega lleno: así el navegador no mete el nombre de quien la está probando
            valores = {"nombre": usuario.correo.partition("@")[0].capitalize(), "apellido": request.state.t("perfil.apellido_prueba")}
    return render(request, "perfil.html", status=status, atleta=usuario, pref="", error=error, v=valores, prueba=prueba,
                  foto=tiene_foto(db, usuario.id), primera_vez=not onboarding.completo(db, usuario),
                  falta_aviso=not onboarding.tiene_aviso(db, usuario), version=VERSION_AVISO)


@router.get("/perfil")
def perfil_get(request: Request, usuario=Depends(actual), db: Session = Depends(get_db)):
    if usuario is None:
        return RedirectResponse("/entrar", 303)
    if onboarding.renueva_aviso(db, usuario):
        return RedirectResponse("/", 303)   # el aviso nuevo se acepta en el diálogo de Hoy
    return pantalla(request, usuario, db)


@router.post("/perfil")
def perfil_post(request: Request, form=Depends(formulario), usuario=Depends(actual), db: Session = Depends(get_db)):
    if usuario is None:
        return RedirectResponse("/entrar", 303)
    nombre, apellido = str(form.get("nombre", "")).strip()[:60], str(form.get("apellido", "")).strip()[:60]
    pedido = usuario_nombre.normalizar(str(form.get("usuario", "")))
    valores = {"nombre": nombre, "apellido": apellido, "usuario": pedido or usuario.usuario or ""}
    t = request.state.t
    if not nombre or not apellido:
        return pantalla(request, usuario, db, 400, t("perfil.err_nombre"), valores)
    falta_aviso = not onboarding.tiene_aviso(db, usuario)
    if falta_aviso and form.get("acepto") != "on":
        return pantalla(request, usuario, db, 400, t("perfil.err_aviso"), valores)
    archivo = form.get("foto")
    nueva = None
    if archivo is not None and getattr(archivo, "filename", ""):
        crudo = archivo.file.read(MAX_BYTES + 1)
        if crudo:
            try:
                nueva = procesar_foto(crudo)
            except FotoInvalida as e:
                return pantalla(request, usuario, db, 400, t(e.args[0]), valores)
    if pedido and pedido != usuario.usuario:
        e = usuario_web.estado(db, usuario, pedido)
        if e != "ok":
            return pantalla(request, usuario, db, 400, t("perfil.err_usuario_" + e), valores)
    era_primera = not onboarding.completo(db, usuario)
    sin_nombre = not usuario.nombre
    usuario.nombre, usuario.apellido = nombre, apellido
    if pedido and pedido != usuario.usuario:
        usuario.usuario = pedido
        try:
            db.flush()   # the unique index decides a race lost between the live check and this save
        except IntegrityError:
            db.rollback()
            return pantalla(request, usuario, db, 400, t("perfil.err_usuario_tomado"), valores)
    elif sin_nombre and usuario_nombre.es_de_correo(usuario.usuario, usuario.correo):
        usuario_nombre.asignar(db, usuario, nombre, apellido)   # first time with a name: the email-based handle becomes pedro.gongora
    if falta_aviso:
        db.add(Consentimiento(usuario_id=usuario.id, version_aviso=VERSION_AVISO))
        if db.get(Ajustes, usuario.id) is None:
            usuario.sin_plan = True   # todos empiezan sin plan; lo arman desde la app
    if nueva is not None:
        guardar_foto(db, usuario.id, nueva)
    elif form.get("quitar_foto") == "on":
        quitar_foto(db, usuario.id)
    try:
        db.commit()
    except IntegrityError:   # somebody took the handle between the check and the save
        db.rollback()
        return pantalla(request, usuario, db, 400, t("perfil.err_usuario_tomado"), valores)
    if era_primera:   # the heart-rate question is not asked here: it comes later, once, in Entreno (`avisos.pedir_pulso`)
        if oauth.LIGA_GRUPO.fullmatch(request.cookies.get(oauth.COOKIE_VOLVER, "")):
            return RedirectResponse("/", 303)   # arrived through a group invitation: no install prompt now, Inicio hands the invitation back
        return RedirectResponse("/instalar?siguiente=/", 303)
    return RedirectResponse("/perfil?ok=1", 303)


@router.post("/privacidad/aceptar")
def aceptar_aviso(form=Depends(formulario), usuario=Depends(actual), db: Session = Depends(get_db)):
    """El diálogo del aviso nuevo (sobre Hoy). Sin la casilla no se guarda nada y el diálogo vuelve a salir."""
    if usuario is None:
        return RedirectResponse("/entrar", 303)
    if form.get("acepto") == "on" and onboarding.renueva_aviso(db, usuario):
        db.add(Consentimiento(usuario_id=usuario.id, version_aviso=VERSION_AVISO))
        db.commit()
    return RedirectResponse("/", 303)


@router.get("/perfil/foto/{usuario_id}")
def foto(usuario_id: int, usuario=Depends(actual), db: Session = Depends(get_db)):
    # La dueña, su coach y quienes comparten un grupo con ella.
    if not (permisos.puede_ver(db, usuario, usuario_id) or permisos.mismo_grupo(db, usuario, usuario_id)):
        return Response(status_code=404)
    f = db.get(FotoPerfil, usuario_id)
    if f is None:
        return Response(status_code=404)
    return Response(f.contenido, media_type=f.tipo, headers={"Cache-Control": "private, no-store"})
