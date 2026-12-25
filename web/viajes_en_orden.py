"""O2: the test switch «Viajes en orden (prueba)», per person and per group (docs/PLAN_VIAJES_EN_ORDEN.md).

Off (None or False) for everyone. Nothing else in the app reads it yet. Only the admin turns it on, from /admin.
"""
from sqlalchemy.orm import Session

from viaje import orden

from .modelos import Grupo, Usuario


def persona_lo_tiene(usuario: Usuario | None) -> bool:
    return usuario is not None and usuario.borrado is None and bool(usuario.viajes_en_orden)


def grupo_lo_tiene(grupo: Grupo | None) -> bool:
    return grupo is not None and bool(grupo.viajes_en_orden)


def poner(db: Session, tipo: str, ident: int, encendido: bool) -> Usuario | Grupo | None:
    """Sets the switch on a person (`tipo="persona"`) or a group (`"grupo"`). None if it does not exist. Commits."""
    fila = db.get(Usuario if tipo == "persona" else Grupo, ident)
    if fila is None or (tipo == "persona" and fila.borrado is not None):
        return None
    fila.viajes_en_orden = encendido
    db.commit()
    return fila


def zonas_ocultas(db: Session, uid: int) -> tuple:
    """The ordered trips this person does not see: all of them when the switch is off (what they won there stays stored; it just does not show)."""
    return () if persona_lo_tiene(db.get(Usuario, uid)) else orden.TRIPS
