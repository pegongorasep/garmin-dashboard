"""/ajustes/zonas (y /a/<id>/ajustes/zonas para el coach): «Mis zonas». Con zonas de Garmin la página solo se lee; sin ellas la
persona elige cómo calcularlas (edad, reserva o ya las sabe) y se guardan en `perfil.zonas` de sus ajustes. Python hace toda la
cuenta (también la vista previa, `/ajustes/zonas/previa`); el JS de `estaticos/zonas.js` solo la pinta."""
import copy

from fastapi import APIRouter, Depends, Request
from fastapi.responses import JSONResponse, RedirectResponse
from sqlalchemy import select

from dashboard.ajustes import ConfigError, crudo_desde_respuestas, normalizar_config
from dashboard.fechas import lunes
from dashboard.metricas import zonas as mz

from .atleta import crudo_de, resolver, prefijo
from . import hora
from . import cambios
from .deps import actual, formulario, get_db, render
from .modelos import DatoGarmin

router = APIRouter()

FC_MAX_INVENTADA = 190   # la que el motor usa cuando la persona no tiene ajustes: no es de ella
PISOS = ("p1", "p2", "p3", "p4", "p5")
ZONAS = ("Z1", "Z2", "Z3", "Z4", "Z5")


def zonas_de_garmin(db, atleta) -> list | None:
    """Las zonas que mandó Garmin ([(zona, piso, techo)]) o None."""
    d = db.scalar(select(DatoGarmin).where(DatoGarmin.usuario_id == atleta.id, DatoGarmin.tipo == "zonas"))
    return mz.zonas_garmin(d.contenido) if d is not None else None


def de_fabrica(db, atleta) -> bool:
    d = db.scalar(select(DatoGarmin).where(DatoGarmin.usuario_id == atleta.id, DatoGarmin.tipo == "zonas"))
    return d is not None and mz.zonas_de_fabrica(d.contenido)


def _entero(v):
    """Entero de lo escrito, None si está vacío o no es un número entero."""
    try:
        return int(str(v).strip())
    except (TypeError, ValueError):
        return None


def datos_de_form(f) -> dict:
    """Lo escrito en el formulario con la forma de `mz.validar_zonas`: {metodo, edad, fc_max, fc_reposo, pisos}."""
    pisos = [_entero(f.get(p)) for p in PISOS]
    metodo = str(f.get("metodo", "")).strip()
    # Reserva y manual tienen cada una su campo de FC máxima (`fc_max` y `fc_max_m`): se lee el del método elegido
    return {"metodo": metodo, "edad": _entero(f.get("edad")), "fc_max": _entero(f.get("fc_max_m" if metodo == "manual" else "fc_max")),
            "fc_reposo": _entero(f.get("fc_reposo")), "pisos": pisos if all(p is not None for p in pisos) else None}


def valores_iniciales(crudo: dict | None) -> dict:
    """Lo que el formulario muestra al abrir: lo guardado (nada de la FC máxima inventada de fábrica)."""
    perfil = (crudo or {}).get("perfil") or {}
    z = mz.normalizar_zonas(perfil.get("zonas"), perfil.get("edad")) or {}
    fc_max = z.get("fc_max") or (perfil.get("fc_max") if perfil.get("fc_max") != FC_MAX_INVENTADA else None)
    pisos = z.get("pisos") or [None] * 5
    return {"metodo": z.get("metodo") or "edad", "edad": perfil.get("edad"), "fc_max": fc_max, "fc_max_m": fc_max,
            "fc_reposo": z.get("fc_reposo"), **dict(zip(PISOS, pisos))}


def errores_texto(datos: dict, t) -> dict:
    """{campo del formulario: texto} de lo que no sirve. Los errores de los pisos van al grupo (`pisos`)."""
    return {campo: t(f"zonas.err.{codigo}") for campo, codigo in mz.validar_zonas(datos).items()}


def tabla(zonas) -> list[dict]:
    return [{"zona": z, "piso": lo, "techo": hi} for z, lo, hi in zonas]


def previa(datos: dict, t) -> dict:
    """Lo que ve la persona mientras escribe: {errores, zonas, nota}. `nota` dice si el plan mostrará pulsaciones."""
    errores = errores_texto(datos, t)
    zonas = None if errores else mz.zonas_de_perfil(datos, datos.get("edad"))
    nota = t("zonas.nota_lpm_no" if datos.get("metodo") == "edad" else "zonas.nota_lpm_si") if zonas else ""
    return {"errores": errores, "zonas": tabla(zonas) if zonas else [], "nota": nota}


def crudo_con_zonas(atleta, crudo: dict | None, datos: dict, hoy) -> dict:
    """Los ajustes con `perfil.zonas` (y la edad o la FC máxima) puestos. Sin ajustes se crean como en `plan_nuevo`."""
    metodo = datos["metodo"]
    if crudo is None:
        nuevo = crudo_desde_respuestas(lunes(hoy).isoformat(), edad=datos["edad"] if metodo == "edad" else None,
                                       fc_max=datos["fc_max"] if metodo != "edad" else None)
        nuevo["perfil"]["sensor"] = atleta.sensor or "banda"
    else:
        nuevo = copy.deepcopy(crudo)
    perfil = nuevo.setdefault("perfil", {})
    zonas = {"metodo": metodo}
    if metodo == "edad":
        perfil["edad"] = datos["edad"]
    else:
        zonas["fc_max"] = perfil["fc_max"] = datos["fc_max"]
        if metodo == "reserva":
            zonas["fc_reposo"] = datos["fc_reposo"]
        else:
            zonas["pisos"] = list(datos["pisos"])
    perfil["zonas"] = zonas
    normalizar_config(nuevo)   # ConfigError si algo no cuadra: no se guarda nada
    return nuevo


