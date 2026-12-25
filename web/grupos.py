"""G2: grupos de amigos (crear, unirse con liga, salir, quitar, pausar lo que comparto).

Solo miembros ven un grupo (a los demás, 404). La liga de invitación se guarda como hash y vale hasta que expira.
Aquí NO se muestran datos de entrenamiento: G3 agrega las tarjetas de avance, que respetan `MiembroGrupo.pausado`.
"""
import logging
import threading
from datetime import date, datetime, timedelta, timezone

import sqlalchemy as sa
from fastapi import APIRouter, Depends, Request
from fastapi.responses import JSONResponse, RedirectResponse, Response
from sqlalchemy import select
from sqlalchemy.orm import Session

from dashboard import i18n, unidades
from dashboard.fechas import lunes
from dashboard.viaje import peloton

from . import auth, invita_contexto, oauth, fotos_chat, grupos_resumen, invitaciones_persona, permisos, viaje_km
from .deps import actual, formulario, get_db, render, settings as get_settings
from .moderation.hidden import hidden_for
from .modelos import ChatLeido, ChatMensaje, ChatReaccion, Grupo, InvitacionGrupo, MiembroGrupo, Comentario, ReaccionActividad, SalidaGrupo, Usuario, ahora

log = logging.getLogger(__name__)
DOMINIO_DEMO = "demo.test"   # the invented people of the store reviewers' world (web/demo_mundo.py)
MAX_MIEMBROS = 6   # nobody new enters at 6; a group that already has more keeps working (nobody is removed)
_TURNO_CUPO = threading.Lock()
MAX_GRUPOS = 5          # por persona (los que crea o a los que se une)
DIAS_LIGA = 7
CORRIDAS_GRUPO = 5      # corridas en la tarjeta de la página del grupo
CARAS = 3               # caritas en el selector de grupos de Viajes (sin quien mira)
CABEZAS = 3             # circulitos por grupo en «Tus grupos»

def nombre_de(u: Usuario) -> str:
    return ((u.nombre or "") + " " + (u.apellido or "")).strip() or u.correo


def es_demo(db: Session, grupo_id: int) -> bool:
    """True for the reviewers' demo group (it has invented `@demo.test` members): real people can never join it."""
    return db.scalar(select(Usuario.id).join(MiembroGrupo, MiembroGrupo.usuario_id == Usuario.id).where(
        MiembroGrupo.grupo_id == grupo_id, Usuario.correo.like(f"%@{DOMINIO_DEMO}")).limit(1)) is not None


def miembros_de(db: Session, grupo_id: int) -> list[tuple[MiembroGrupo, Usuario]]:
    filas = db.execute(select(MiembroGrupo, Usuario).join(Usuario, Usuario.id == MiembroGrupo.usuario_id)
                       .where(MiembroGrupo.grupo_id == grupo_id, Usuario.borrado.is_(None))
                       .order_by(MiembroGrupo.unido, MiembroGrupo.id)).all()
    return [(m, u) for m, u in filas]


def grupos_de(db: Session, usuario_id: int) -> list[Grupo]:
    return list(db.scalars(select(Grupo).join(MiembroGrupo, MiembroGrupo.grupo_id == Grupo.id)
                           .where(MiembroGrupo.usuario_id == usuario_id).order_by(Grupo.creado, Grupo.id)))


def _viaje():
    from . import viaje_grupo   # import tardío: viaje_grupo usa este módulo
    return viaje_grupo


def _congelar_recibos(db: Session, uids) -> None:
    """B8: refreshes the prize-km receipts of `uids` before their group tramos / membership go (the receipt stays frozen after). Never breaks the caller."""
    from . import premios   # inside: premios imports models only, but keep it lazy like _viaje
    for uid in uids:
        try:
            with db.begin_nested():
                premios.refrescar_recibos(db, uid)
        except Exception:   # noqa: BLE001 - leaving a group never fails over prizes
            log.exception("grupos: recibos de %s", uid)


def _borrar_grupo(db: Session, grupo_id: int) -> None:
    _congelar_recibos(db, db.scalars(select(MiembroGrupo.usuario_id).where(MiembroGrupo.grupo_id == grupo_id)).all())
    _viaje().borrar(db, grupo_id)   # el viaje y sus tramos se van; los sellos nunca
    for clave in db.scalars(select(ChatMensaje.foto_clave).where(ChatMensaje.grupo_id == grupo_id, ChatMensaje.foto_clave.isnot(None))).all():
        fotos_chat.pedir_borrar(db, grupo_id, clave)   # sus fotos se borran tras el commit
    db.execute(sa.delete(ChatReaccion).where(ChatReaccion.mensaje_id.in_(select(ChatMensaje.id).where(ChatMensaje.grupo_id == grupo_id))))
    db.execute(sa.delete(ChatMensaje).where(ChatMensaje.grupo_id == grupo_id))
    db.execute(sa.delete(ChatLeido).where(ChatLeido.grupo_id == grupo_id))
    db.execute(sa.delete(InvitacionGrupo).where(InvitacionGrupo.grupo_id == grupo_id))
    invitaciones_persona.borrar_de_grupo(db, grupo_id)
    db.execute(sa.delete(MiembroGrupo).where(MiembroGrupo.grupo_id == grupo_id))
    db.execute(sa.delete(Grupo).where(Grupo.id == grupo_id))


