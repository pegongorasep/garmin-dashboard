"""Tu viaje (V2): `GET /api/viaje` y `POST /api/viaje/elegir`. Solo la propia persona: no hay ruta `/a/<id>/...` (ni el coach ni el grupo
lo ven). La respuesta sale de una lista blanca de claves y nunca trae fechas, actividades ni ids; Python decide estado y textos."""
import math
from datetime import date, timedelta

from fastapi import APIRouter, Depends, Request
from fastapi.responses import JSONResponse
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

import viaje as datos_viaje
from dashboard import i18n
from dashboard import viaje as v

from . import ajustes_web, viaje_estado, viaje_km
from .deps import actual, formulario, get_db
from .modelos import Sello, Usuario

router = APIRouter()

SEMANAS_META = 6   # la ruta recomendada es la que tomaría cerca de 6 semanas
_SIN_CACHE = {"Cache-Control": "no-store"}


def _t(request: Request, clave: str, **vars) -> str:
    return i18n.t(clave, request.state.idioma, **vars)


def _num(x: float) -> str:
    """Km para un texto: sin decimales si es entero."""
    return str(int(x)) if float(x).is_integer() else f"{x:.1f}"


def _duracion(request: Request, km: float, ritmo: float) -> str:
    """«unas 6 semanas»: cuánto tomaría `km` al ritmo semanal de la persona. Vacío sin ritmo (la ranura se reserva en el JS)."""
    if ritmo <= 0:
        return ""
    s = km / ritmo
    if s < 1.5:
        return _t(request, "viaje.dur_1")
    if s < 7:
        return _t(request, "viaje.dur_semanas", n=round(s))
    return _t(request, "viaje.dur_meses", n=max(2, round(s / 4.3)))


def _parada(p: dict) -> dict:
    return {"nombre": p["nombre"], "lon": p["lon"], "lat": p["lat"], "km": p["km"], "dibujo": p["dibujo"]}


def _ruta(r: dict) -> dict:
    return {"id": r["id"], "nombre": r["nombre"], "km": r["km"], "dato": r["dato"], "dibujo": r["paradas"][-1]["dibujo"],
            "paradas": [_parada(p) for p in r["paradas"]]}


def _mapa(pais: dict) -> dict:
    return {"inicio": dict(pais["inicio"]), "costa": pais["costa"], "agua": pais["agua"], "isla": pais["isla"],
            "deco": pais["deco"], "mar": pais["mar"]}


