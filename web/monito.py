"""«Mi monito» (docs/PLAN_VESTUARIO.md, sección 6; docs/PLAN_BAILES.md B4): `GET /api/monito?zona=<id>`. Solo la propia persona: no hay ruta `/a/<id>/...` (ni el coach ni el grupo
lo ven). Lista blanca de claves (cada cosa trae su `ranura`, para poner/quitar): foto y reloj (la cara y el reloj del monito propio, como en `/api/viaje`), zona, titulo, zonas [{id, nombre}], viste, cuenta, completo, lleva y cosas [{id, nombre, lugar, estado, dato, fecha?, mejora_de?,
gana?, falta?}] en el orden de la ruta; nunca ids de lugar ni fechas fuera de las cosas ya ganadas. Premios de la zona (B4): bailes [{nivel 1..3, nombre, estado
candado|elegido|libre, falta? (solo el siguiente por ganar)}], baile (el nivel elegido o, sin elección, el más alto ganado; nulo si ninguno) y mascota
(solo si se ganó: {opciones [{id, nombre}], elegida id|nulo}). Python decide estado, fechas y textos; el JS solo pinta.
El baile elegido vive en `VestuarioPuesto` (ranura «baile», cosa «baileN»): el vestuario ignora toda ranura que no es del catálogo (`motor.puesto`)."""
import logging

import sqlalchemy as sa
from fastapi import APIRouter, Depends, Request
from fastapi.responses import JSONResponse

import viaje as datos_viaje
from viaje import orden as viajes_orden
from dashboard import i18n
from dashboard import premios as motor_premios
from dashboard import vestuario as motor

from .atleta import crudo_de
from . import hora
from . import perfil, tubo, viaje_estado, viajes_en_orden
from . import premios as premios_web
from . import vestuario as vestuario_web
from .deps import actual, formulario, get_db
from .modelos import PasoLugar, Premio, VestuarioPuesto, ahora
from .viaje import _SIN_CACHE, _fecha, _num

router = APIRouter()
log = logging.getLogger(__name__)
RANURA_BAILE = premios_web.RANURA_BAILE   # ranura de `VestuarioPuesto` donde se guarda el baile elegido (cosa = «baile1».."baile3")


def _t(request: Request, clave: str, **vars) -> str:
    with i18n.usar_unidad(getattr(request.state, "unidad", None)):   # km texts: the viewer's unit
        return i18n.t(clave, request.state.idioma, **vars)


def _lleva(request: Request, nombres: list[str]) -> str:
    """«Tu monito lleva jipi, guayabera y huaraches» (accesible), o que todavía no lleva nada."""
    if not nombres:
        return _t(request, "monito.lleva_nada")
    junto = nombres[0] if len(nombres) == 1 else ", ".join(nombres[:-1]) + _t(request, "monito.y") + nombres[-1]
    return _t(request, "monito.lleva", cosas=junto)


def _revisar_premios(db, usuario_id: int, hoy) -> None:
    """First receipts and silent revision for people who never had one (one query when done); opening never recounts. Never breaks the screen."""
    try:
        premios_web.estrenar(db, [usuario_id], hoy)
    except Exception:   # noqa: BLE001 - prizes never break Mi monito
        log.exception("monito: revisión de premios de %s", usuario_id)
        db.rollback()


def _baile_elegido(db, usuario_id: int, zona: str) -> int | None:
    """The level chosen in the zone (1..3) or None."""
    cosa = db.scalar(sa.select(VestuarioPuesto.cosa).where(VestuarioPuesto.usuario_id == usuario_id, VestuarioPuesto.zona == zona, VestuarioPuesto.ranura == RANURA_BAILE))
    return int(cosa[-1]) if cosa in ("baile1", "baile2", "baile3") else None