DIAS_SALIDA = 3   # how long «Saliste de X» / «Ya no estás en X» stays where the person comes back to


def salidas_de(db: Session, usuario_id: int, idioma: str) -> list[str]:
    """The notices of the last `DIAS_SALIDA` days, newest first, as texts («Saliste de Familia», «Ya no estás en Familia»). Nothing else of the group."""
    filas = db.scalars(select(SalidaGrupo).where(SalidaGrupo.usuario_id == usuario_id, SalidaGrupo.creado >= ahora() - timedelta(days=DIAS_SALIDA))
                       .order_by(SalidaGrupo.id.desc())).all()
    return [i18n.t("grupos.salida_" + f.motivo, idioma, grupo=f.grupo_nombre) for f in filas if f.motivo in ("salio", "salio_solo", "quitado")]


def _salir(db: Session, grupo_id: int, usuario_id: int, linea: bool = False, motivo: str | None = None) -> None:
    """Quita a la persona; si era la única se borra el grupo; si era la admin, la más antigua pasa a admin (y el chat lo dice).
    Antes fija sus km del viaje del grupo (si lo hay): se quedan en gris y sin su nombre. Con `linea` el chat dice que salió."""
    _congelar_recibos(db, [usuario_id])
    _viaje().cierra(db, grupo_id, usuario_id)
    if motivo is not None:   # told when they come back, with the name copied: the group may be gone by then
        nombre = db.scalar(select(Grupo.nombre).where(Grupo.id == grupo_id))
        db.add(SalidaGrupo(usuario_id=usuario_id, grupo_nombre=(nombre or "")[:60], motivo=motivo))
    db.execute(sa.delete(ChatLeido).where(ChatLeido.grupo_id == grupo_id, ChatLeido.usuario_id == usuario_id))   # sus mensajes se quedan
    db.execute(sa.delete(MiembroGrupo).where(MiembroGrupo.grupo_id == grupo_id, MiembroGrupo.usuario_id == usuario_id))
    invitaciones_persona.cancelar(db, grupo_id=grupo_id, de_id=usuario_id)   # what this person sent from here dies with their place
    db.flush()
    resto = db.scalars(select(MiembroGrupo).where(MiembroGrupo.grupo_id == grupo_id)
                       .order_by(MiembroGrupo.unido, MiembroGrupo.id)).all()
    if not resto:
        _borrar_grupo(db, grupo_id)
        return
    from . import chat   # aquí adentro: chat -> grupos
    if linea:
        chat.linea_de_membresia(db, grupo_id, usuario_id, "salio")
    if not any(m.rol == "admin" for m in resto):
        resto[0].rol = "admin"
        chat.linea_de_membresia(db, grupo_id, resto[0].usuario_id, "admin")
    db.execute(sa.update(InvitacionGrupo).where(InvitacionGrupo.creada_por == usuario_id).values(creada_por=None))
    db.execute(sa.update(Grupo).where(Grupo.id == grupo_id, Grupo.creado_por == usuario_id).values(creado_por=None))


def quitar_de_todos(db: Session, usuario_id: int, aviso: bool = True) -> None:
    """Para borrar la cuenta: sale de todos sus grupos y no deja referencias."""
    for gid in db.scalars(select(MiembroGrupo.grupo_id).where(MiembroGrupo.usuario_id == usuario_id)).all():
        _salir(db, gid, usuario_id)
        if aviso and db.get(Grupo, gid) is not None:   # the group goes on: neutral line, the account (and its name) is gone
            db.add(ChatMensaje(grupo_id=gid, autor_id=None, tipo="auto", dato={"tipo": "salio_cuenta"}))
    invitaciones_persona.borrar_de_persona(db, usuario_id)
    db.execute(sa.delete(ReaccionActividad).where(sa.or_(ReaccionActividad.de_id == usuario_id, ReaccionActividad.dueno_id == usuario_id)))
    db.execute(sa.delete(Comentario).where(sa.or_(Comentario.autor_id == usuario_id, Comentario.dueno_id == usuario_id)))
    # chat: sus mensajes quedan como «Mensaje borrado» (sin texto ni autor); sus reacciones y su leído se van
    db.execute(sa.delete(ChatReaccion).where(ChatReaccion.usuario_id == usuario_id))
    db.execute(sa.delete(ChatLeido).where(ChatLeido.usuario_id == usuario_id))
    for gid, clave in db.execute(select(ChatMensaje.grupo_id, ChatMensaje.foto_clave).where(
            ChatMensaje.autor_id == usuario_id, ChatMensaje.foto_clave.isnot(None))).all():
        fotos_chat.pedir_borrar(db, gid, clave)   # sus fotos se borran tras el commit
    db.execute(sa.update(ChatMensaje).where(ChatMensaje.autor_id == usuario_id)
               .values(autor_id=None, texto=None, dato=None, borrado=True, foto_clave=None, foto_ancho=None, foto_alto=None))
    db.execute(sa.update(InvitacionGrupo).where(InvitacionGrupo.creada_por == usuario_id).values(creada_por=None))
    db.execute(sa.update(Grupo).where(Grupo.creado_por == usuario_id).values(creado_por=None))


