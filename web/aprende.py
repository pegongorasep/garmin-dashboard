"""«Aprende»: lecturas cortas de teoría (aprende/es/<slug>.yaml) en temas (aprende/temas.yaml), solo para quien tiene sesión.
Cada persona marca lo que ya leyó (tabla `lecturas`, privada)."""
import re
from datetime import date, timedelta
from functools import lru_cache

import yaml
from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import JSONResponse, RedirectResponse
from markupsafe import Markup
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from . import ROOT, calculo
from . import ajustes_web as aw
from .zonas_web import FC_MAX_INVENTADA, datos_de_form, previa
from .deps import actual, formulario, get_db, render
from .modelos import Lectura, ahora

CARPETA = ROOT / "aprende"
SLUG = re.compile(r"[a-z0-9-]+")
IDIOMA_CONTENIDO = "es"   # el original: de aquí salen los slugs y los metadatos; los demás idiomas son solo textos
DIAS_NUEVA = 30
INTERACTIVOS: tuple[str, ...] = ("zonas", "tendones", "calculadora", "reloj", "reparto", "intervalos", "fuerza", "calor", "dia")   # nombres permitidos de `interactivo` (lista fija; cada uno trae su JS en web/estaticos/)
EJEMPLO_CALCULADORA = {"edad": 40, "fc_max": 180, "fc_reposo": 60}   # los números con los que abre «Calcula las tuyas»


def slug_valido(slug: str) -> bool:
    return bool(SLUG.fullmatch(slug or ""))


def _fecha(v) -> date | None:
    if isinstance(v, date):
        return v
    try:
        return date.fromisoformat(str(v)) if v else None
    except ValueError:
        return None


@lru_cache(maxsize=None)
def _dibujo(nombre: str, idioma: str = IDIOMA_CONTENIDO) -> str | None:
    """El SVG de aprende/dibujos/<nombre>.svg (solo archivos del repo, nombre validado), o None. En otro idioma, la variante
    aprende/dibujos/<idioma>/<nombre>.svg si existe (misma figura con el texto traducido)."""
    if not slug_valido(nombre):
        return None
    carpeta = CARPETA / "dibujos"
    for ruta in ([carpeta / idioma / f"{nombre}.svg"] if idioma != IDIOMA_CONTENIDO else []) + [carpeta / f"{nombre}.svg"]:
        if ruta.is_file():
            return ruta.read_text(encoding="utf-8")
    return None


def _yaml(slug: str, idioma: str) -> dict | None:
    ruta = CARPETA / idioma / f"{slug}.yaml"
    return (yaml.safe_load(ruta.read_text(encoding="utf-8")) or {}) if ruta.is_file() else None


def _textos(d: dict) -> dict:
    """Lo que se traduce de una lectura. Solo `titulo` y `resumen` son obligatorios."""
    mito = d.get("mito") or {}
    return {"titulo": d["titulo"], "resumen": d["resumen"], "puntos": list(d.get("puntos") or []),
            "en_tu_plan": d.get("en_tu_plan") or "",
            "mito": {"dice": mito["dice"], "es": mito["es"]} if mito.get("dice") and mito.get("es") else None,
            "secciones": [{"titulo": s["titulo"], "parrafos": list(s.get("parrafos") or []), "lista": list(s.get("lista") or [])}
                          for s in d.get("secciones") or []],
            "fuentes": list(d.get("fuentes") or [])}


@lru_cache(maxsize=None)
def articulo(slug: str, idioma: str = IDIOMA_CONTENIDO) -> dict | None:
    """La lectura ya leída, o None si el slug no es válido o no existe. Cacheada. En otro idioma toma los textos de
    aprende/<idioma>/<slug>.yaml y los metadatos del español; sin traducción (o rota) devuelve la lectura en español.
    `idioma` en la respuesta dice en cuál quedaron los textos."""
    if not slug_valido(slug) or not re.fullmatch(r"[a-z]{2}", idioma):
        return None
    if idioma != IDIOMA_CONTENIDO:
        base = articulo(slug)
        if base is None:
            return None
        try:
            crudo = _yaml(slug, idioma)
            if crudo is None:
                return base
            textos = _textos(crudo)
        except (yaml.YAMLError, UnicodeError, KeyError, TypeError, ValueError, AttributeError):
            return base
        nombre = _yaml(slug, IDIOMA_CONTENIDO).get("dibujo")
        return {**base, **textos, "idioma": idioma, "dibujo": Markup(_dibujo(str(nombre), idioma) or "") if nombre else ""}
    d = _yaml(slug, idioma)
    if d is None:
        return None
    interactivo = d.get("interactivo")
    return {"slug": slug, "idioma": idioma, **_textos(d), "minutos": int(d.get("minutos") or 3),
            "dibujo": Markup(_dibujo(str(d["dibujo"])) or "") if d.get("dibujo") else "",
            "interactivo": interactivo if interactivo in INTERACTIVOS else None,
            "importante": bool(d.get("importante")), "publicado": _fecha(d.get("publicado")),
            "actualizado": _fecha(d.get("actualizado")), "reemplaza": [s for s in (d.get("reemplaza") or []) if slug_valido(s)]}


