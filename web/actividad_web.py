"""Formulario de actividad a mano (parte 2, E5): /actividad/nueva, /actividad/{id} y /actividad/{id}/borrar.
También bajo `/a/<id>` para el coach. `resolver` decide con `puede_editar` (404 si no hay acceso);
una actividad que no es de la persona también da 404. Todo POST lleva CSRF (`formulario`)."""
from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import JSONResponse, RedirectResponse, Response

from dashboard.metricas import carreras as mt_carreras
from datetime import date

import sqlalchemy as sa

from dashboard import unidades as unidades_mod

from .atleta import crudo_de, resolver, prefijo
from . import avisos, calculo, cambios, hora, manual, plan_vivo, salidas
from .deps import actual, doble, formulario, get_db, render
from .modelos import ActividadManual, ahora

PRINCIPALES = ("correr", "caminar", "crossfit", "gimnasio")
OTROS = tuple(k for k in manual.TIPOS if k not in PRINCIPALES)


def _tipos():
    return {k: v["unidad"] for k, v in manual.TIPOS.items()}


def opciones_de(db, atleta, hoy):
    """Función (fecha, minutos) -> [(id, nombre, minutos)] de las sesiones elegibles de la persona (la config y el plan que ve el motor)."""
    cfg = calculo.config_de(db, atleta)
    if cfg["sin_plan"]:
        return lambda fecha, minutos: []
    cfg = plan_vivo.con_pausas(cfg, hoy)
    plan = plan_vivo.plan_efectivo(calculo.plan_de(db, atleta), cfg, hoy)
    return lambda fecha, minutos: manual.opciones_sesion(plan, cfg, fecha, minutos)


def _fecha_minutos(valores):
    """(fecha, minutos) de lo que hay en el formulario; None en lo que no sirve."""
    try:
        fecha = date.fromisoformat(str(valores.get("fecha") or "").strip())
        s = manual._tiempo(valores.get("tiempo"))
    except ValueError:
        return None, None
    return fecha, (s / 60 if s else None)


def pantalla(request, db, usuario, atleta, valores, errores=None, fila=None, status=200, pregunta=None, firma="", imposible=None, repetida=None):
    fecha, minutos = _fecha_minutos(valores)
    opciones = opciones_de(db, atleta, hora.hoy_de(request.app.state.reloj, crudo_de(db, atleta)))(fecha, minutos) if fecha and minutos else []
    tipo = valores.get("tipo") or "correr"
    grupo = tipo if tipo in PRINCIPALES else "otra"
    return render(request, "actividad_form.html", status=status, atleta=atleta, pref=prefijo(usuario, atleta),
                  v=valores, errores=errores or {}, fila=fila, pregunta=pregunta, firma=firma, imposible=imposible, repetida=repetida, grupo=grupo, otro=tipo if tipo in OTROS else "otra",
                  principales=PRINCIPALES, otros=OTROS, unidades=_tipos(), opciones=opciones,
                  unidad_dist=unidades_mod.normalize(atleta.unidades), ritmo=manual.ritmo(fila, atleta.unidades) if fila else None,
                  unidad_ritmo=manual.unidad_ritmo(fila.tipo, atleta.unidades) if fila else "km")

def propia(db, atleta, actividad_id):
    fila = db.get(ActividadManual, actividad_id)
    if fila is None or fila.usuario_id != atleta.id:
        raise HTTPException(404)
    return fila

def ver(request, usuario, db, atleta_id, actividad_id=None):
    atleta, redir = resolver(db, usuario, atleta_id)
    if redir:
        return redir
    if actividad_id is not None:
        fila = propia(db, atleta, actividad_id)
        return pantalla(request, db, usuario, atleta, manual.valores_de(fila, unidades_mod.normalize(atleta.unidades)), fila=fila)
    hoy = hora.hoy_de(request.app.state.reloj, crudo_de(db, atleta))
    q = request.query_params
    ultimo = db.scalar(sa.select(ActividadManual.tipo).where(ActividadManual.usuario_id == atleta.id, ActividadManual.origen == "mano")
                       .order_by(ActividadManual.id.desc()).limit(1))   # the form opens on the type they logged last
    tipo = q.get("tipo") if q.get("tipo") in manual.TIPOS else (ultimo if ultimo in manual.TIPOS else "correr")
    fecha = q.get("fecha") or hoy.isoformat()
    return pantalla(request, db, usuario, atleta, {"tipo": tipo, "fecha": fecha})