def nueva_liga(db: Session, grupo_id: int, por: int) -> str:
    token = auth.nuevo_token()
    db.add(InvitacionGrupo(token_hash=auth.hash_token(token), grupo_id=grupo_id, creada_por=por,
                           expira=ahora() + timedelta(days=DIAS_LIGA)))
    return token


def anular_ligas(db: Session, grupo_id: int) -> None:
    """Voids every pending link of the group. Used when someone is removed: otherwise any link still alive (one they
    made themselves a minute ago included) lets them straight back in. The members left make a new one."""
    db.execute(sa.delete(InvitacionGrupo).where(InvitacionGrupo.grupo_id == grupo_id))


def liga_vigente(db: Session, token: str) -> InvitacionGrupo | None:
    inv = db.get(InvitacionGrupo, auth.hash_token(token))
    return inv if inv is not None and inv.expira > ahora() else None

def cabezas_de(db: Session, yo: int, miembros: dict[int, list[tuple[MiembroGrupo, Usuario]]], hoy: date) -> dict[int, list[dict]]:
    """Los circulitos de cada grupo en «Tus grupos»: {grupo_id: [{foto, color}]}, máximo `CABEZAS`. La persona que mira va primero y le
    siguen los que elige `dashboard.viaje.peloton`, la misma regla de los cabezones: más km esta semana (correr y caminar, a 1 decimal; menos de 1 km = 0), con foto, alfabético. Se pintan en orden alfabético, sin ranking. Solo
    miembros sin pausa; si quien mira está en pausa en un grupo, ahí sale solo. El color es el del viaje del grupo
    (`viaje_grupo.colores_de`); sin viaje, el orden de membresía de todos (una pausa no recorre los de los demás). Los km de todos los
    grupos se piden de una vez."""
    activos = {gid: {u.id: u for m, u in ms if not m.pausado} for gid, ms in miembros.items()}
    ocultos = hidden_for(db, yo).people   # blocked or reported people never show as a face (their color stays taken: the others keep theirs)
    otros = {u for a in activos.values() if yo in a for u in a if u != yo and u not in ocultos}
    km = {u: sum(k for _, k in acts) for u, acts in viaje_km.de_personas(db, otros, lunes(hoy)).items()}
    tramos = _viaje().tramos_de_grupos(db, miembros)
    fotos = con_foto(db, {u for a in activos.values() for u in a} | {yo})   # antes de elegir: la foto desempata
    elegidos = {}
    for gid, a in activos.items():
        if yo not in a:
            elegidos[gid] = [yo]
            continue
        # la misma regla de los cabezones (`dashboard.viaje.peloton`): tú, más km, con foto, alfabético
        filas = [{"uid": u, "km": km.get(u, 0.0), "yo": u == yo, "foto": u in fotos}
                 for u in sorted(a, key=lambda u: (nombre_de(a[u]).casefold(), u)) if u not in ocultos]
        salen, _ = peloton(filas, CABEZAS, CABEZAS)
        salen.sort(key=lambda f: not f["yo"])   # estable: tú primero, los demás alfabético
        elegidos[gid] = [f["uid"] for f in salen]
    salida = {}
    for gid, ids in elegidos.items():
        # con viaje, `yo` va al final: en pausa y sin tramo toma el siguiente libre
        sin_tramo = [*activos[gid], yo] if gid in tramos else [u.id for _, u in miembros[gid]]
        color = _viaje().colores_de(tramos.get(gid, ()), sin_tramo)
        salida[gid] = [{"foto": f"/perfil/foto/{u}" if u in fotos else None, "color": color[u]} for u in ids]
    return salida


def iniciales(nombre: str) -> str:
    """Las iniciales (hasta dos) de un nombre, en mayúscula; «?» si no hay."""
    return "".join(x[0] for x in nombre.split()[:2]).upper() or "?"