def _premios(request: Request, db, usuario, zona: str, nombre_zona: str) -> dict:
    """bailes, baile and (when won) mascota of `zona`."""
    ganados = premios_web.ganados_de(db, usuario.id, zona)
    nivel_ganado = [n for n in (1, 2, 3) if f"baile{n}" in ganados]
    elegido = _baile_elegido(db, usuario.id, zona)
    baile = elegido if elegido in nivel_ganado else (nivel_ganado[-1] if nivel_ganado else None)
    puntos_pide = motor_premios.puntos_para(zona)
    ordenado = zona in viajes_orden.TRIPS   # an ordered trip: a point is a stage (its stamp), in any order
    region = datos_viaje.cargar(zona)["tipo"] == "region"   # what a point is: a route finished (region) or a place (camino)
    puntos = None   # read once, only when something is locked
    falta = None
    bailes = []
    for n in (1, 2, 3):
        x = {"nivel": n, "nombre": _t(request, f"monito.baile.{zona}", n=n), "estado": "candado" if n not in nivel_ganado else "elegido" if n == baile else "libre"}
        if n not in nivel_ganado and falta is None:   # only the next one to win says how far it is
            puntos = premios_web.puntos_de(db, usuario.id, zona) if puntos is None else puntos
            quedan = max(1, puntos_pide[f"baile{n}"] - puntos)
            clave = ("monito.falta_etapa" if ordenado else "monito.falta_ruta" if region else "monito.falta_lugar") + ("" if quedan == 1 else "s")
            falta = x["falta"] = _t(request, clave, n=quedan, zona=nombre_zona)
        bailes.append(x)
    out = {"bailes": bailes, "baile": baile}
    if "mascota" in ganados:
        out["mascota"] = {"opciones": [{"id": m, "nombre": _t(request, f"monito.mascota.{m}")} for m in motor_premios.MASCOTAS[zona]], "elegida": ganados["mascota"].eleccion}
    return out


