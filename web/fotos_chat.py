"""Fotos del chat del grupo (docs/PLAN_FOTOS_CHAT.md). Una foto por mensaje; se recodifica siempre (sin EXIF/GPS, 1600 px, JPEG).
Se guardan por clave opaca: en el bucket privado `FOTOS_BUCKET` (Cloud Run, cuenta de servicio por defecto) o, sin bucket, en una
carpeta local (`FOTOS_DIR`, por defecto `web/fotos_dev/`; en pruebas, una temporal). Solo la web las sirve, a miembros del grupo.
Los borrados que dependen de un `commit` (grupo, cuenta, mensaje) se anotan con `pedir_borrar` y salen después del commit."""
import io
import logging
import secrets
from pathlib import Path

from PIL import Image, ImageOps, UnidentifiedImageError
from sqlalchemy import event
from sqlalchemy.orm import Session

log = logging.getLogger(__name__)

MAX_BYTES = 10 * 1024 * 1024
MAX_PIXELES = 50_000_000   # as decoded (a JPEG decodes already reduced); a 48 MP phone photo fits
LADO = 1600
CALIDAD = 80
FORMATOS = ("JPEG", "MPO", "PNG", "WEBP", "HEIF")
PENDIENTES = "fotos_chat_borrar"
_cfg = None
_cliente = None


class FotoInvalida(Exception):
    """args[0] = sufijo de la clave `chat.err.<x>`: foto_formato | foto_grande."""


def configurar(settings) -> None:
    global _cfg
    _cfg = settings


def recodificar(datos: bytes) -> tuple[bytes, int, int]:
    """Valida y recodifica: (jpeg, ancho, alto). Lanza FotoInvalida."""
    if len(datos) > MAX_BYTES:
        raise FotoInvalida("foto_grande")
    try:
        with Image.open(io.BytesIO(datos)) as im:
            if im.format not in FORMATOS:
                raise FotoInvalida("foto_formato")
            im.draft("RGB", (LADO, LADO))   # a JPEG is decoded at the smallest scale that still covers LADO; others ignore it
            if im.width * im.height > MAX_PIXELES:
                raise FotoInvalida("foto_grande")
            im.verify()
        with Image.open(io.BytesIO(datos)) as im:
            im.draft("RGB", (LADO, LADO))
            # Memory: only the decoded image is ever held at full size. Reduce first, then turn and flatten the small one.
            if im.mode == "P":   # a palette cannot be resampled
                im = im.convert("RGBA" if "transparency" in im.info else "RGB")
            exif_orientation = im.getexif().get(0x0112)
            im.thumbnail((LADO, LADO), Image.Resampling.LANCZOS)
            if exif_orientation:
                im.getexif()[0x0112] = exif_orientation
            im = ImageOps.exif_transpose(im)
            if im.mode in ("RGBA", "LA", "PA"):
                rgba = im.convert("RGBA")
                fondo = Image.new("RGB", rgba.size, (255, 255, 255))
                fondo.paste(rgba, mask=rgba.getchannel("A"))
                im = fondo
            else:
                im = im.convert("RGB")
    except FotoInvalida:
        raise
    except (UnidentifiedImageError, Image.DecompressionBombError, Image.DecompressionBombWarning, OSError, ValueError, SyntaxError):
        raise FotoInvalida("foto_formato")
    salida = io.BytesIO()
    im.save(salida, "JPEG", quality=CALIDAD, optimize=True)   # sin exif= ni icc_profile=: no se guarda ningún metadato
    return salida.getvalue(), im.width, im.height


def _nombre(grupo_id: int, clave: str) -> str:
    return f"chat/{int(grupo_id)}/{clave}.jpg"


def _bucket(settings):
    global _cliente
    if _cliente is None:
        from google.cloud import storage   # import tardío: solo en producción
        _cliente = storage.Client()
    return _cliente.bucket(settings.fotos_bucket)


def _ruta(settings, nombre: str) -> Path:
    base = Path(settings.fotos_dir) if settings.fotos_dir else Path(__file__).parent / "fotos_dev"
    return base / nombre


def guardar(settings, grupo_id: int, jpeg: bytes) -> str:
    """Guarda y devuelve la clave opaca. Hace red (GCS): llamar sin transacción abierta."""
    clave = secrets.token_urlsafe(24)
    nombre = _nombre(grupo_id, clave)
    if settings.fotos_bucket:
        _bucket(settings).blob(nombre).upload_from_string(jpeg, content_type="image/jpeg")
    else:
        ruta = _ruta(settings, nombre)
        ruta.parent.mkdir(parents=True, exist_ok=True)
        ruta.write_bytes(jpeg)
    return clave


def leer(settings, grupo_id: int, clave: str) -> bytes | None:
    nombre = _nombre(grupo_id, clave)
    try:
        if settings.fotos_bucket:
            return _bucket(settings).blob(nombre).download_as_bytes()
        ruta = _ruta(settings, nombre)
        return ruta.read_bytes() if ruta.is_file() else None
    except Exception as e:   # noqa: BLE001
        log.warning("fotos_chat: leer (%s)", type(e).__name__)
        return None


def borrar(settings, grupo_id: int, clave: str) -> None:
    """Nunca lanza: una foto que no se pudo borrar solo queda en el log."""
    nombre = _nombre(grupo_id, clave)
    try:
        if settings.fotos_bucket:
            _bucket(settings).blob(nombre).delete()
        else:
            _ruta(settings, nombre).unlink(missing_ok=True)
    except Exception as e:   # noqa: BLE001
        log.warning("fotos_chat: borrar (%s)", type(e).__name__)


def pedir_borrar(db: Session, grupo_id: int, clave: str | None) -> None:
    """Anota la foto para borrarla cuando la transacción haga commit (si se deshace, no se borra nada)."""
    if clave:
        db.info.setdefault(PENDIENTES, []).append((grupo_id, clave))


@event.listens_for(Session, "after_commit")
def _tras_commit(db: Session) -> None:
    pend = db.info.pop(PENDIENTES, None)
    if pend and _cfg is not None:
        for gid, clave in pend:
            borrar(_cfg, gid, clave)


@event.listens_for(Session, "after_rollback")
def _tras_rollback(db: Session) -> None:
    db.info.pop(PENDIENTES, None)
