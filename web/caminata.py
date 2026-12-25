"""Anotar caminata (S3): `/caminata/nueva`. Solo la propia persona (sin ruta `/a/<id>`).
Guarda una `ActividadManual` de tipo `caminar` con la validación de `manual.py`; el monito del viaje avanza solo con esos km."""
from datetime import date, timedelta

from fastapi import APIRouter, Depends, Request
from fastapi.responses import RedirectResponse
from sqlalchemy import select

from dashboard import unidades as unidades_mod

from .atleta import crudo_de
from . import avisos, hora, manual
from .deps import actual, formulario, get_db, render
from .modelos import ActividadManual, MiembroGrupo

router = APIRouter()
MAX_KM = 100
DIAS = ("hoy", "ayer", "otro")


def _entero(texto) -> int | None:
    """Entero >= 0 de un campo h o min; None si está vacío; ValueError si no vale."""
    t = str(texto or "").strip()
    if not t:
        return None
    if not t.isdigit() or len(t) > 4:
        raise ValueError(t)
    return int(t)


def _fecha(campos, hoy: date) -> str:
    dia = campos.get("dia")
    if dia == "hoy":
        return hoy.isoformat()
    if dia == "ayer":
        return (hoy - timedelta(days=1)).isoformat()
    return str(campos.get("fecha") or "").strip()


def validar(campos, hoy: date, unidades="km") -> tuple[dict | None, dict]:
    """(datos de ActividadManual, errores {campo: clave i18n}). Campos: dia, fecha, km, h, min."""
    errores: dict = {}
    km = str(campos.get("km") or "").strip()
    try:
        n = manual._num(km)
        if n is not None and unidades_mod.to_meters(n, unidades) > MAX_KM * 1000:
            errores["km"] = "web.caminata.err.mi_mucho" if unidades_mod.normalize(unidades) == "mi" else "web.caminata.err.km_mucho"
    except ValueError:
        pass   # lo dice manual.validar
    total = None
    try:
        h, m = _entero(campos.get("h")), _entero(campos.get("min"))
        if h is None and m is None:
            errores["tiempo"] = "web.manual.err.tiempo_falta"
        else:
            total = (h or 0) * 60 + (m or 0)
            if total == 0:
                errores["tiempo"] = "web.caminata.err.tiempo_cero"
            elif total > manual.MAX_DURACION_S // 60:
                errores["tiempo"] = "web.caminata.err.tiempo_mucho"
    except ValueError:
        errores["tiempo"] = "web.manual.err.tiempo"
    entrada = {"tipo": "caminar", "fecha": _fecha(campos, hoy), "distancia": km,
               "tiempo": f"{total // 60}:{total % 60:02d}:00" if total and "tiempo" not in errores else ""}
    datos, otros = manual.validar(entrada, hoy, unidades=unidades)
    for k, v in otros.items():
        if k == "distancia":
            errores.setdefault("km", v)
        elif k != "tiempo":
            errores.setdefault(k, v)
    return (None, errores) if errores else (datos, {})


def _pantalla(request, db, usuario, hoy, v, errores=None, status=200, pregunta=None, firma="", imposible=None, repetida=None):
    grupos = db.scalar(select(MiembroGrupo.id).where(MiembroGrupo.usuario_id == usuario.id, MiembroGrupo.pausado.is_(False)).limit(1))
    unidad = unidades_mod.normalize(usuario.unidades)
    return render(request, "caminata.html", status=status, atleta=usuario, pref="", unidad_dist=unidad, ejemplo="2" if unidad == "mi" else "3.2", v=v, errores=errores or {},
                  hoy=hoy.isoformat(), con_grupo=grupos is not None, pregunta=pregunta, firma=firma, imposible=imposible, repetida=repetida)


@router.get("/caminata/nueva")
def nueva(request: Request, usuario=Depends(actual), db=Depends(get_db)):
    if usuario is None:
        return RedirectResponse("/entrar", 303)
    hoy = hora.hoy_de(request.app.state.reloj, crudo_de(db, usuario))
    return _pantalla(request, db, usuario, hoy, {"dia": "hoy"})


@router.post("/caminata/nueva")
def guardar(request: Request, form=Depends(formulario), usuario=Depends(actual), db=Depends(get_db)):
    if usuario is None:
        return RedirectResponse("/entrar", 303)
    hoy = hora.hoy_de(request.app.state.reloj, crudo_de(db, usuario))
    campos = dict(form.items())
    if campos.get("dia") not in DIAS:
        campos["dia"] = "hoy"
    datos, errores = validar(campos, hoy, unidades_mod.normalize(usuario.unidades))
    if errores:
        return _pantalla(request, db, usuario, hoy, campos, errores, status=400)
    unidades = unidades_mod.normalize(usuario.unidades)
    alto = manual.imposible(datos, unidades)   # hard stop: cannot be confirmed
    if alto:
        return _pantalla(request, db, usuario, hoy, campos, status=400, imposible=alto)
    pregunta = manual.sospechosa(datos, unidades, manual.mayor_reciente_km(db, usuario.id, hoy))
    if pregunta and campos.get("confirmar") != manual.firma_confirmacion(datos):   # «¿Seguro?»: once, tied to these exact values
        return _pantalla(request, db, usuario, hoy, campos, pregunta=pregunta, firma=manual.firma_confirmacion(datos))
    firma = manual.firma_confirmacion(datos)
    if manual.repetida(db, usuario.id, datos) and campos.get("confirmar_igual") != firma:   # the same walk again today: ask once, never block
        return _pantalla(request, db, usuario, hoy, campos, repetida="hoy" if datos["fecha"] == hoy else "dia", firma=firma)
    fila = ActividadManual(usuario_id=usuario.id, **datos)
    db.add(fila)
    db.commit()
    avisos.avisar_actividad(db, request, usuario, [{"clave": f"m{fila.id}", "fecha": fila.fecha, "clase": "caminar", "km": fila.distancia_m / 1000}])
    return RedirectResponse("/#viaje", 303)
