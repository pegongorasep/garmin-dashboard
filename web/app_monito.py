"""Monito package for the native app (docs/CONTRATO_APP.md section 3, docs/PLAN_SALIDA2.md S3): the offline outing screen draws the person's
cabezon from local files. `GET /api/app/monito` -> {hash} (cheap: no photo bytes); `?bajar=1` -> the whole package. Only the person's own data.
The files are the very ones the web serves (`site/`), never copies."""
import base64
import hashlib
import json
import re
from functools import lru_cache

import sqlalchemy as sa
from fastapi import APIRouter, Depends, Request
from fastapi.responses import JSONResponse

import viaje as datos_viaje
from dashboard import premios as motor_premios
from viaje import orden

from . import tubo, viajes_en_orden
from . import vestuario as vestuario_web
from .deps import actual, get_db
from .modelos import FotoPerfil, Grupo, MiembroGrupo, PasoLugar, Premio, Viaje
from .sitio import SITE

router = APIRouter()

ARCHIVOS = ("monito_salida.html", "monito_salida.js", "corredor.js", "vestuario.js", "tokens.css")
DATOS = "monito_datos.js"   # generated here (not in site/): the app writes it next to the others; `monito_salida.js` reads `window.AHI_MONITO_DATA`
_SIN_CACHE = {"Cache-Control": "no-store"}


@lru_cache(maxsize=32)
def _leer(nombre: str, firma: tuple) -> str:
    return (SITE / nombre).read_text(encoding="utf-8")


def _archivo(nombre: str) -> str:
    """Contents of a `site/` file, re-read only when its mtime or size change."""
    st = (SITE / nombre).stat()
    return _leer(nombre, (st.st_mtime_ns, st.st_size))


def _zonas(db, usuario, idioma: str) -> tuple[list[dict], str | None]:
    """([{id, nombre, viste}] in catalog order, initial zone). Zones with something earned plus those of trips in progress; a fixed number of queries."""
    ganadas = set(db.scalars(sa.select(PasoLugar.pais).where(PasoLugar.usuario_id == usuario.id).distinct()))
    personal = db.scalar(sa.select(Viaje.pais).where(Viaje.usuario_id == usuario.id, Viaje.abandonado.is_not(True)))
    de_grupo = db.scalars(sa.select(Viaje.pais).join(Grupo, Grupo.id == Viaje.grupo_id).join(MiembroGrupo, MiembroGrupo.grupo_id == Grupo.id)
                          .where(MiembroGrupo.usuario_id == usuario.id, MiembroGrupo.pausado.is_(False), Viaje.abandonado.is_not(True))
                          .order_by(sa.func.lower(Grupo.nombre), Grupo.id)).all()
    visibles = [z for z in orden.TRIPS if z not in viajes_en_orden.zonas_ocultas(db, usuario.id)]   # an ordered trip only for who has the switch on
    if visibles:   # its clothes come from the prizes won by number of stamps, not from places passed
        ganadas |= set(db.scalars(sa.select(Premio.zona).where(Premio.usuario_id == usuario.id, Premio.zona.in_(visibles),
                                                               Premio.clave.in_(motor_premios.ROPA)).distinct()))
    ids = [z for z in (*datos_viaje.PAISES, *visibles) if z in ganadas or z == personal or z in de_grupo]
    viste = vestuario_web.de_zonas(db, usuario.id, ids) if ids else {}
    dibujadas = _dibujadas()   # never send a piece the package cannot draw (the page would skip it, but the data must be valid on its own)
    viste = {z: [c for c in cosas if c in dibujadas] for z, cosas in viste.items()}
    zonas = [{"id": z, "nombre": datos_viaje.cargar(z, idioma)["corto"], "viste": viste.get(z, [])} for z in ids]
    inicial = next((z for z in [personal, *de_grupo] if z in ids), ids[0] if ids else None)
    return zonas, inicial


def _dibujadas() -> set[str]:
    """The ids of the pieces `vestuario.js` of the package draws (an entry of its catalogue: `id: R(...)` or `id: MEJ(...)`)."""
    return set(re.findall(r"^\s{4}([a-z_]{3,16}): (?:R|MEJ)\(", _archivo("vestuario.js"), flags=re.M))


def _foto_version(db, uid: int) -> str:
    """Cheap photo version (no bytes): the timestamp of the last change, or empty."""
    v = db.scalar(sa.select(FotoPerfil.actualizada).where(FotoPerfil.usuario_id == uid))
    return v.isoformat() if v else ""


def _paquete(db, usuario, idioma: str) -> dict:
    """Everything but the photo: files, zones, watch and the hash (which covers the photo by its version, so the cheap path equals the full one)."""
    zonas, inicial = _zonas(db, usuario, idioma)
    reloj = usuario.id in tubo.con_reloj(db, [usuario.id])
    version = _foto_version(db, usuario.id)
    datos = {"reloj": reloj, "zonas": zonas, "zona_inicial": inicial}
    archivos = {n: _archivo(n) for n in ARCHIVOS}
    h = hashlib.sha256()
    for n in ARCHIVOS:
        h.update(archivos[n].encode())
        h.update(b"\0")
    h.update(json.dumps([version, datos], sort_keys=True, ensure_ascii=False).encode())
    return {"hash": h.hexdigest(), "archivos": archivos, "datos": datos, "foto_version": version}


@router.get("/api/app/monito")
def monito(request: Request, bajar: int = 0, usuario=Depends(actual), db=Depends(get_db)):
    if usuario is None:
        return JSONResponse({"error": "sesion"}, status_code=401, headers=_SIN_CACHE)
    p = _paquete(db, usuario, request.state.idioma)
    if not bajar:
        return JSONResponse({"hash": p["hash"]}, headers=_SIN_CACHE)
    foto = None
    fila = db.execute(sa.select(FotoPerfil.contenido, FotoPerfil.tipo).where(FotoPerfil.usuario_id == usuario.id)).first() if p["foto_version"] else None
    if fila is not None:
        foto = f"data:{fila.tipo};base64," + base64.b64encode(fila.contenido).decode()
    datos = {**p["datos"], "foto": foto}
    p["archivos"][DATOS] = "window.AHI_MONITO_DATA = " + json.dumps(datos, ensure_ascii=False) + ";\n"
    return JSONResponse({"hash": p["hash"], "archivos": p["archivos"], "foto": foto, "reloj": datos["reloj"],
                         "zonas": datos["zonas"], "zona_inicial": datos["zona_inicial"]}, headers=_SIN_CACHE)
