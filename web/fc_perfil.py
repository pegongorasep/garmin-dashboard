"""Heart-rate profile of a person without Garmin zones: birth year, max HR and resting HR (all optional), stored in the
`perfil` of their ajustes (`anio_nacimiento`, `fc_max`, `fc_reposo`). Three entry points:
- `/fc/inicio`: the one-time question reached from the card in Entreno (`ui.avisos.pedir_pulso`, hidden for good by «Ahora no» through
  `/avisos/ocultar`); only the birth year is in sight, max and resting HR sit in a closed «¿Sabes tu pulso máximo?»;
- `POST /ajustes/zonas/fc` (and `/a/<id>/...`): the same fields in «Mis zonas»;
- `POST /ajustes/fc-max/aceptar|rechazar`: the one-time hint on Hoy (`ui.sugerir_fc_max`). Accepting stores the value as the typed
  max; declining stores `perfil.fc_max_rechazada` so that exact value is never asked again (a higher one may be).
Every write goes through `cambios.aplicar_cambio`."""
import copy
from datetime import date

from fastapi import APIRouter, Depends, Request
from fastapi.responses import RedirectResponse

from dashboard.ajustes import ConfigError, crudo_desde_respuestas, normalizar_config
from dashboard.fechas import lunes
from dashboard.metricas import zonas as mz

from . import cambios, hora, zonas_web
from .atleta import crudo_de, prefijo, resolver
from .deps import actual, formulario, get_db, render
from .onboarding import completo

router = APIRouter()

ANIO_MIN, ANIO_EDAD_MIN = 1920, 10   # birth year from 1920 up to (current year - 10)
FC_MAX_FABRICA = 190                 # the engine's own max when a person has none: never shown as theirs
CAMPOS = ("anio_nacimiento", "fc_max", "fc_reposo")


def rangos() -> dict:
    return {"anio_nacimiento": (ANIO_MIN, date.today().year - ANIO_EDAD_MIN), "fc_max": mz.FC_MAX_RANGO, "fc_reposo": mz.FC_REPOSO_RANGO}


def leer(form, t) -> tuple[dict, dict, dict]:
    """(escrito, datos, errores): lo escrito tal cual (para volver a pintar), los enteros ya validados (None = vacío) y
    {campo: texto} de lo que no sirve. Vacío = no lo dio."""
    escrito = {c: str(form.get(c, "")).strip() for c in CAMPOS}
    datos, errores = {}, {}
    for campo, (lo, hi) in rangos().items():
        crudo = escrito[campo]
        if not crudo:
            datos[campo] = None
            continue
        try:
            n = int(crudo)
        except ValueError:
            n = None
        if n is None or not lo <= n <= hi:
            errores[campo] = t(f"fc.err.{campo}", lo=lo, hi=hi)
        else:
            datos[campo] = n
    if not errores and datos["fc_max"] and datos["fc_reposo"] and datos["fc_reposo"] >= datos["fc_max"]:
        errores["fc_reposo"] = t("fc.err.reposo_max")
    return escrito, datos, errores


def valores_de(crudo: dict | None) -> dict:
    """Lo guardado, para el formulario (la FC máxima de fábrica no es de la persona)."""
    perfil = (crudo or {}).get("perfil") or {}
    fc_max = perfil.get("fc_max")
    return {"anio_nacimiento": perfil.get("anio_nacimiento"), "fc_max": None if fc_max == FC_MAX_FABRICA else fc_max,
            "fc_reposo": perfil.get("fc_reposo")}