def armar(db, request: Request, usuario, zona: str | None) -> dict:
    """Lo que pinta «Mi monito» de esta persona en `zona` (una rara cae a la primera zona con cosas). Consultas acotadas (lo ganado, lo elegido, lo de Hoy para `falta`, la foto y el reloj): ninguna por cosa."""
    idioma = request.state.idioma
    hoy = hora.hoy_de(request.app.state.reloj, crudo_de(db, usuario))
    _revisar_premios(db, usuario.id, hoy)
    en_viaje = viaje_estado.para_hoy(db, usuario, hoy, set(), False, idioma) or {}   # la zona del viaje en curso y lo que falta para el siguiente lugar
    filas = db.execute(sa.select(PasoLugar.pais, PasoLugar.lugar, sa.func.min(PasoLugar.fecha)).where(
        PasoLugar.usuario_id == usuario.id).group_by(PasoLugar.pais, PasoLugar.lugar)).all()   # todo lo cruzado, de todas las zonas
    por: dict[str, list] = {}
    for pais, lugar, fecha in filas:
        por.setdefault(pais, []).append((lugar, fecha))
    ganadas = {z: motor.coleccion(z, por[z]) for z in datos_viaje.PAISES if z in por}
    visibles = [z for z in viajes_orden.TRIPS if z not in viajes_en_orden.zonas_ocultas(db, usuario.id)]   # an ordered trip only for who has the switch on
    ganadas.update({z: vestuario_web.coleccion_de(db, usuario.id, z) for z in visibles})
    del_viaje = en_viaje.get("zona") if en_viaje.get("estado") in ("en_camino", "llego") else None
    zonas = [z for z in (*datos_viaje.PAISES, *visibles) if ganadas.get(z) or z == del_viaje]
    zona = zona if zona in zonas else (zonas[0] if zonas else None)
    cara = {"foto": perfil.urls_foto(db, [usuario.id]).get(usuario.id), "reloj": usuario.id in tubo.con_reloj(db, [usuario.id])}
    chips = [{"id": z, "nombre": datos_viaje.cargar(z, idioma)["corto"]} for z in zonas]
    if zona is None:
        return {"zona": None, "zonas": [], "cosas": [], "viste": [], "cuenta": "", "completo": False, "lleva": _lleva(request, []), **cara}
    cat, pais = datos_viaje.vestuario(zona), datos_viaje.cargar(zona, idioma)
    lugares = {p["id"]: p["nombre"] for r in pais["rutas"] + pais["grupo"] for p in r["paradas"]}
    ganada = {c["cosa"]: c for c in ganadas.get(zona, [])}
    viste = motor.puesto(list(ganadas.get(zona, [])), vestuario_web.elecciones_de(db, [usuario.id], [zona]).get((usuario.id, zona)))
    nombre = {c: i18n.t(f"viaje.cosa.{c}", idioma) for c in cat["cosas"]}
    falta = en_viaje.get("falta") if en_viaje.get("estado") == "en_camino" and del_viaje == zona else None
    cosas = []
    for cosa, c in sorted(cat["cosas"].items(), key=lambda kv: kv[1]["orden"]):
        lugar = lugares.get(c["lugar"], "")
        sellos = motor_premios.puntos_para(zona).get(c["lugar"]) if zona in viajes_orden.TRIPS else None   # by number of stamps: no place
        x = {"id": cosa, "nombre": nombre[cosa], "ranura": c["ranura"], "lugar": lugar,
             "estado": "candado" if cosa not in ganada else "puesta" if cosa in viste else "guardada",
             "dato": cat["lugares"][c["lugar"]]["dato_en" if idioma == "en" else "dato"]}
        if cosa in ganada:
            if ganada[cosa]["fecha"] is not None:
                x["fecha"] = _fecha(request, ganada[cosa]["fecha"])
        else:
            x["gana"] = _t(request, "monito.gana_sellos", n=sellos) if sellos else _t(request, "monito.gana", lugar=lugar)
            if falta and falta["lugar"] == lugar and not any("falta" in y for y in cosas):   # solo el siguiente lugar de la ruta en curso
                x["falta"] = _t(request, "monito.falta", km=_num(falta["km"]))
        en_ranura = [o for o in viste if o != cosa and cat["cosas"][o]["ranura"] == c["ranura"]]
        if x["estado"] == "guardada" and en_ranura and c["sobre"] is None:   # putting it on takes the other one off: say which
            x["sustituye"] = _t(request, "monito.sustituye", cosa=nombre[en_ranura[0]])
        if c["sobre"] is not None:
            x["mejora_de"] = _t(request, "monito.mejora_de", cosa=nombre[c["sobre"]].lower())
        cosas.append(x)
    return {"zona": zona, "titulo": pais["nombre"], "zonas": chips, "viste": viste,
            "cuenta": _t(request, "monito.cuenta", n=len(ganada), m=len(cat["cosas"])), "completo": len(ganada) == len(cat["cosas"]),
            "lleva": _lleva(request, [nombre[c].lower() for c in viste]), "cosas": cosas, **_premios(request, db, usuario, zona, pais["corto"]), **cara}


@router.get("/api/monito")
def ver(request: Request, zona: str | None = None, usuario=Depends(actual), db=Depends(get_db)):
    if usuario is None:
        return JSONResponse({"error": "Entra primero."}, status_code=401, headers=_SIN_CACHE)
    return JSONResponse(armar(db, request, usuario, zona), headers=_SIN_CACHE)