def guardar(request, form, usuario, db, atleta_id, actividad_id=None):
    atleta, redir = resolver(db, usuario, atleta_id)
    if redir:
        return redir
    fila = propia(db, atleta, actividad_id) if actividad_id is not None else None
    campos = dict(form.items())
    if campos.get("tipo") == "otra":   # «Otra» abre la lista con los demás tipos
        campos["tipo"] = campos.get("otro") or "otra"
    hoy = hora.hoy_de(request.app.state.reloj, crudo_de(db, atleta))
    datos, errores = manual.validar(campos, hoy, opciones_de(db, atleta, hoy), unidades_mod.normalize(atleta.unidades))
    if errores:
        return pantalla(request, db, usuario, atleta, campos, errores, fila, status=400)
    unidades = unidades_mod.normalize(atleta.unidades)
    alto = manual.imposible(datos, unidades)   # hard stop: cannot be confirmed
    if alto:
        return pantalla(request, db, usuario, atleta, campos, fila=fila, status=400, imposible=alto)
    pregunta = manual.sospechosa(datos, unidades, manual.mayor_reciente_km(db, atleta.id, hoy))
    if pregunta and campos.get("confirmar") != manual.firma_confirmacion(datos):   # «¿Seguro?»: once, tied to these exact values
        return pantalla(request, db, usuario, atleta, campos, fila=fila, pregunta=pregunta, firma=manual.firma_confirmacion(datos))
    nueva = fila is None
    firma = manual.firma_confirmacion(datos)
    if nueva and manual.repetida(db, atleta.id, datos) and campos.get("confirmar_igual") != firma:   # the same activity again: ask once, never block
        return pantalla(request, db, usuario, atleta, campos, fila=fila, repetida="hoy" if datos["fecha"] == hoy else "dia", firma=firma)
    if nueva:
        fila = ActividadManual(usuario_id=atleta.id, **datos)
        db.add(fila)
    else:
        for k, v in datos.items():
            setattr(fila, k, v)
        fila.actualizada = ahora()
    db.commit()
    if not nueva:
        avisos.actividad_corregida(db, atleta, f"m{fila.id}", fila.tipo, (fila.distancia_m or 0) / 1000)
        avisos.revisar_viajes_y_premios(db, atleta, hoy)   # an edit can make a trip arrive
    if nueva and fila.tipo in ("correr", "caminar") and fila.distancia_m:
        avisos.avisar_actividad(db, request, atleta, [{"clave": f"m{fila.id}", "fecha": fila.fecha, "clase": fila.tipo, "km": fila.distancia_m / 1000}])
    return RedirectResponse(f"{prefijo(usuario, atleta)}/#hoy", 303)

def sesiones(request, usuario, db, atleta_id):
    """JSON con las sesiones que se pueden elegir para esa fecha y esos minutos (`?fecha=AAAA-MM-DD&minutos=27` o `&tiempo=27:00`)."""
    atleta, redir = resolver(db, usuario, atleta_id)
    if redir:
        return redir
    q = request.query_params
    try:
        fecha = date.fromisoformat(q.get("fecha") or "")
        minutos = float((q.get("minutos") or "").replace(",", "."))
    except ValueError:
        return JSONResponse({"sesiones": []})
    if minutos != minutos or not 0 < minutos <= manual.MAX_DURACION_S / 60:
        return JSONResponse({"sesiones": []})
    hoy = hora.hoy_de(request.app.state.reloj, crudo_de(db, atleta))
    return JSONResponse({"sesiones": [{"id": i, "nombre": n, "minutos": m} for i, n, m in opciones_de(db, atleta, hoy)(fecha, minutos)]},
                        headers={"Cache-Control": "no-store"})