def descripcion(despues: dict) -> str:
    z = (despues.get("perfil") or {}).get("zonas") or {}
    nombre = {"edad": "por edad", "reserva": "con reserva", "manual": "las que ya sabía"}[z["metodo"]]
    return f"Zonas: {nombre}"


def contexto(db, usuario, atleta, request, valores=None, errores=None, **extra) -> dict:
    from . import fc_perfil   # here: fc_perfil imports this module
    crudo = crudo_de(db, atleta)
    garmin = zonas_de_garmin(db, atleta)
    v = valores if valores is not None else valores_iniciales(crudo)
    guardadas = mz.normalizar_zonas(((crudo or {}).get("perfil") or {}).get("zonas"), ((crudo or {}).get("perfil") or {}).get("edad"))
    p = None
    if not garmin:
        p = previa(datos_de_form(v), request.state.t)
    return {"atleta": atleta, "pref": prefijo(usuario, atleta), "garmin": tabla(garmin) if garmin else None,
            "de_fabrica": bool(garmin) and de_fabrica(db, atleta), "guardadas": guardadas, "v": v, "errores": errores or {},
            "p": p, "pisos": PISOS, "zonas_nombres": ZONAS, "ok": request.query_params.get("ok"),
            "rangos": {"edad": mz.EDAD_RANGO, "fc_max": mz.FC_MAX_RANGO, "fc_reposo": mz.FC_REPOSO_RANGO},
            "fc_valores": fc_perfil.valores_de(crudo), "fc_errores": {}, "fc_rangos": fc_perfil.rangos(), **extra}


def pantalla(request, usuario, db, atleta_id, valores=None, errores=None, status=200, **extra):
    atleta, redir = resolver(db, usuario, atleta_id)
    if redir:
        return redir
    return render(request, "zonas.html", status=status, **contexto(db, usuario, atleta, request, valores, errores, **extra))


def guardar(request, form, usuario, db, atleta_id):
    atleta, redir = resolver(db, usuario, atleta_id)
    if redir:
        return redir
    pref = prefijo(usuario, atleta)
    if zonas_de_garmin(db, atleta):   # Garmin siempre gana: aquí no se cambia nada
        return RedirectResponse(f"{pref}/ajustes/zonas", 303)
    datos = datos_de_form(form)
    errores = errores_texto(datos, request.state.t)
    valores = {"metodo": datos["metodo"] if datos["metodo"] in mz.METODOS_ZONAS else "edad",
               **{k: str(form.get(k, "")).strip() for k in ("edad", "fc_max", "fc_max_m", "fc_reposo", *PISOS)}}
    if errores:
        return pantalla(request, usuario, db, atleta_id, valores, errores, status=400)
    crudo = crudo_de(db, atleta)
    try:
        nuevo = crudo_con_zonas(atleta, crudo, datos, hora.hoy_de(request.app.state.reloj, crudo or {}))
    except ConfigError as ex:
        return pantalla(request, usuario, db, atleta_id, valores, {}, status=400, error=str(ex))
    if crudo is not None and (crudo.get("perfil") or {}) == nuevo["perfil"]:
        return RedirectResponse(f"{pref}/ajustes/zonas?ok=sin", 303)
    era_nuevo = crudo is None
    cambios.aplicar_cambio(db, atleta, usuario, cambios.via_de(usuario, atleta), descripcion(nuevo), {"ajustes": nuevo})
    if era_nuevo and not atleta.sin_plan:   # no tenía ajustes: guardar zonas no le arma un plan (y menos el de ejemplo)
        atleta.sin_plan = True
        db.commit()
    return RedirectResponse(f"{pref}/ajustes/zonas?ok=1", 303)


def previa_json(request, usuario, db, atleta_id):
    atleta, redir = resolver(db, usuario, atleta_id)
    if redir:
        return redir
    q = request.query_params
    if zonas_de_garmin(db, atleta):
        return JSONResponse({"errores": {}, "zonas": [], "nota": ""}, headers={"Cache-Control": "no-store"})
    return JSONResponse(previa(datos_de_form(q), request.state.t), headers={"Cache-Control": "no-store"})


@router.get("/ajustes/zonas")
def zonas_get(request: Request, usuario=Depends(actual), db=Depends(get_db)):
    return pantalla(request, usuario, db, None)


@router.get("/a/{atleta_id}/ajustes/zonas")
def zonas_get_atleta(request: Request, atleta_id: int, usuario=Depends(actual), db=Depends(get_db)):
    return pantalla(request, usuario, db, atleta_id)


@router.get("/ajustes/zonas/previa")
def zonas_previa(request: Request, usuario=Depends(actual), db=Depends(get_db)):
    return previa_json(request, usuario, db, None)


@router.get("/a/{atleta_id}/ajustes/zonas/previa")
def zonas_previa_atleta(request: Request, atleta_id: int, usuario=Depends(actual), db=Depends(get_db)):
    return previa_json(request, usuario, db, atleta_id)


@router.post("/ajustes/zonas")
def zonas_post(request: Request, form=Depends(formulario), usuario=Depends(actual), db=Depends(get_db)):
    return guardar(request, form, usuario, db, None)


@router.post("/a/{atleta_id}/ajustes/zonas")
def zonas_post_atleta(request: Request, atleta_id: int, form=Depends(formulario), usuario=Depends(actual), db=Depends(get_db)):
    return guardar(request, form, usuario, db, atleta_id)