def crudo_con(atleta, crudo: dict | None, datos: dict, hoy, reemplazar: bool) -> dict:
    """Los ajustes con el perfil de FC puesto. `reemplazar`: lo vacío borra lo guardado (Mis zonas); si no, lo vacío se deja como estaba
    (primer inicio). Sin ajustes se crean como en `zonas_web` (la persona queda sin plan). Trona con ConfigError si algo no cuadra."""
    nuevo = copy.deepcopy(crudo) if crudo is not None else crudo_desde_respuestas(lunes(hoy).isoformat(), fc_max=FC_MAX_FABRICA)
    if crudo is None:
        nuevo["perfil"]["sensor"] = atleta.sensor or "banda"
    perfil = nuevo.setdefault("perfil", {})
    for campo in CAMPOS:
        if datos[campo] is not None:
            perfil[campo] = datos[campo]
        elif reemplazar:
            perfil.pop(campo, None)
    # a typed zones method keeps its own copy of max and resting: keep them in step
    z = perfil.get("zonas")
    if isinstance(z, dict) and z.get("metodo") in ("reserva", "manual") and datos["fc_max"] is not None:
        z["fc_max"] = datos["fc_max"]
        if z["metodo"] == "reserva" and datos["fc_reposo"] is not None:
            z["fc_reposo"] = datos["fc_reposo"]
    if perfil.get("fc_max") is None and perfil.get("edad") is None and perfil.get("anio_nacimiento") is None:
        perfil["fc_max"] = FC_MAX_FABRICA   # the engine needs one of them; this is its own default, not the person's
    normalizar_config(nuevo)
    return nuevo


def guardar_datos(db, usuario, atleta, request, datos: dict, reemplazar: bool, descripcion: str) -> bool:
    """Escribe el perfil de FC. False si no cambió nada. Trona con ConfigError."""
    crudo = crudo_de(db, atleta)
    nuevo = crudo_con(atleta, crudo, datos, hora.hoy_de(request.app.state.reloj, crudo or {}), reemplazar)
    if crudo is not None and crudo.get("perfil") == nuevo["perfil"]:
        return False
    era_nuevo = crudo is None
    cambios.aplicar_cambio(db, atleta, usuario, cambios.via_de(usuario, atleta), descripcion, {"ajustes": nuevo})
    if era_nuevo and not atleta.sin_plan:   # no tenía ajustes: guardar esto no le arma un plan
        atleta.sin_plan = True
        db.commit()
    return True


def _hay(datos: dict) -> bool:
    return any(v is not None for v in datos.values())


# ---- the question (from Entreno) ----

def _destino(form_or_query) -> str:
    """Where to go on leaving the question: back to the app when it came from Entreno, else the install step."""
    return "/" if form_or_query.get("desde") == "entreno" else "/instalar?siguiente=/"


def pantalla_inicio(request, usuario, db, desde, v, errores, status=200, error=None):
    """The question page. The resting HR is not asked when the watch already brought it (Garmin zones)."""
    return render(request, "fc_inicio.html", status=status, v=v, errores=errores, error=error, rangos=rangos(), desde=desde,
                  con_reposo=not zonas_web.zonas_de_garmin(db, usuario))


@router.get("/fc/inicio")
def inicio_get(request: Request, usuario=Depends(actual), db=Depends(get_db)):
    if usuario is None:
        return RedirectResponse("/entrar", 303)
    if not completo(db, usuario):
        return RedirectResponse("/perfil", 303)
    return pantalla_inicio(request, usuario, db, request.query_params.get("desde", ""), valores_de(crudo_de(db, usuario)), {})


@router.post("/fc/inicio")
def inicio_post(request: Request, form=Depends(formulario), usuario=Depends(actual), db=Depends(get_db)):
    if usuario is None:
        return RedirectResponse("/entrar", 303)
    destino = _destino(form)
    desde = "entreno" if destino == "/" else ""
    if form.get("saltar"):
        return RedirectResponse(destino, 303)
    escrito, datos, errores = leer(form, request.state.t)
    if not errores and _hay(datos):
        try:
            guardar_datos(db, usuario, usuario, request, datos, False, "Perfil de frecuencia cardiaca")
        except ConfigError as ex:
            return pantalla_inicio(request, usuario, db, desde, escrito, {}, 400, str(ex))
    if errores:
        return pantalla_inicio(request, usuario, db, desde, escrito, errores, 400)
    return RedirectResponse(destino, 303)


# ---- Mis zonas ----