def caras_de(db: Session, yo: int, miembros: dict[int, list[tuple[MiembroGrupo, Usuario]]], hoy: date) -> dict[int, dict]:
    """Las caritas del selector de grupos de Viajes: {grupo_id: {caras: [{foto, color, iniciales}], mas}}. Son los miembros sin pausa SIN quien mira
    (hasta `CARAS`), elegidos con la misma regla de los cabezones (`dashboard.viaje.peloton`: más km esta semana a 1 decimal, con foto, alfabético)
    y pintados en ese orden; `mas` = cuántos faltan por mostrar. El color es el del viaje del grupo (`viaje_grupo.colores_de`). Solo se llama
    para grupos de quien mira (`api_lista`); no sale ningún nombre completo."""
    activos = {gid: {u.id: u for m, u in ms if not m.pausado and u.id != yo} for gid, ms in miembros.items()}
    ocultos = hidden_for(db, yo).people
    otros = {u for a in activos.values() for u in a if u not in ocultos}
    km = {u: sum(k for _, k in acts) for u, acts in viaje_km.de_personas(db, otros, lunes(hoy)).items()} if otros else {}
    tramos = _viaje().tramos_de_grupos(db, miembros)
    fotos = con_foto(db, otros)
    salida = {}
    for gid, a in activos.items():
        filas = [{"uid": u, "km": km.get(u, 0.0), "yo": False, "foto": u in fotos} for u in sorted(a, key=lambda u: (nombre_de(a[u]).casefold(), u)) if u not in ocultos]
        salen, total = peloton(filas, CARAS, CARAS)
        color = _viaje().colores_de(tramos.get(gid, ()), [*a, yo] if gid in tramos else [u.id for _, u in miembros[gid]])
        salida[gid] = {"caras": [{"foto": f"/perfil/foto/{f['uid']}" if f["foto"] else None, "color": color[f["uid"]], "iniciales": iniciales(nombre_de(a[f["uid"]]))}
                                 for f in salen], "mas": total - len(salen)}
    return salida


router = APIRouter()


def _ahora_utc(request) -> datetime:
    """The app clock as naive UTC (what `calculo` takes): the same moment `/data.json` of each member is computed at."""
    return request.app.state.reloj().astimezone(timezone.utc).replace(tzinfo=None)


def _rumbo(request, usuario, db, grupo) -> str | None:
    """«Van rumbo a Bacalar: faltan 12.4 km para X»: the same numbers as the group card on Hoy (None without a trip on the way)."""
    from . import viaje_grupo, viajes_orden   # inside: viaje_grupo imports this module
    try:
        tarjeta = viaje_grupo._tarjeta_hoy(db, grupo.id, usuario.id, viaje_grupo.hoy_de(request, db, usuario), request.state.idioma)
    except Exception:   # noqa: BLE001 - the group page never depends on the trip
        log.exception("rumbo del grupo %s", grupo.id)
        db.rollback()
        return None
    if tarjeta is None or tarjeta.get("estado") != "en_camino" or not tarjeta.get("falta"):
        return None
    cifra = viajes_orden.titular("en_camino", tarjeta, request.state.idioma, unidades.normalize(usuario.unidades), False)
    return request.state.t("grupos.rumbo", ruta=tarjeta.get("version") or tarjeta["ruta"], cifra=cifra["cifra"], unidad=cifra["unidad"], post=cifra["post"])


def pagina(request, usuario, db, grupo, settings, status=200, liga=None, error=None):
    miembros = miembros_de(db, grupo.id)
    yo = next((m for m, u in miembros if u.id == usuario.id), None)
    res = grupos_resumen.resumen(db, miembros, _ahora_utc(request))
    fotos = con_foto(db, [u.id for _, u in miembros])
    return render(request, "grupo.html", status=status, atleta=usuario, pref="", grupo=grupo, miembros=miembros, rumbo=_rumbo(request, usuario, db, grupo),
                  yo=yo, fotos=fotos, por_id={u.id: u for _, u in miembros}, tarjetas=res["tarjetas"], total=res["total"], insignias=res["insignias"], novedades=res["novedades"], liga=(f"{settings.base_url.rstrip('/')}/grupos/unirse/{liga}" if liga else None),
                  error=error, lleno=len(miembros) >= MAX_MIEMBROS, max_miembros=MAX_MIEMBROS, entro=request.query_params.get("entro") == "1", guardado=request.query_params.get("guardado") == "1",
                  soy_admin=admin_de(grupo, yo), acciones=acciones_de(grupo, yo, miembros))

def propio(request, usuario, db, gid):
    """(grupo, mi membresía) o None si no soy miembro (404 igual que si no existe)."""
    m = db.scalar(select(MiembroGrupo).where(MiembroGrupo.grupo_id == gid, MiembroGrupo.usuario_id == usuario.id))
    return (db.get(Grupo, gid), m) if m is not None else None

def is_admin(db: Session, grupo: Grupo | None, usuario: Usuario | None) -> bool:
    """The one admin check: the group's creator, or a member whose role is «admin». Non-members are never admins."""
    if grupo is None or usuario is None:
        return False
    m = db.scalar(select(MiembroGrupo).where(MiembroGrupo.grupo_id == grupo.id, MiembroGrupo.usuario_id == usuario.id))
    return m is not None and admin_de(grupo, m)


def admin_de(grupo: Grupo, m: MiembroGrupo) -> bool:
    """Same rule as `is_admin` when the membership row is already in hand (`propio`)."""
    return m.rol == "admin" or grupo.creado_por == m.usuario_id