def armar(db: Session, request: Request, usuario: Usuario, pais_id: str | None = None) -> dict:
    """El estado de «Tu viaje» de esta persona (revisa la llegada primero). Es lo único que sale por la API."""
    hoy = ajustes_web.hoy_de(request.app.state.reloj, ajustes_web.crudo_de(db, usuario))
    viaje_estado.revisar(db, usuario, hoy)
    viaje = viaje_estado.viaje_de(db, usuario)
    pais_id = viaje.pais if viaje is not None else (pais_id if pais_id in datos_viaje.PAISES else datos_viaje.PAISES[0])
    pais = datos_viaje.cargar(pais_id)
    rutas = pais["rutas"]
    ritmo = v.ritmo_semanal(viaje_km.de_persona(db, usuario.id, hoy - timedelta(days=27)), hoy)
    hechas = set(db.scalars(select(Sello.ruta).where(Sello.usuario_id == usuario.id, Sello.pais == pais_id, Sello.clave == "p")))
    guardado = viaje_estado.km_por_ruta(db, usuario, viaje, rutas) if viaje is not None else {}
    pendientes = [r for r in rutas if r["id"] not in hechas] or rutas
    recomendada = v.recomendada(pendientes, ritmo, SEMANAS_META)

    en_curso = viaje.ruta if viaje is not None else None
    terminada = viaje_estado.ultima_ruta(db, viaje) if viaje is not None and en_curso is None else None
    estado = "sin_empezar" if viaje is None else "en_camino" if en_curso else "llego"
    ruta = datos_viaje.ruta_de(pais_id, en_curso or terminada) if viaje is not None else None
    km = (guardado.get(en_curso, 0.0) if en_curso else ruta["km"] if ruta else 0.0)
    sobrante = viaje_estado.sobrante(db, usuario) if estado == "llego" else 0.0
    av = v.avance(ruta, km) if ruta else None

    siguiente = parada = None
    textos = {"resumen": "", "siguiente": "", "ritmo": "", "mapa_alt": "", "llego_t": "", "llego_x": ""}
    if ruta and av:
        parada = av["actual"]["nombre"] if av["actual"] else None
        if av["siguiente"]:
            siguiente = {"nombre": av["siguiente"]["nombre"], "km": av["siguiente"]["km"], "faltan": round(av["siguiente"]["km"] - km, 1)}
        textos["resumen"] = _t(request, "viaje.resumen", km=_num(av["km"]), total=_num(ruta["km"]))
        if estado == "en_camino":
            if siguiente:
                textos["siguiente"] = _t(request, "viaje.faltan_para", km=_num(max(1, math.ceil(siguiente["faltan"]))), lugar=siguiente["nombre"])
            dur = _duracion(request, av["faltan"], ritmo)
            textos["ritmo"] = _t(request, "viaje.ritmo", dur=dur) if dur else ""
            textos["mapa_alt"] = _t(request, "viaje.mapa_alt_camino", pais=pais["nombre"], inicio=pais["inicio"]["nombre"], ruta=ruta["nombre"],
                                    km=_num(av["km"]), total=_num(ruta["km"]))
        else:
            textos["llego_t"] = _t(request, "viaje.llegaste", ruta=ruta["nombre"])
            textos["llego_x"] = ruta["dato"]
            textos["mapa_alt"] = _t(request, "viaje.mapa_alt_llego", pais=pais["nombre"], ruta=ruta["nombre"])
    else:
        textos["mapa_alt"] = _t(request, "viaje.mapa_alt_vacio", pais=pais["nombre"])
    if estado == "llego":
        textos["ritmo"] = _t(request, "viaje.sobrante", km=_num(sobrante)) if sobrante >= 0.1 else _t(request, "viaje.sin_sobrante")
    if estado == "sin_empezar":
        textos["ritmo"] = _t(request, "viaje.empezar_x")

    filas = []
    for r in rutas:
        gk = guardado.get(r["id"], 0.0)
        dur = _duracion(request, r["km"], ritmo)
        filas.append({**_ruta(r), "avance_km": round(min(gk, r["km"]), 1), "pct": round(min(100.0, gk / r["km"] * 100), 1),
                      "hecha": r["id"] in hechas, "recomendada": r["id"] == recomendada and r["id"] not in hechas,
                      "en_curso": r["id"] == en_curso,
                      "detalle": _t(request, "viaje.fila", km=_num(r["km"]), dur=dur) if dur else _t(request, "viaje.fila_sin_ritmo", km=_num(r["km"]))})
    return {"estado": estado, "pais": {"id": pais_id, "nombre": pais["nombre"], "corto": pais["corto"]},
            "paises": [{"id": p, "corto": datos_viaje.cargar(p)["corto"]} for p in datos_viaje.PAISES],
            "mapa": _mapa(pais), "ruta": _ruta(ruta) if ruta else None,
            "km": av["km"] if av else 0.0, "pct": av["pct"] if av else 0.0, "faltan": av["faltan"] if av else 0.0, "sobrante": sobrante,
            "parada": parada, "siguiente": siguiente, "textos": textos, "rutas": filas, "recomendada": recomendada}


@router.get("/api/viaje")
def ver(request: Request, usuario=Depends(actual), db=Depends(get_db)):
    if usuario is None:
        return JSONResponse({"error": "Entra primero."}, status_code=401, headers=_SIN_CACHE)
    return JSONResponse(armar(db, request, usuario), headers=_SIN_CACHE)


@router.post("/api/viaje/elegir")
def elegir(request: Request, form=Depends(formulario), usuario=Depends(actual), db=Depends(get_db)):
    """Empieza el viaje o cambia (o elige la siguiente) ruta. Lo hecho en la ruta anterior se guarda. 400 si el país o la ruta no existen."""
    if usuario is None:
        return JSONResponse({"error": "Entra primero."}, status_code=401, headers=_SIN_CACHE)
    pais, ruta = str(form.get("pais") or ""), str(form.get("ruta") or "")
    viaje = viaje_estado.viaje_de(db, usuario)
    if pais not in datos_viaje.PAISES or (viaje is not None and viaje.pais != pais) or datos_viaje.ruta_de(pais, ruta) is None:
        return JSONResponse({"error": "ruta"}, status_code=400, headers=_SIN_CACHE)
    hoy: date = ajustes_web.hoy_de(request.app.state.reloj, ajustes_web.crudo_de(db, usuario))
    try:
        if viaje is None:
            try:
                viaje_estado.empezar(db, usuario, pais, ruta, hoy)
            except IntegrityError:   # otra pestaña lo empezó al mismo tiempo: se trata como un cambio de ruta
                db.rollback()
                viaje_estado.elegir(db, usuario, ruta, hoy)
        else:
            viaje_estado.elegir(db, usuario, ruta, hoy)
    except ValueError:
        return JSONResponse({"error": "ruta"}, status_code=400, headers=_SIN_CACHE)
    return JSONResponse(armar(db, request, usuario), headers=_SIN_CACHE)
