"""What a passport stamp says besides its drawing (docs/PLAN_PULIDO_UX.md F5): the ink tier (the route's level), running or walking, and the faces of
the people who did a group trip. Python decides; `site/viaje_sellos.js` only paints. No dates, no place ids, no names."""
from sqlalchemy import select
from sqlalchemy.orm import Session

import viaje as datos_viaje

from . import grupos
from .modelos import MiembroGrupo, Usuario

MAX_CARAS = 3   # faces on a group stamp; the rest is «+N»


def tinta_de(nivel: int | None, *, oro: bool = False, camino: bool = False) -> str:
    """The ink of a stamp: «oro» (zone complete), «camino» (routes outside the ladder: their own yellow and blue), else by level:
    1–2 «jade», 3–4 «maya», 5–6 «rosa», 7 «plata». Stamps earned before the levels take the level their route has now (`nivel_de`)."""
    if oro:
        return "oro"
    if camino or nivel is None:
        return "camino"
    return "jade" if nivel <= 2 else "maya" if nivel <= 4 else "rosa" if nivel <= 6 else "plata"


def modo_de(ruta_id: str | None) -> str:
    """«caminar» for a walking route, else «correr»."""
    return "caminar" if datos_viaje.es_caminata(ruta_id) else "correr"


def marca_de(pais: dict, ruta_id: str | None, *, oro: bool = False) -> dict:
    """{nivel (None for gold and routes outside the ladder), tinta, modo[, emblema]} of a stamp."""
    if oro:
        return {"nivel": None, "tinta": "oro", "modo": "correr", "emblema": pais.get("emblema") or "trofeo"}
    nivel = datos_viaje.nivel_de(ruta_id) if ruta_id else None
    camino = pais.get("pais") == "camino_primitivo"
    return {"nivel": None if camino else nivel, "tinta": tinta_de(nivel, camino=camino), "modo": modo_de(ruta_id)}


def recortar(caras: list[dict], maximo: int = MAX_CARAS) -> tuple[list[dict], int]:
    """(the first `maximo` faces, how many more). Pure."""
    return caras[:maximo], max(0, len(caras) - maximo)


def caras_de_grupo(db: Session, viewer_id: int, gid: int, ocultos: set[int]) -> dict:
    """The faces on a group stamp: the viewer first, then the members who share (not paused) that the viewer has not blocked or reported, at most
    `MAX_CARAS`, and `mas` = how many more. Each: {iniciales, color (0-5, by order, like the group's little faces), foto (the profile photo url or None)}.
    Only what the group screen already shows to this person."""
    filas = db.execute(select(MiembroGrupo.usuario_id).where(MiembroGrupo.grupo_id == gid, MiembroGrupo.pausado.is_(False))
                       .order_by(MiembroGrupo.id)).all()
    ids = [u for (u,) in filas if u == viewer_id or u not in ocultos]
    ids.sort(key=lambda u: u != viewer_id)   # the viewer first; the rest keep the join order
    if not ids:
        return {"caras": [], "mas": 0}
    usuarios = {u.id: u for u in db.scalars(select(Usuario).where(Usuario.id.in_(ids), Usuario.borrado.is_(None)))}
    con_foto = grupos.con_foto(db, ids)
    caras = []
    for i in ids:
        u = usuarios.get(i)
        if u is None:
            continue
        caras.append({"iniciales": grupos.iniciales(grupos.nombre_de(u)), "color": len(caras) % 6, "foto": f"/perfil/foto/{i}" if i in con_foto else None})
    visibles, mas = recortar(caras)
    return {"caras": visibles, "mas": mas}