def acciones_de(grupo: Grupo, yo: MiembroGrupo, miembros) -> dict[int, dict]:
    """What the viewer may do to each member (the page only paints it): {user_id: {rol: creador|admin|miembro, quitar, hacer_admin, quitar_admin}}.
    Only admins get actions; nobody gets any on the creator or on themselves."""
    soy_admin = admin_de(grupo, yo)
    salida = {}
    for m, u in miembros:
        creador = grupo.creado_por == u.id
        es_adm = admin_de(grupo, m)
        otro = u.id != yo.usuario_id and not creador
        salida[u.id] = {"rol": "creador" if creador else "admin" if es_adm else "miembro",
                        "quitar": soy_admin and otro, "hacer_admin": soy_admin and otro and not es_adm,
                        "quitar_admin": soy_admin and otro and es_adm}
    return salida


def sin_sesion():
    return RedirectResponse("/entrar", 303)


_ERRORES_INV = {"nombre": "grupos.inv_err_nombre", "lleno": "grupos.inv_err_lleno", "muchos": "grupos.inv_err_muchos", "no_disponible": "grupos.inv_err_no_disponible"}


@router.get("/grupos")
def lista(request: Request, usuario=Depends(actual), db: Session = Depends(get_db)):
    if usuario is None:
        return sin_sesion()
    gs = grupos_de(db, usuario.id)
    cuantos = {g.id: len(miembros_de(db, g.id)) for g in gs}
    pendientes = invitaciones_persona.pendientes_de(db, usuario)
    db.commit()   # keeps the «vencida» marks
    return render(request, "grupos.html", atleta=usuario, pref="", grupos=gs, cuantos=cuantos, invitaciones=pendientes, salidas=salidas_de(db, usuario.id, request.state.idioma), error=request.state.t(_ERRORES_INV[request.query_params["invitacion"]]) if request.query_params.get("invitacion") in _ERRORES_INV else None)


@router.get("/api/grupos")
def api_lista(request: Request, usuario=Depends(actual), db: Session = Depends(get_db)):
    if usuario is None:
        return JSONResponse({"error": "Entra primero."}, status_code=401)
    gs = grupos_de(db, usuario.id)
    if not gs:
        return []
    miembros = {g.id: miembros_de(db, g.id) for g in gs}
    cabezas = cabezas_de(db, usuario.id, miembros, _viaje().hoy_de(request, db, usuario))
    from . import chat   # import tardío: chat usa este módulo
    pendientes = chat.sin_leer(db, usuario.id, [g.id for g in gs])
    lista = [{"id": g.id, "nombre": g.nombre, "miembros_n": len(miembros[g.id]), "cabezas": cabezas[g.id], "sin_leer": pendientes[g.id]} for g in gs]
    # chat chiquito de las tarjetas de Viajes (docs/historial/PLAN_VIAJES.md V3)
    recientes = chat.ultimos(db, request, usuario, [g.id for g in gs])
    caras = caras_de(db, usuario.id, miembros, _viaje().hoy_de(request, db, usuario))
    for x in lista:
        x["chat"] = {"ultimos": recientes[x["id"]], "sin_leer": x["sin_leer"], "emojis": list(chat.EMOJIS)}
        x["caras"] = caras[x["id"]]   # selector de grupos (docs/historial/PLAN_VIAJES.md «Tarjetitas para cambiar de grupo»)
    return lista


@router.get("/api/grupos/{gid}")
def api_grupo(gid: int, request: Request, usuario=Depends(actual), db: Session = Depends(get_db), settings=Depends(get_settings)):
    if usuario is None:
        return JSONResponse({"error": "Entra primero."}, status_code=401)
    p = propio(None, usuario, db, gid)
    if p is None:
        return JSONResponse({"error": "No encontrado."}, status_code=404)
    miembros = miembros_de(db, gid)
    db.info["memo_base"] = {}   # las tarjetas y las corridas leen el data.json base de cada miembro: una sola consulta de caché por persona
    try:
        res = grupos_resumen.resumen(db, miembros, _ahora_utc(request))
        from . import feed   # import tardío: feed usa este módulo
        f = feed.feed(db, usuario, settings.secret_key, por_pagina=CORRIDAS_GRUPO, solo="run_walk", grupo=gid)
    finally:
        db.info.pop("memo_base", None)
    nombres = {u.id: nombre_de(u) for _, u in miembros}
    fotos = con_foto(db, [u.id for _, u in miembros])
    semana = grupos_resumen.semana_monitos(miembros, res["tarjetas"], request.state.idioma, nombres, unidades.normalize(usuario.unidades))   # líneas de cada monito al abrir al grupo (docs/historial/PLAN_VIAJES.md H)
    # Blocked (or reported) people: totals above stay (shared group data); their faces, names, cards and news do not show to this person.
    ocultos = hidden_for(db, usuario.id).people
    miembros = [(m, u) for m, u in miembros if u.id not in ocultos]
    novedades = [n for n in res["novedades"] if n.get("usuario_id") not in ocultos]
    insignias = [{**i, "usuario_ids": [x for x in i["usuario_ids"] if x not in ocultos]} for i in res["insignias"]]
    insignias = [i for i in insignias if i["usuario_ids"]]
    salida = {"grupo": {"id": gid, "nombre": db.get(Grupo, gid).nombre}, "yo": usuario.id,
            "miembros": [{"usuario_id": u.id, "nombre": nombres[u.id],
                          "foto": f"/perfil/foto/{u.id}" if u.id in fotos else None,
                          "tarjeta": res["tarjetas"][u.id]}
                         for m, u in miembros],
            "total": res["total"], "insignias": insignias, "novedades": novedades,
            "emoji_cat": grupos_resumen.EMOJI_CATEGORIA, "admin_url": f"/grupos/{gid}", "admin": admin_de(p[0], p[1]),
            "viaje": _viaje().resumen(db, gid, admin_de(p[0], p[1]), request.state.idioma),
            "monitos": _viaje().monitos(db, gid, usuario.id, _viaje().hoy_de(request, db, usuario), semana),
            "corridas": {"items": f["items"], "siguiente": f["siguiente"], "emojis": f["emojis"]}}
    return salida


