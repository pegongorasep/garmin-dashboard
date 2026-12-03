"""G5: formatos de báscula que no reconocimos. Se guarda solo el formato (encabezados de columna o modelo impreso), nunca valores
ni el archivo; un correo al admin por formato al día. Nada de esto bloquea ni truena la subida. Lógica."""
import hashlib
import logging
import re

import sqlalchemy as sa
from sqlalchemy.orm import Session

from dashboard import i18n
from .modelos import FormatoVisto, Usuario, ahora

log = logging.getLogger("web.formatos")
MAX_MODELO, MAX_ENCABEZADOS, MAX_NOMBRE = 80, 60, 40


def _limpio(t) -> str:
    return re.sub(r"[\x00-\x1f\x7f]+", " ", str(t or "")).strip()


def limpiar(tipo: str, modelo, encabezados) -> tuple[str, str | None, list | None]:
    """(tipo, modelo ≤80 o None, encabezados o None): solo nombres de columna, acotados."""
    tipo = tipo if tipo in ("csv", "excel", "foto") else "foto"
    modelo = _limpio(modelo)[:MAX_MODELO] or None
    enc = [_limpio(e)[:MAX_NOMBRE] for e in (encabezados or []) if isinstance(e, str) and _limpio(e)][:MAX_ENCABEZADOS] or None
    return tipo, modelo, enc


def firma_de(tipo: str, modelo, encabezados) -> str:
    """Hash corto y estable: encabezados normalizados (tablas) o el modelo normalizado (foto)."""
    if encabezados:
        base = "t:" + "|".join(re.sub(r"\s+", " ", e).lower() for e in encabezados)
    else:
        base = "m:" + re.sub(r"[^a-z0-9]+", "", (modelo or "").lower())
    return hashlib.sha256(base.encode()).hexdigest()[:16]


def registrar(db: Session, usuario: Usuario, tipo: str, modelo=None, encabezados=None) -> dict | None:
    """Upsert (veces + 1) y commit. Devuelve lo que va en el correo si toca avisar (el primero de esa firma en el día), si no None.
    Nunca lanza."""
    try:
        tipo, modelo, enc = limpiar(tipo, modelo, encabezados)
        firma = firma_de(tipo, modelo, enc)
        ahora_ = ahora()
        hoy = ahora_.replace(hour=0, minute=0, second=0, microsecond=0)
        ya_hoy = db.scalar(sa.select(sa.func.count()).select_from(FormatoVisto)
                           .where(FormatoVisto.firma == firma, FormatoVisto.ultima >= hoy)) or 0
        fila = db.scalar(sa.select(FormatoVisto).where(FormatoVisto.firma == firma, FormatoVisto.usuario_id == usuario.id))
        if fila is None:
            db.add(FormatoVisto(firma=firma, tipo=tipo, modelo_leido=modelo, encabezados=enc, usuario_id=usuario.id,
                                veces=1, primera=ahora_, ultima=ahora_))
        else:
            fila.veces += 1
            fila.ultima = ahora_
            fila.modelo_leido = modelo or fila.modelo_leido
            fila.encabezados = enc or fila.encabezados
        db.commit()
        return None if ya_hoy else {"correo": usuario.correo, "tipo": tipo, "modelo": modelo, "encabezados": enc, "firma": firma}
    except Exception:
        db.rollback()
        log.error("no se pudo guardar el formato visto")
        return None


def avisar(app, db: Session, pendiente: dict | None) -> None:
    """Correo a los admin (uno por formato al día). Va al final y nunca lanza."""
    if not pendiente:
        return
    try:
        s = app.state.settings
        para = [u.correo for u in db.scalars(sa.select(Usuario).where(Usuario.es_admin.is_(True), Usuario.borrado.is_(None)))]
        if s.admin_correo and s.admin_correo.lower() not in [c.lower() for c in para]:
            para.append(s.admin_correo)
        db.commit()   # suelta la conexión antes de la red
        asunto = i18n.t("correo.formato_asunto", "es")
        texto = i18n.t("correo.formato_texto", "es", correo=pendiente["correo"], tipo=pendiente["tipo"],
                       modelo=pendiente["modelo"] or "-", encabezados=", ".join(pendiente["encabezados"] or []) or "-",
                       firma=pendiente["firma"])
        for c in para:
            app.state.enviar(s, c, asunto, texto)
    except Exception:
        log.error("no se pudo avisar de un formato visto")


def lista(db: Session) -> list[dict]:
    """Para /admin: lo guardado más reciente primero, con el correo de la persona."""
    filas = db.execute(sa.select(FormatoVisto, Usuario.correo).join(Usuario, Usuario.id == FormatoVisto.usuario_id)
                       .order_by(FormatoVisto.ultima.desc(), FormatoVisto.id.desc())).all()
    return [{"firma": f.firma, "tipo": f.tipo, "modelo": f.modelo_leido, "encabezados": ", ".join(f.encabezados or []),
             "correo": c, "veces": f.veces, "ultima": f.ultima.strftime("%Y-%m-%d %H:%M")} for f, c in filas]