def guardar_zonas(request, form, usuario, db, atleta_id):
    atleta, redir = resolver(db, usuario, atleta_id)
    if redir:
        return redir
    pref = prefijo(usuario, atleta)
    if zonas_web.zonas_de_garmin(db, atleta):   # Garmin always wins: nothing to change here
        return RedirectResponse(f"{pref}/ajustes/zonas", 303)
    escrito, datos, errores = leer(form, request.state.t)
    if not errores:
        try:
            cambio = guardar_datos(db, usuario, atleta, request, datos, True, "Perfil de frecuencia cardiaca")
            return RedirectResponse(f"{pref}/ajustes/zonas?ok={'1' if cambio else 'sin'}", 303)
        except ConfigError as ex:
            return zonas_web.pantalla(request, usuario, db, atleta_id, status=400, error=str(ex), fc_valores=escrito, fc_errores={})
    return zonas_web.pantalla(request, usuario, db, atleta_id, status=400, fc_valores=escrito, fc_errores=errores)


@router.post("/ajustes/zonas/fc")
def zonas_fc_post(request: Request, form=Depends(formulario), usuario=Depends(actual), db=Depends(get_db)):
    return guardar_zonas(request, form, usuario, db, None)


@router.post("/a/{atleta_id}/ajustes/zonas/fc")
def zonas_fc_post_atleta(request: Request, atleta_id: int, form=Depends(formulario), usuario=Depends(actual), db=Depends(get_db)):
    return guardar_zonas(request, form, usuario, db, atleta_id)


# ---- the hint on Hoy ----

def responder(request, form, usuario, db, atleta_id, aceptar: bool):
    """Guarda la FC máxima sugerida (aceptar) o el valor rechazado. Siempre 303 a Hoy; un valor fuera de rango no guarda nada."""
    atleta, redir = resolver(db, usuario, atleta_id)
    if redir:
        return redir
    destino = prefijo(usuario, atleta) or "/"
    try:
        valor = int(str(form.get("valor", "")).strip())
    except ValueError:
        return RedirectResponse(destino, 303)
    if not mz.FC_MAX_RANGO[0] <= valor <= mz.FC_MAX_RANGO[1]:
        return RedirectResponse(destino, 303)
    crudo = crudo_de(db, atleta)
    if aceptar:
        datos = {"anio_nacimiento": None, "fc_max": valor, "fc_reposo": None}
        guardar_datos(db, usuario, atleta, request, datos, False, "FC máxima de una corrida")
    else:
        nuevo = crudo_con(atleta, crudo, {c: None for c in CAMPOS}, hora.hoy_de(request.app.state.reloj, crudo or {}), False)
        nuevo["perfil"]["fc_max_rechazada"] = valor
        if crudo is None or crudo.get("perfil") != nuevo["perfil"]:
            cambios.aplicar_cambio(db, atleta, usuario, cambios.via_de(usuario, atleta), "FC máxima sugerida: no", {"ajustes": nuevo})
            if crudo is None and not atleta.sin_plan:
                atleta.sin_plan = True
                db.commit()
    return RedirectResponse(destino, 303)


@router.post("/ajustes/fc-max/aceptar")
def aceptar(request: Request, form=Depends(formulario), usuario=Depends(actual), db=Depends(get_db)):
    return responder(request, form, usuario, db, None, True)


@router.post("/ajustes/fc-max/rechazar")
def rechazar(request: Request, form=Depends(formulario), usuario=Depends(actual), db=Depends(get_db)):
    return responder(request, form, usuario, db, None, False)


@router.post("/a/{atleta_id}/ajustes/fc-max/aceptar")
def aceptar_atleta(request: Request, atleta_id: int, form=Depends(formulario), usuario=Depends(actual), db=Depends(get_db)):
    return responder(request, form, usuario, db, atleta_id, True)


@router.post("/a/{atleta_id}/ajustes/fc-max/rechazar")
def rechazar_atleta(request: Request, atleta_id: int, form=Depends(formulario), usuario=Depends(actual), db=Depends(get_db)):
    return responder(request, form, usuario, db, atleta_id, False)