@router.get("/grupos/nuevo")
def nuevo_get(request: Request, usuario=Depends(actual), db: Session = Depends(get_db)):
    if usuario is None:
        return sin_sesion()
    return render(request, "grupo_nuevo.html", atleta=usuario, pref="", error=None, valor="")


@router.post("/grupos/nuevo")
def nuevo_post(request: Request, form=Depends(formulario), usuario=Depends(actual), db: Session = Depends(get_db)):
    if usuario is None:
        return sin_sesion()
    if not (usuario.nombre and usuario.apellido):   # same rule as joining: members see each other by name, never by e-mail
        return RedirectResponse("/perfil", 303)
    nombre = str(form.get("nombre", "")).strip()[:60]
    t = request.state.t
    if not nombre:
        return render(request, "grupo_nuevo.html", status=400, atleta=usuario, pref="", error=t("grupos.err_nombre"), valor="")
    if len(grupos_de(db, usuario.id)) >= MAX_GRUPOS:
        return render(request, "grupo_nuevo.html", status=400, atleta=usuario, pref="",
                      error=t("grupos.err_muchos", n=MAX_GRUPOS), valor=nombre)
    g = Grupo(nombre=nombre, creado_por=usuario.id)
    db.add(g)
    db.flush()
    db.add(MiembroGrupo(grupo_id=g.id, usuario_id=usuario.id, rol="admin"))
    db.commit()
    return RedirectResponse(f"/grupos/{g.id}", 303)


def _cerrado_a(db: Session, usuario: Usuario, grupo: Grupo) -> bool:
    """The demo group only takes `.test` accounts: no invite link can bring a real person into it."""
    return not auth.es_correo_prueba(usuario.correo) and es_demo(db, grupo.id)


def unir(request: Request, db: Session, usuario: Usuario, grupo: Grupo) -> str | None:
    """THE way into a group (invite link and accepted invitation share it): needs name and surname, room in the group (`MAX_MIEMBROS`) and
    fewer than `MAX_GRUPOS` groups; adds the member and starts the group's trip. Commits. Returns None, or `nombre` | `lleno` | `muchos`.
    The caller already checked the demo-group wall (`_cerrado_a`) and that the person is not a member."""
    if not (usuario.nombre and usuario.apellido):
        return "nombre"
    db.commit()   # nada retenido mientras se espera el turno
    with _TURNO_CUPO:   # dos entradas a la vez a un grupo casi lleno: cuenta y alta de una en una
        db.expire_all()
        if len(miembros_de(db, grupo.id)) >= MAX_MIEMBROS:
            return "lleno"
        if len(grupos_de(db, usuario.id)) >= MAX_GRUPOS:
            return "muchos"
        db.add(MiembroGrupo(grupo_id=grupo.id, usuario_id=usuario.id))
        db.flush()
        from . import chat   # aquí adentro: chat -> grupos
        vuelve = chat.era_miembro(db, grupo.id, usuario.id)   # rejoining a group they had left: «volvió», not «entró»
        chat.linea_de_membresia(db, grupo.id, usuario.id, "volvio" if vuelve else "entro")
        _viaje().entra(db, grupo.id, usuario.id, _viaje().hoy_de(request, db, usuario), request.app.state.reloj, nuevo=True, vuelve=vuelve)
        db.commit()
    _avisar_entrada(request, db, usuario, grupo)
    return None


def _avisar_entrada(request: Request, db: Session, usuario: Usuario, grupo: Grupo) -> None:
    """The group push the others receive when someone joins (the chat line is `chat.linea_de_membresia`, written in `unir`).
    Best effort: joining never fails because of it."""
    try:
        from . import avisos   # late: avisos imports this module
        avisos.entrada_grupo(db, request.app.state.settings, usuario, grupo, request.app.state.mandar_push)
    except Exception as e:   # noqa: BLE001
        log.warning("grupos: aviso de entrada (%s)", type(e).__name__)


def _liga_muerta(request: Request, usuario, token: str):
    """The «no existe o ya venció» page for someone signed in. It forgets the remembered link: otherwise Inicio keeps sending the person back
    to this dead page (a link that expired while they were signing up)."""
    resp = render(request, "grupo_unirse.html", status=404, atleta=usuario, pref="", estado="invalida", grupo=None, token=token, dias_liga=DIAS_LIGA)
    resp.delete_cookie(oauth.COOKIE_VOLVER, path="/")
    return resp