@router.post("/api/monito/poner")
def poner(request: Request, form=Depends(formulario), usuario=Depends(actual), db=Depends(get_db)):
    """Pone o quita una cosa de la ranura `ranura` de `zona` (`cosa` vacía = dejar la ranura sin nada). Solo la propia persona. 400 si la zona o la ranura no existen,
    la cosa no se ganó, no es de esa ranura o es una mejora (las mejoras siguen a su base). Guarda la elección con la cosa más nueva de esa ranura (`ultima`) y
    devuelve lo mismo que `GET /api/monito` de esa zona."""
    if usuario is None:
        return JSONResponse({"error": "Entra primero."}, status_code=401, headers=_SIN_CACHE)
    zona, ranura, cosa = str(form.get("zona") or ""), str(form.get("ranura") or ""), str(form.get("cosa") or "") or None
    malo = JSONResponse({"error": "cosa"}, status_code=400, headers=_SIN_CACHE)
    if zona not in premios_web.zonas() or ranura not in {c["ranura"] for c in datos_viaje.vestuario(zona)["cosas"].values()}:
        return malo
    ganadas = vestuario_web.coleccion_de(db, usuario.id, zona)
    ultima = motor.ultima_de(ganadas).get(ranura)
    if ultima is None or (cosa is not None and not any(c["cosa"] == cosa and c["ranura"] == ranura and c["sobre"] is None for c in ganadas)):
        return malo
    fila = db.scalar(sa.select(VestuarioPuesto).where(VestuarioPuesto.usuario_id == usuario.id, VestuarioPuesto.zona == zona, VestuarioPuesto.ranura == ranura))
    if fila is None:
        db.add(VestuarioPuesto(usuario_id=usuario.id, zona=zona, ranura=ranura, cosa=cosa, ultima=ultima))
    else:
        fila.cosa, fila.ultima, fila.actualizado = cosa, ultima, ahora()
    db.commit()
    return JSONResponse(armar(db, request, usuario, zona), headers=_SIN_CACHE)


@router.post("/api/monito/baile")
def elegir_baile(request: Request, form=Depends(formulario), usuario=Depends(actual), db=Depends(get_db)):
    """Chooses the dance of `zona` (`nivel` 1..3). Only the person themself. 400 if the zone or level is not valid or the level was not won; returns the same as `GET /api/monito`."""
    if usuario is None:
        return JSONResponse({"error": "Entra primero."}, status_code=401, headers=_SIN_CACHE)
    zona, nivel = str(form.get("zona") or ""), str(form.get("nivel") or "")
    if zona not in premios_web.zonas() or nivel not in ("1", "2", "3") or f"baile{nivel}" not in premios_web.ganados_de(db, usuario.id, zona):
        return JSONResponse({"error": "baile"}, status_code=400, headers=_SIN_CACHE)
    fila = db.scalar(sa.select(VestuarioPuesto).where(VestuarioPuesto.usuario_id == usuario.id, VestuarioPuesto.zona == zona, VestuarioPuesto.ranura == RANURA_BAILE))
    if fila is None:
        db.add(VestuarioPuesto(usuario_id=usuario.id, zona=zona, ranura=RANURA_BAILE, cosa=f"baile{nivel}"))
    else:
        fila.cosa, fila.actualizado = f"baile{nivel}", ahora()
    db.commit()
    return JSONResponse(armar(db, request, usuario, zona), headers=_SIN_CACHE)


@router.post("/api/monito/mascota")
def elegir_mascota(request: Request, form=Depends(formulario), usuario=Depends(actual), db=Depends(get_db)):
    """Chooses the pet of `zona` (`opcion`), FOREVER. Only the person themself. 400 for an unknown zone; 409 if the pet was not won, `opcion` is not one of the zone's
    two or it was already chosen (also when two requests race: the update only applies while `eleccion` is null). Returns the same as `GET /api/monito`."""
    if usuario is None:
        return JSONResponse({"error": "Entra primero."}, status_code=401, headers=_SIN_CACHE)
    zona, opcion = str(form.get("zona") or ""), str(form.get("opcion") or "")
    if zona not in premios_web.zonas():
        return JSONResponse({"error": "zona"}, status_code=400, headers=_SIN_CACHE)
    premio = premios_web.ganados_de(db, usuario.id, zona).get("mascota")
    cambio = 0
    if premio is not None and opcion in motor_premios.MASCOTAS[zona]:
        cambio = db.execute(sa.update(Premio).where(Premio.id == premio.id, Premio.eleccion.is_(None)).values(eleccion=opcion)).rowcount
    if cambio != 1:
        db.rollback()
        return JSONResponse({"error": "mascota"}, status_code=409, headers=_SIN_CACHE)
    db.commit()
    return JSONResponse(armar(db, request, usuario, zona), headers=_SIN_CACHE)
