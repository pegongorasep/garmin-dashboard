"""Limpieza de cuentas que nunca entraron: con el registro abierto, pedir un código crea la cuenta; si la persona jamás
lo usa (`usuarios.verificado` sigue en None) la cuenta se borra a las 24 h con todo lo suyo. Sin rutas; la corre `web.cli limpiar-cuentas`."""
from datetime import datetime, timedelta

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from .cuenta import borrar_cuenta
from .modelos import RegistroPendiente, Usuario, ahora

HORAS = 24


def limpiar_sin_verificar(db: Session, ahora_: datetime | None = None) -> int:
    """Borra las cuentas sin verificar de más de 24 h (nunca un admin ni una verificada); devuelve cuántas.
    No las anota en `cuentas_borradas`: esa tabla cuenta personas que se fueron, y estas nunca llegaron."""
    corte = (ahora_ or ahora()) - timedelta(hours=HORAS)
    db.execute(delete(RegistroPendiente).where(RegistroPendiente.expira < corte))   # parked «¿Es tu primera vez?» sign-ins nobody answered
    db.commit()
    ids = db.scalars(select(Usuario.id).where(Usuario.verificado.is_(None), Usuario.es_admin.is_(False), Usuario.creado < corte)).all()
    for uid in ids:
        u = db.get(Usuario, uid)
        if u is not None and u.verificado is None and not u.es_admin:
            borrar_cuenta(db, u, registrar=False)
    return len(ids)
