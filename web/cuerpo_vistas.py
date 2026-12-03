"""InBody, páginas de solo lectura: «Básculas que leemos» (`/cuerpo/basculas`) y «Datos guardados» de una medición
(`/cuerpo/<fecha>/datos`). Cada una existe para uno mismo y bajo `/a/<id>` para el coach (`puede_ver`; 404 si no)."""
from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import RedirectResponse

from dashboard import basculas

from . import cambios
from . import cuerpo_forma as cf
from .ajustes_web import prefijo
from .deps import actual, get_db, render
from .modelos import Usuario
from .permisos import puede_ver

router = APIRouter()


def _atleta(db, usuario, atleta_id):
    if usuario is None:
        return None, RedirectResponse("/entrar", 303)
    aid = atleta_id or usuario.id
    if not puede_ver(db, usuario, aid):
        raise HTTPException(404)
    return db.get(Usuario, aid), None


def cuerpo_basculas(request: Request, atleta_id: int | None = None, usuario=Depends(actual), db=Depends(get_db)):
    atleta, redir = _atleta(db, usuario, atleta_id)
    if redir:
        return redir
    t = request.state.t
    tarjetas = [cf.tarjeta_de_template(basculas.template(i)) for i in cf.ORDEN_SELECTOR if basculas.template(i)]
    return render(request, "cuerpo_basculas.html", tarjetas=tarjetas, pref=prefijo(usuario, atleta), atleta=atleta,
                  generica_nombre=t("cform.generica"))


def cuerpo_datos(request: Request, fecha: str, atleta_id: int | None = None, usuario=Depends(actual), db=Depends(get_db)):
    atleta, redir = _atleta(db, usuario, atleta_id)
    if redir:
        return redir
    med = next((x for x in cambios.instantanea(db, atleta.id, ("inbody",))["inbody"] if x["fecha"] == fecha), None)
    if med is None:
        raise HTTPException(404)
    datos = cf.datos_guardados(med)
    return render(request, "cuerpo_datos.html", med=med, datos=datos, fecha=fecha, pref=prefijo(usuario, atleta), atleta=atleta,
                  bascula_nombre=cf.nombre_bascula(datos["bascula"], request.state.t))


for base in ("", "/a/{atleta_id}"):
    router.get(f"{base}/cuerpo/basculas")(cuerpo_basculas)
    router.get(base + "/cuerpo/{fecha}/datos")(cuerpo_datos)