@router.get("/grupos/unirse/{token}")
def unirse_get(token: str, request: Request, usuario=Depends(actual), db: Session = Depends(get_db)):
    if usuario is None:   # remember the link: it survives sign-up and the first-start steps (web/oauth.py `LIGA_GRUPO`)
        if liga_vigente(db, token) is None:   # a dead link says so BEFORE the person signs up, and is not remembered
            return render(request, "grupo_unirse.html", status=404, atleta=None, pref="", estado="invalida", grupo=None, token=token, dias_liga=DIAS_LIGA)
        resp = RedirectResponse("/entrar", 303)
        ruta = f"/grupos/unirse/{token}"
        if oauth.LIGA_GRUPO.fullmatch(ruta):
            resp.set_cookie(oauth.COOKIE_VOLVER, ruta, max_age=1800, httponly=True, secure=request.app.state.settings.cookie_segura,
                            samesite="lax", path="/")
        return resp
    inv = liga_vigente(db, token)
    if inv is None:
        return _liga_muerta(request, usuario, token)
    grupo = db.get(Grupo, inv.grupo_id)
    if permisos.es_miembro(db, usuario, grupo.id):
        resp = RedirectResponse(f"/grupos/{grupo.id}", 303)
        resp.delete_cookie(oauth.COOKIE_VOLVER, path="/")
        return resp
    if _cerrado_a(db, usuario, grupo):
        return _liga_muerta(request, usuario, token)
    # a person who just signed up through THIS invitation (the cookie of the link, handed back by Inicio with `auto=1`) joins without a second
    # tap; people already signed in keep the «Unirme» page. The page of the group then says what is shared and how to stop it.
    if request.query_params.get("auto") == "1" and request.cookies.get(oauth.COOKIE_VOLVER) == f"/grupos/unirse/{token}":
        if unir(request, db, usuario, grupo) is None:
            resp = RedirectResponse(f"/grupos/{grupo.id}?entro=1", 303)
            resp.delete_cookie(oauth.COOKIE_VOLVER, path="/")
            return resp
    quien = invita_contexto.primer_nombre(db.get(Usuario, inv.creada_por)) if inv.creada_por else ""   # same rule as the sign-up landing
    resp = render(request, "grupo_unirse.html", atleta=usuario, pref="", estado="ok", grupo=grupo, token=token, quien=quien)
    resp.delete_cookie(oauth.COOKIE_VOLVER, path="/")
    return resp


@router.post("/grupos/unirse/{token}")
def unirse_post(token: str, request: Request, form=Depends(formulario), usuario=Depends(actual), db: Session = Depends(get_db)):
    if usuario is None:
        return sin_sesion()
    inv = liga_vigente(db, token)
    if inv is None:
        return render(request, "grupo_unirse.html", status=404, atleta=usuario, pref="", estado="invalida", grupo=None, token=token, dias_liga=DIAS_LIGA)
    grupo = db.get(Grupo, inv.grupo_id)
    if permisos.es_miembro(db, usuario, grupo.id):
        return RedirectResponse(f"/grupos/{grupo.id}", 303)
    if _cerrado_a(db, usuario, grupo):
        return render(request, "grupo_unirse.html", status=404, atleta=usuario, pref="", estado="invalida", grupo=None, token=token, dias_liga=DIAS_LIGA)

    def rechazo(estado):
        return render(request, "grupo_unirse.html", status=403, atleta=usuario, pref="", estado=estado, grupo=grupo, token=token,
                      max_miembros=MAX_MIEMBROS)
    problema = unir(request, db, usuario, grupo)
    if problema == "nombre":
        return RedirectResponse("/perfil", 303)
    if problema:
        return rechazo(problema)
    return RedirectResponse(f"/grupos/{grupo.id}", 303)


@router.get("/grupos/{gid}")
def ver(gid: int, request: Request, usuario=Depends(actual), db: Session = Depends(get_db), settings=Depends(get_settings)):
    if usuario is None:
        return sin_sesion()
    p = propio(request, usuario, db, gid)
    if p is None:
        return Response(status_code=404)
    return pagina(request, usuario, db, p[0], settings)


@router.post("/grupos/{gid}/invitar")
def invitar(gid: int, request: Request, form=Depends(formulario), usuario=Depends(actual), db: Session = Depends(get_db),
                  settings=Depends(get_settings)):
    if usuario is None:
        return sin_sesion()
    p = propio(request, usuario, db, gid)
    if p is None:
        return Response(status_code=404)
    token = nueva_liga(db, gid, usuario.id)
    db.commit()
    return pagina(request, usuario, db, p[0], settings, liga=token)