def borrar(request, form, usuario, db, atleta_id, actividad_id):
    atleta, redir = resolver(db, usuario, atleta_id)
    if redir:
        return redir
    fila = propia(db, atleta, actividad_id)
    salidas.borrar_ruta(db, fila.id)
    clave = f"m{fila.id}"
    db.delete(fila)
    db.commit()
    avisos.actividad_corregida(db, atleta, clave)
    return RedirectResponse(f"{prefijo(usuario, atleta)}/#hoy", 303)


def carrera(request: Request, atleta_id: int | None = None, form=Depends(formulario), usuario=Depends(actual), db=Depends(get_db)):
    """Marcar o quitar a mano una corrida como carrera (`corrida.marcas_carrera`; lo manual gana a lo automático).
    Recibe `ref` (el identificador opaco que mandó el motor) y `valor` (`si` o `no`); la corrida debe ser de la persona."""
    atleta, redir = resolver(db, usuario, atleta_id)
    if redir:
        return redir
    crudo = crudo_de(db, atleta)
    if crudo is None or form.get("valor") not in ("si", "no"):
        raise HTTPException(404 if crudo is None else 400)
    cfg = calculo.config_de(db, atleta)
    datos = calculo.datos_de(db, atleta, crudo)
    corrida = next((a for a in [*datos["activities"], *(datos["historial"] or [])] if mt_carreras.ref_de(a) == form.get("ref")
                    and (a.get("activityType") or {}).get("typeKey") in cfg["run_types"]), None)
    if corrida is None:
        raise HTTPException(404)
    si = form["valor"] == "si"
    crudo.setdefault("corrida", {}).setdefault("marcas_carrera", {})[mt_carreras.inicio_de(corrida)] = si
    cambios.aplicar_cambio(db, atleta, usuario, cambios.via_de(usuario, atleta),
                           "Marcó una corrida como carrera" if si else "Quitó una corrida como carrera", {"ajustes": crudo})
    avisos.carrera_en_el_chat(db, atleta, float(corrida.get("distance") or 0) / 1000, float(corrida.get("duration") or 0), si)
    return Response(status_code=204)


router = APIRouter()
doble(router, "post", "/actividad/carrera", carrera)   # antes que `/actividad/{actividad_id}`, que si no la tomaría


def _nueva(request: Request, atleta_id: int | None = None, usuario=Depends(actual), db=Depends(get_db)):
    return ver(request, usuario, db, atleta_id)


def _nueva_post(request: Request, atleta_id: int | None = None, form=Depends(formulario), usuario=Depends(actual), db=Depends(get_db)):
    return guardar(request, form, usuario, db, atleta_id)


def _sesiones(request: Request, atleta_id: int | None = None, usuario=Depends(actual), db=Depends(get_db)):
    return sesiones(request, usuario, db, atleta_id)


def _editar(request: Request, actividad_id: int, atleta_id: int | None = None, usuario=Depends(actual), db=Depends(get_db)):
    return ver(request, usuario, db, atleta_id, actividad_id)


def _editar_post(request: Request, actividad_id: int, atleta_id: int | None = None, form=Depends(formulario), usuario=Depends(actual), db=Depends(get_db)):
    return guardar(request, form, usuario, db, atleta_id, actividad_id)


def _borrar(request: Request, actividad_id: int, atleta_id: int | None = None, form=Depends(formulario), usuario=Depends(actual), db=Depends(get_db)):
    return borrar(request, form, usuario, db, atleta_id, actividad_id)


for _base in ("", "/a/{atleta_id}"):   # la misma pantalla para la persona y, bajo /a/<id>, para su coach
    router.get(f"{_base}/actividad/sesiones")(_sesiones)   # antes de `/actividad/{actividad_id}`
    router.get(f"{_base}/actividad/nueva")(_nueva)
    router.post(f"{_base}/actividad/nueva")(_nueva_post)
    router.get(f"{_base}/actividad/{{actividad_id}}")(_editar)
    router.post(f"{_base}/actividad/{{actividad_id}}")(_editar_post)
    router.post(f"{_base}/actividad/{{actividad_id}}/borrar")(_borrar)
