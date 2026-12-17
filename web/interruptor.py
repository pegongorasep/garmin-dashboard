"""Interruptor de la reorganización «Viajes primero» (docs/PLAN_VIAJES.md): quién ve la barra nueva (Viajes | Entreno).
Mientras dura la prueba solo la ven los admins y las cuentas `.test`. Este módulo se borra en la fase V8 del plan."""
from . import auth


def viajes(usuario) -> bool:
    return bool(usuario.es_admin) or auth.es_correo_prueba(usuario.correo)