@router.post("/grupos/{gid}/pausar")
def pausar(gid: int, request: Request, form=Depends(formulario), usuario=Depends(actual), db: Session = Depends(get_db)):
    if usuario is None:
        return sin_sesion()
    p = propio(request, usuario, db, gid)
    if p is None:
        return Response(status_code=404)
    pausa = form.get("pausado") == "1"
    if pausa and not p[1].pausado:
        _viaje().cierra(db, gid, usuario.id)   # sus km quedan fijos (en gris) mientras está en pausa
        invitaciones_persona.cancelar(db, grupo_id=gid, de_id=usuario.id)   # pausing: what they sent from this group is withdrawn
    p[1].pausado = pausa
    if not pausa:
        _viaje().entra(db, gid, usuario.id, _viaje().hoy_de(request, db, usuario), request.app.state.reloj)   # vuelve a sumar desde hoy
    db.commit()
    return RedirectResponse(f"/grupos/{gid}", 303)


@router.post("/grupos/{gid}/nombre")
def renombrar(gid: int, request: Request, form=Depends(formulario), usuario=Depends(actual), db: Session = Depends(get_db),
              settings=Depends(get_settings)):
    """Cambiar el nombre del grupo: solo quien administra (los demás miembros, 403; quien no es miembro, 404)."""
    if usuario is None:
        return sin_sesion()
    p = propio(request, usuario, db, gid)
    if p is None:
        return Response(status_code=404)
    if not admin_de(p[0], p[1]):
        return Response(status_code=403)
    nombre = " ".join(str(form.get("nombre", "")).split())[:60]
    if not nombre:
        return pagina(request, usuario, db, p[0], settings, status=400, error=request.state.t("grupos.err_nombre"))
    if nombre != p[0].nombre:
        from . import chat   # inside: chat -> grupos
        chat.linea_de_membresia(db, gid, usuario.id, "renombro", {"nombre": nombre})
    p[0].nombre = nombre
    db.commit()
    return RedirectResponse(f"/grupos/{gid}?guardado=1", 303)


@router.post("/grupos/{gid}/salir")
def salir(gid: int, request: Request, form=Depends(formulario), usuario=Depends(actual), db: Session = Depends(get_db)):
    if usuario is None:
        return sin_sesion()
    if propio(request, usuario, db, gid) is None:
        return Response(status_code=404)
    ultima = db.scalar(select(sa.func.count()).select_from(MiembroGrupo).where(MiembroGrupo.grupo_id == gid)) == 1
    _salir(db, gid, usuario.id, linea=True, motivo="salio_solo" if ultima else "salio")   # the last one out deletes the group: the notice says so
    db.commit()
    return RedirectResponse("/grupos", 303)


@router.post("/grupos/{gid}/quitar/{uid}")
def quitar(gid: int, uid: int, request: Request, form=Depends(formulario), usuario=Depends(actual), db: Session = Depends(get_db)):
    if usuario is None:
        return sin_sesion()
    p = propio(request, usuario, db, gid)
    if p is None:
        return Response(status_code=404)
    if not admin_de(p[0], p[1]):
        return Response(status_code=403)
    if uid == usuario.id or not db.scalar(select(MiembroGrupo.id).where(MiembroGrupo.grupo_id == gid, MiembroGrupo.usuario_id == uid)):
        return Response(status_code=404)
    if p[0].creado_por == uid:
        return Response(status_code=403)   # the creator can't be removed
    _salir(db, gid, uid, linea=True, motivo="quitado")   # the chat says «X salió del grupo»: neutral, no blame
    anular_ligas(db, gid)
    db.commit()
    return RedirectResponse(f"/grupos/{gid}", 303)


@router.post("/grupos/{gid}/admin/{uid}")
def cambiar_admin(gid: int, uid: int, request: Request, form=Depends(formulario), usuario=Depends(actual), db: Session = Depends(get_db)):
    """An admin makes another member admin (`admin=1`) or takes it away (`admin=0`). 403 if the viewer isn't admin or the target is the
    creator (never demoted); 404 if the viewer or the target isn't in the group. The last admin can't be demoted."""
    if usuario is None:
        return sin_sesion()
    p = propio(request, usuario, db, gid)
    if p is None:
        return Response(status_code=404)
    if not admin_de(p[0], p[1]):
        return Response(status_code=403)
    objetivo = db.scalar(select(MiembroGrupo).where(MiembroGrupo.grupo_id == gid, MiembroGrupo.usuario_id == uid))
    if objetivo is None:
        return Response(status_code=404)
    hacer = form.get("admin") == "1"
    if not hacer:
        if p[0].creado_por == uid:
            return Response(status_code=403)
        if admin_de(p[0], objetivo) and sum(admin_de(p[0], m) for m, _ in miembros_de(db, gid)) <= 1:
            return Response(status_code=403)
    if hacer and not admin_de(p[0], objetivo):
        from . import chat   # aquí adentro: chat -> grupos
        chat.linea_de_membresia(db, gid, uid, "admin")
    objetivo.rol = "admin" if hacer else "miembro"
    db.commit()
    return RedirectResponse(f"/grupos/{gid}", 303)


def perfil_tiene_foto(db: Session, uid: int) -> bool:
    from .perfil import tiene_foto
    return tiene_foto(db, uid)


def con_foto(db: Session, ids) -> set[int]:
    from .perfil import con_foto as _con_foto
    return _con_foto(db, ids)
