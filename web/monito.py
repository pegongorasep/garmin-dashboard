"""«Mi monito» (docs/PLAN_VESTUARIO.md, sección 6): `GET /api/monito?zona=<id>`. Solo la propia persona: no hay ruta `/a/<id>/...` (ni el coach ni el grupo
lo ven). Lista blanca de claves (cada cosa trae su `ranura`, para poner/quitar): foto y reloj (la cara y el reloj del monito propio, como en `/api/viaje`), zona, titulo, zonas [{id, nombre}], viste, cuenta, completo, lleva y cosas [{id, nombre, lugar, estado, dato, fecha?, mejora_de?,
gana?, falta?}] en el orden de la ruta; nunca ids de lugar ni fechas fuera de las cosas ya ganadas. Python decide estado, fechas y textos; el JS solo pinta."""
import sqlalchemy as sa
from fastapi import APIRouter, Depends, Request
from fastapi.responses import JSONResponse

import viaje as datos_viaje
from dashboard import i18n
from dashboard import vestuario as motor

from .atleta import crudo_de
from . import hora
from . import perfil, tubo, viaje_estado
from . import vestuario as vestuario_web
from .deps import actual, formulario, get_db
from .modelos import PasoLugar, VestuarioPuesto, ahora
from .viaje import _SIN_CACHE, _fecha, _num

router = APIRouter()


def _t(request: Request, clave: str, **vars) -> str:
    return i18n.t(clave, request.state.idioma, **vars)


def _lleva(request: Request, nombres: list[str]) -> str:
    """«Tu monito lleva jipi, guayabera y huaraches» (accesible), o que todavía no lleva nada."""
    if not nombres:
        return _t(request, "monito.lleva_nada")
    junto = nombres[0] if len(nombres) == 1 else ", ".join(nombres[:-1]) + _t(request, "monito.y") + nombres[-1]
    return _t(request, "monito.lleva", cosas=junto)


def armar(db, request: Request, usuario, zona: str | None) -> dict:
    """Lo que pinta «Mi monito» de esta persona en `zona` (una rara cae a la primera zona con cosas). Consultas acotadas (lo ganado, lo elegido, lo de Hoy para `falta`, la foto y el reloj): ninguna por cosa."""
    idioma = request.state.idioma
    hoy = hora.hoy_de(request.app.state.reloj, crudo_de(db, usuario))
    en_viaje = viaje_estado.para_hoy(db, usuario, hoy, set(), False, idioma) or {}   # la zona del viaje en curso y lo que falta para el siguiente lugar
    filas = db.execute(sa.select(PasoLugar.pais, PasoLugar.lugar, sa.func.min(PasoLugar.fecha)).where(
        PasoLugar.usuario_id == usuario.id).group_by(PasoLugar.pais, PasoLugar.lugar)).all()   # todo lo cruzado, de todas las zonas
    por: dict[str, list] = {}
    for pais, lugar, fecha in filas:
        por.setdefault(pais, []).append((lugar, fecha))
    ganadas = {z: motor.coleccion(z, por[z]) for z in datos_viaje.PAISES if z in por}
    del_viaje = en_viaje.get("zona") if en_viaje.get("estado") in ("en_camino", "llego") else None
    zonas = [z for z in datos_viaje.PAISES if ganadas.get(z) or z == del_viaje]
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
        x = {"id": cosa, "nombre": nombre[cosa], "ranura": c["ranura"], "lugar": lugar,
             "estado": "candado" if cosa not in ganada else "puesta" if cosa in viste else "guardada",
             "dato": cat["lugares"][c["lugar"]]["dato_en" if idioma == "en" else "dato"]}
        if cosa in ganada:
            if ganada[cosa]["fecha"] is not None:
                x["fecha"] = _fecha(request, ganada[cosa]["fecha"])
        else:
            x["gana"] = _t(request, "monito.gana", lugar=lugar)
            if falta and falta["lugar"] == lugar and not any("falta" in y for y in cosas):   # solo el siguiente lugar de la ruta en curso
                x["falta"] = _t(request, "monito.falta", km=_num(falta["km"]))
        if c["sobre"] is not None:
            x["mejora_de"] = _t(request, "monito.mejora_de", cosa=nombre[c["sobre"]].lower())
        cosas.append(x)
    return {"zona": zona, "titulo": pais["nombre"], "zonas": chips, "viste": viste,
            "cuenta": _t(request, "monito.cuenta", n=len(ganada), m=len(cat["cosas"])), "completo": len(ganada) == len(cat["cosas"]),
            "lleva": _lleva(request, [nombre[c].lower() for c in viste]), "cosas": cosas, **cara}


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
    if zona not in datos_viaje.PAISES or ranura not in {c["ranura"] for c in datos_viaje.vestuario(zona)["cosas"].values()}:
        return malo
    lugares = db.execute(sa.select(PasoLugar.lugar, sa.func.min(PasoLugar.fecha)).where(
        PasoLugar.usuario_id == usuario.id, PasoLugar.pais == zona).group_by(PasoLugar.lugar)).all()
    ganadas = motor.coleccion(zona, [tuple(x) for x in lugares])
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
