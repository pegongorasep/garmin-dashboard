"""Utilerías de «a quién le toca esta pantalla»: resolver la persona (propia o del coach), su prefijo de URL y lo guardado.
Sin rutas (no tiene `router`)."""
import copy

from fastapi import HTTPException
from fastapi.responses import RedirectResponse
from sqlalchemy.orm import Session

from .modelos import Ajustes, Plan, Usuario
from .permisos import puede_editar


def resolver(db: Session, usuario: Usuario | None, atleta_id: int | None):
    """(atleta, None) si `usuario` puede editarlo; (None, respuesta) si hay que ir a /entrar. 404 si no puede."""
    if usuario is None:
        return None, RedirectResponse("/entrar", 303)
    aid = atleta_id or usuario.id
    if not puede_editar(db, usuario, aid):
        raise HTTPException(404)
    return db.get(Usuario, aid), None


def prefijo(usuario: Usuario, atleta: Usuario) -> str:
    return "" if usuario.id == atleta.id else f"/a/{atleta.id}"


def crudo_de(db: Session, atleta: Usuario) -> dict | None:
    fila = db.get(Ajustes, atleta.id)
    return copy.deepcopy(fila.config) if fila else None


def plan_guardado(db: Session, atleta: Usuario) -> dict | None:
    fila = db.get(Plan, atleta.id)
    return copy.deepcopy(fila.plan) if fila else None