def slugs_todos(idioma: str = IDIOMA_CONTENIDO) -> list[str]:
    return sorted(p.stem for p in (CARPETA / idioma).glob("*.yaml") if slug_valido(p.stem))


@lru_cache(maxsize=None)
def temas(idioma: str = IDIOMA_CONTENIDO) -> list[dict]:
    """Los temas en orden, cada uno con sus lecturas (dicts de `articulo`); las que faltan se saltan y un tema vacío no sale."""
    crudo = yaml.safe_load((CARPETA / "temas.yaml").read_text(encoding="utf-8")) or {}
    salida = []
    for t in crudo.get("temas") or []:
        lecturas = [a for a in (articulo(s, idioma) for s in t.get("lecturas") or []) if a]
        if lecturas:
            salida.append({"id": t["id"], "titulo": t.get(f"titulo_{idioma}") or t["titulo"], "lecturas": lecturas})
    return salida


def slugs(idioma: str = IDIOMA_CONTENIDO) -> list[str]:
    """Los slugs con tema, en el orden del índice."""
    return [a["slug"] for t in temas(idioma) for a in t["lecturas"]]


def todos(idioma: str = IDIOMA_CONTENIDO) -> list[dict]:
    return [a for t in temas(idioma) for a in t["lecturas"]]


def reemplazos(idioma: str = IDIOMA_CONTENIDO) -> dict[str, str]:
    """slug viejo -> slug nuevo, de los `reemplaza` de cada lectura."""
    return {viejo: a["slug"] for a in todos(idioma) for viejo in a["reemplaza"]}


def leidas_de(db: Session, usuario) -> dict[str, Lectura]:
    return {l.articulo: l for l in db.scalars(select(Lectura).where(Lectura.usuario_id == usuario.id, Lectura.leida.is_(True)))}


def etiquetas(a: dict, leida: Lectura | None, usuario, hoy: date | None = None) -> list[str]:
    """Claves de etiqueta de una lectura para esta persona, en orden: importante, leida, nueva, actualizada."""
    hoy = hoy or ahora().date()
    out = []
    if a["importante"]:
        out.append("importante")
    if leida is not None:
        out.append("leida")
        if a["actualizado"] and a["actualizado"] > leida.fecha.date():
            out.append("actualizada")
    elif a["publicado"] and hoy - a["publicado"] <= timedelta(days=DIAS_NUEVA) and a["publicado"] >= usuario.creado.date():
        out.append("nueva")
    return out


def tema_abierto(lista_temas: list[dict], leidas: dict[str, Lectura]) -> str | None:
    """«Empieza aquí» (el primero) si no hay lecturas; si no, el tema de la última lectura marcada que aún tenga pendientes, o el
    primero con pendientes."""
    if not lista_temas:
        return None
    pendientes = {t["id"]: any(a["slug"] not in leidas for a in t["lecturas"]) for t in lista_temas}
    dueno = {a["slug"]: t["id"] for t in lista_temas for a in t["lecturas"]}
    for l in sorted(leidas.values(), key=lambda x: x.fecha, reverse=True):
        if dueno.get(l.articulo) and pendientes[dueno[l.articulo]]:
            return dueno[l.articulo]
    return next((t["id"] for t in lista_temas if pendientes[t["id"]]), lista_temas[0]["id"])


def siguiente_de(slug: str, leidas: dict[str, Lectura], idioma: str = IDIOMA_CONTENIDO) -> dict | None:
    """La siguiente lectura en orden después de ésta, prefiriendo una sin leer; None si es la última y no queda otra."""
    orden = todos(idioma)
    i = next((k for k, a in enumerate(orden) if a["slug"] == slug), -1)
    despues = orden[i + 1:] + orden[:max(i, 0)]
    return next((a for a in despues if a["slug"] not in leidas and a["slug"] != slug), None)


def _fc_max_real(db: Session, usuario) -> bool:
    """¿Hay una FC máxima de la persona (edad o FC máxima propia distinta de la de fábrica)? Garmin ya cubre `origen == "garmin"`."""
    perfil = (aw.crudo_de(db, usuario) or {}).get("perfil") or {}
    return bool(perfil.get("edad")) or perfil.get("fc_max") not in (None, FC_MAX_INVENTADA)


def mis_zonas(db: Session, usuario) -> dict | None:
    """Las zonas de ESTA persona tal como las usa su plan: {zonas: [{zona, piso, techo}], origen} o None si aún no hay (sin ajustes
    ni datos). Sale del mismo cálculo que Hoy (`calcular_base`, con caché), nunca de otra cuenta."""
    try:
        base = calculo.calcular_base(db, usuario)
    except (calculo.SinConfig, calculo.DataInvalido):
        return None
    zonas = base.get("zonas") or []
    origen = (base.get("ui") or {}).get("zonas_origen")
    if not zonas or origen not in ("garmin", "edad", "reserva", "manual", "calculadas"):
        return None
    if origen == "calculadas" and not _fc_max_real(db, usuario):
        return None   # la FC máxima de fábrica (190) no es de ella: esas zonas no serían suyas
    return {"zonas": [{"zona": z["zona"], "piso": z["piso"], "techo": z["techo"]} for z in zonas], "origen": origen}


def ejemplo_calculadora(t) -> dict:
    """El ejemplo de «Calcula las tuyas» por método, con la misma cuenta que «Mis zonas» (`zonas_web.previa`)."""
    n = EJEMPLO_CALCULADORA
    return {**n, "zonas": {m: previa({"metodo": m, **n}, t)["zonas"] for m in ("edad", "reserva")}}


router = APIRouter()


@router.get("/aprende")
def aprende(request: Request, usuario=Depends(actual), db: Session = Depends(get_db)):
    if usuario is None:
        return RedirectResponse("/entrar", 303)
    leidas = leidas_de(db, usuario)
    idioma = request.state.idioma
    lista = temas(idioma)
    vista = [{**t, "hechas": sum(a["slug"] in leidas for a in t["lecturas"]),
              "lecturas": [{**a, "etiquetas": etiquetas(a, leidas.get(a["slug"]), usuario)} for a in t["lecturas"]]} for t in lista]
    total = sum(len(t["lecturas"]) for t in lista)
    return render(request, "aprende.html", atleta=usuario, pref="", temas=vista, abierto=tema_abierto(lista, leidas),
                  total=total, hechas=sum(t["hechas"] for t in vista),
                  falta_traducir=any(a["idioma"] != idioma for t in lista for a in t["lecturas"]))


@router.get("/aprende/calcular/zonas")
def calcular_zonas(request: Request, usuario=Depends(actual)):
    """La cuenta de la calculadora: solo lo que va en la liga, sin leer ni guardar nada de la persona (con o sin Garmin)."""
    if usuario is None:
        return RedirectResponse("/entrar", 303)
    r = previa(datos_de_form(request.query_params), request.state.t)
    return JSONResponse({"errores": r["errores"], "zonas": r["zonas"]}, headers={"Cache-Control": "no-store"})


@router.get("/aprende/{slug}")
def aprende_articulo(request: Request, slug: str, usuario=Depends(actual), db: Session = Depends(get_db)):
    if usuario is None:
        return RedirectResponse("/entrar", 303)
    a = articulo(slug, request.state.idioma)
    if a is None:
        nuevo = reemplazos().get(slug)
        if nuevo:
            return RedirectResponse(f"/aprende/{nuevo}", 301)
        raise HTTPException(404, "Artículo no encontrado")
    leidas = leidas_de(db, usuario)
    mias = mis_zonas(db, usuario) if a["interactivo"] == "zonas" else None
    calc = ejemplo_calculadora(request.state.t) if a["interactivo"] == "calculadora" else None
    return render(request, "aprende_articulo.html", atleta=usuario, pref="", a=a, leida=slug in leidas, mias=mias, calc=calc,
                  etiquetas=etiquetas(a, leidas.get(slug), usuario), siguiente=siguiente_de(slug, leidas, request.state.idioma),
                  falta_traducir=a["idioma"] != request.state.idioma)


@router.post("/aprende/{slug}/leida")
def marcar_leida(slug: str, form=Depends(formulario), usuario=Depends(actual), db: Session = Depends(get_db)):
    """Marca o desmarca una lectura (`valor=si|no`). Idempotente; solo la propia persona."""
    if usuario is None:
        return RedirectResponse("/entrar", 303)
    if articulo(slug) is None:
        raise HTTPException(404, "Artículo no encontrado")
    valor = form.get("valor")
    if valor not in ("si", "no"):
        raise HTTPException(400, "Valor inválido")
    uid, leida = usuario.id, valor == "si"
    for _ in range(2):   # dos clics a la vez: el segundo intento ve la fila que creó el primero
        fila = db.get(Lectura, (uid, slug))
        if fila is None:
            db.add(Lectura(usuario_id=uid, articulo=slug, leida=leida, fecha=ahora()))
        elif fila.leida != leida:
            fila.leida, fila.fecha = leida, ahora()
        try:
            db.commit()
            break
        except IntegrityError:
            db.rollback()
    return RedirectResponse(f"/aprende/{slug}", 303)
