"""Social S3: el feed de actividades de «Juntos» y las reacciones por actividad.

Sale del data.json ya calculado (y en caché) de cada persona: la misma fila de actividad del detalle del día del calendario
(`dashboard/build.actividades_del_dia`), así no hay una segunda lógica. Quién aparece lo decide `permisos`: comparten un grupo
(`puede_ver_social`) Y la persona comparte sus actividades (`puede_ver_actividades`), más las propias. Nunca sale el nombre que
Garmin le puso a la actividad, GPS, IDs de Garmin ni fecha de nacimiento: la clave de cada actividad es un HMAC con la SECRET_KEY.
"""
import hashlib
import hmac
import logging
from datetime import date, timedelta

import sqlalchemy as sa
from fastapi import APIRouter, Depends, Request
from fastapi.responses import JSONResponse
from sqlalchemy import select
from sqlalchemy.orm import Session

from dashboard import i18n
from dashboard.construir import actividades as actividades_json

from . import avisos, calculo, grupos, grupos_resumen, permisos, push
from .moderation.hidden import hidden_for
from .deps import actual, formulario, get_db, settings as get_settings
from .modelos import Comentario, MiembroGrupo, ReaccionActividad, Usuario, ahora

log = logging.getLogger("web.feed")

POR_PAGINA = 20
DIAS_ATRAS = 84            # el feed mira las últimas 12 semanas
MAX_PERSONAS = 60          # 5 grupos de 12 como tope: acota el trabajo por petición
MAX_POR_PERSONA = 120
EMOJIS = ("👏", "🔥", "💪", "🚀", "❤️", "😂", "🫡", "🏆")
MAX_REACCIONES_HORA = 60
MAX_COMENTARIO = 280
MAX_COMENTARIOS_VENTANA = 20      # por persona
VENTANA_COMENTARIOS = timedelta(minutes=10)
MAX_POR_ACTIVIDAD = 200
# Lo único del detalle de la actividad que sale al feed (nada de curvas ni ritmos por km).
CAMPOS_DETALLE = ("fc_max", "kcal", "desnivel_m", "te_etiqueta", "zonas", "ritmo_s", "vel_kmh", "cadencia")


def clave_actividad(secret: str, uid: int, fecha: str, cat: str, minutos, n: int) -> str:
    """Clave opaca y estable de una actividad: HMAC(SECRET_KEY, persona, día, tipo, minutos, n-ésima igual ese día)."""
    msg = f"{uid}|{fecha}|{cat}|{minutos}|{n}".encode()
    return hmac.new(secret.encode(), msg, hashlib.sha256).hexdigest()[:24]


def _visibles(db: Session, viewer: Usuario, ocultos: set[int] | None = None) -> tuple[list[Usuario], set[int]]:
    """(quiénes aparecen en el feed de `viewer`, de ellos a quiénes asiste como coach). Mismas reglas que
    `permisos.puede_ver_social` y `puede_ver_actividades`, pero en lote (`permisos.ve_social` y `atletas_de`). Sin quienes `viewer` reportó
    o bloqueó, ni quienes lo bloquearon (`moderation.hidden`): así ni ven ni reaccionan ni comentan lo del otro, ni le llega su aviso."""
    ocultos = hidden_for(db, viewer.id).people if ocultos is None else ocultos
    mios = select(MiembroGrupo.grupo_id).where(MiembroGrupo.usuario_id == viewer.id)
    filas = db.execute(select(MiembroGrupo.usuario_id, MiembroGrupo.pausado)
                       .where(MiembroGrupo.grupo_id.in_(mios), MiembroGrupo.usuario_id != viewer.id)).all()
    activos: dict[int, bool] = {}
    for uid, pausado in filas:
        activos[uid] = activos.get(uid, False) or not pausado
    ids = [uid for uid, ok in sorted(activos.items()) if ok and uid not in ocultos][:MAX_PERSONAS]
    por_id, coach = permisos.ve_social(db, viewer, ids), permisos.atletas_de(db, viewer, ids)
    out = [viewer] + [por_id[uid] for uid in ids if uid in por_id and (uid in coach or por_id[uid].compartir_actividades)]
    return out, coach


def duenos_visibles(db: Session, viewer: Usuario) -> list[Usuario]:
    """Quién aparece en el feed de `viewer`: él mismo y quienes comparten grupo con él, con `compartir_actividades` encendido
    (o de quienes es coach) y sin estar en pausa en todos los grupos que comparten."""
    return _visibles(db, viewer)[0]


def _emoji(cat: str, carrera: bool) -> str:
    if carrera:
        return "🏅"
    return "🏃" if cat == "run" else grupos_resumen.EMOJI_CATEGORIA.get(cat) or grupos_resumen.EMOJI_CATEGORIA["otra"]


def actividades_de(db: Session, dueno: Usuario, secret: str, con_plan: bool, datos: dict | None = None) -> list[dict]:
    """Actividades recientes de una persona, de la más nueva a la más vieja (su fila del calendario + clave opaca).
    `con_plan`: el que mira puede ver el plan de ella, y entonces sale «✓ sesión, semana N». `datos`: su data.json base ya calculado en esta petición."""
    try:
        data = datos if datos is not None else calculo.calcular_base(db, dueno)
    except Exception:   # sin ajustes, sin datos o data.json inválido: simplemente no aporta al feed
        log.info("feed: usuario %s sin data.json", dueno.id, exc_info=True)
        return []
    desde = (date.today() - timedelta(days=DIAS_ATRAS)).isoformat()
    vistas: dict = {}
    out = []
    for semana in data.get("semanas_hoy") or []:
        for dia in semana.get("dias") or []:
            if dia["fecha"] < desde:
                continue
            for idx, a in enumerate(dia.get("actividades") or []):
                k = (dia["fecha"], a["cat"], a["minutos"])
                vistas[k] = vistas.get(k, -1) + 1
                ses = a.get("sesion") if con_plan else None
                det = a.get("detalle") or {}
                out.append({
                    "clave": clave_actividad(secret, dueno.id, dia["fecha"], a["cat"], a["minutos"], vistas[k]),
                    "usuario_id": dueno.id, "fecha": dia["fecha"], "orden": idx, "cat": a["cat"], "tipo": a["nombre"],
                    "icono": a["icono"], "emoji": _emoji(a["cat"], a.get("carrera", False)), "carrera": bool(a.get("carrera")),
                    "minutos": a["minutos"], "km": a.get("km"), "fc_prom": a.get("fc_prom"), "manual": bool(a.get("manual")), "desde_app": bool(a.get("desde_app")), "_id": a.get("id"),
                    "esfuerzo": a.get("esfuerzo"), "rpe": a.get("rpe"), "trote": a.get("trote"),
                    "partes": [p["minutos"] for p in a.get("partes") or []],
                    "sesion": {"nombre": ses["nombre"], "n": semana.get("n")} if ses and semana.get("n") else None,
                    "detalle": {c: det.get(c) for c in CAMPOS_DETALLE}})
    out.sort(key=lambda x: (x["fecha"], x["orden"]), reverse=True)
    return out[:MAX_POR_PERSONA]


def _cursor(it: dict) -> str:
    return f'{it["fecha"]}~{it["orden"]}~{it["usuario_id"]}'


def _tras(it: dict, cursor: str | None) -> bool:
    if not cursor:
        return True
    try:
        f, o, u = cursor.split("~")
        return (it["fecha"], it["orden"], it["usuario_id"]) < (f, int(o), int(u))
    except ValueError:
        return True


def _nombres_visibles(db: Session, viewer: Usuario, ids: set[int]) -> dict[int, str]:
    """{id: nombre} de quienes `viewer` ve en lo social (él mismo o comparten grupo; sin borrados) y "" de los demás: la regla de
    `permisos.puede_ver_social`, con dos consultas para todos."""
    ve = permisos.ve_social(db, viewer, ids)
    return {i: grupos.nombre_de(ve[i]) if i in ve else "" for i in ids}


def reacciones_de(db: Session, viewer: Usuario, claves: list[str]) -> dict:
    """{clave: {emoji: {n, quienes [nombres de quienes el que mira ve en sus grupos], mia}}} (solo n >= 1), sin las reacciones de
    quienes `viewer` reportó o bloqueó (ni en la cuenta)."""
    if not claves:
        return {}
    ocultos = hidden_for(db, viewer.id).people
    filas = [r for r in db.scalars(select(ReaccionActividad).where(ReaccionActividad.clave.in_(claves)).order_by(ReaccionActividad.id)).all()
             if r.de_id not in ocultos]
    nombres = _nombres_visibles(db, viewer, {r.de_id for r in filas if r.emoji in EMOJIS})
    out: dict = {}
    for r in filas:
        if r.emoji not in EMOJIS:
            continue
        e = out.setdefault(r.clave, {}).setdefault(r.emoji, {"n": 0, "quienes": [], "mia": False})
        e["n"] += 1
        if nombres[r.de_id]:
            e["quienes"].append(nombres[r.de_id])
        e["mia"] = e["mia"] or r.de_id == viewer.id
    return {k: {e: v[e] for e in EMOJIS if e in v} for k, v in out.items()}


def conteo_comentarios(db: Session, claves: list[str], viewer_id: int | None = None) -> dict[str, int]:
    """Comments per activity key; with `viewer_id`, without what that person reported."""
    if not claves:
        return {}
    q = select(Comentario.clave, sa.func.count()).where(Comentario.clave.in_(claves))
    if viewer_id is not None:
        ocultos = hidden_for(db, viewer_id)
        if ocultos.comments:
            q = q.where(Comentario.id.not_in(ocultos.comments))
        if ocultos.people:
            q = q.where(Comentario.autor_id.not_in(ocultos.people))
    filas = db.execute(q.group_by(Comentario.clave)).all()
    return {k: n for k, n in filas}


def _comentario_json(db: Session, viewer: Usuario, c: Comentario, nombres: dict, admin_de: set) -> dict:
    """El nombre del autor sigue la regla de las reacciones: solo si el que mira lo ve en alguno de sus grupos (si no, vacío)."""
    if c.autor_id not in nombres:
        nombres[c.autor_id] = grupos.nombre_de(db.get(Usuario, c.autor_id)) if permisos.puede_ver_social(db, viewer, c.autor_id) else ""
    return {"id": c.id, "texto": c.texto, "creado": c.creado.isoformat(timespec="seconds"), "nombre": nombres[c.autor_id],
            "usuario_id": c.autor_id if nombres[c.autor_id] else None, "mia": c.autor_id == viewer.id,
            "puede_borrar": puede_borrar_comentario(db, viewer, c),
            "puede_reportar": c.autor_id != viewer.id and bool(nombres[c.autor_id])}


def puede_borrar_comentario(db: Session, quien: Usuario, c: Comentario) -> bool:
    """El autor, el dueño de la actividad, o un admin de algún grupo que contenga al dueño y al autor."""
    if quien.id in (c.autor_id, c.dueno_id):
        return True
    admin = select(MiembroGrupo.grupo_id).where(MiembroGrupo.usuario_id == quien.id, MiembroGrupo.rol == "admin")
    en = lambda uid: select(MiembroGrupo.grupo_id).where(MiembroGrupo.usuario_id == uid)  # noqa: E731
    return db.scalar(select(MiembroGrupo.id).where(MiembroGrupo.usuario_id == c.dueno_id, MiembroGrupo.grupo_id.in_(admin),
                                                   MiembroGrupo.grupo_id.in_(en(c.autor_id))).limit(1)) is not None


def comentarios_de(db: Session, viewer: Usuario, dueno_id: int, clave: str) -> dict:
    filas = db.scalars(select(Comentario).where(Comentario.clave == clave, Comentario.dueno_id == dueno_id)
                       .order_by(Comentario.id).limit(MAX_POR_ACTIVIDAD)).all()
    ocultos = hidden_for(db, viewer.id)
    filas = [c for c in filas if not ocultos.comment(c)]
    nombres: dict = {}
    return {"clave": clave, "n": len(filas), "comentarios": [_comentario_json(db, viewer, c, nombres, set()) for c in filas]}


def _del_grupo(db: Session, viewer: Usuario, grupo: int) -> set[int] | None:
    """Ids de quienes están en ese grupo y NO están en pausa en él; None si `viewer` no es miembro (404)."""
    filas = db.execute(select(MiembroGrupo.usuario_id, MiembroGrupo.pausado).where(MiembroGrupo.grupo_id == grupo)).all()
    if viewer.id not in {u for u, _ in filas}:
        return None
    return {u for u, pausado in filas if not pausado}


def feed(db: Session, viewer: Usuario, secret: str, *, antes: str | None = None, persona: int | None = None, por_pagina: int = POR_PAGINA,
         datos: dict | None = None, solo: str | None = None, grupo: int | None = None) -> dict | None:
    """`persona`: solo las actividades de esa persona (perfil), con la misma regla de quién se ve; una que no se ve sale vacía.
    `datos`: el data.json base de `persona` ya calculado en esta petición (el perfil lo calcula para sus tarjetas).
    `solo`: "run" deja solo corridas; "run_walk", corridas y caminatas (otro valor = todo). `grupo`: solo miembros de ese grupo sin pausa en él (quien mira incluido si
    comparte); None si quien mira no es miembro."""
    ocultos = hidden_for(db, viewer.id).people
    visibles, coach = _visibles(db, viewer, ocultos)
    cats = {"run": {"run"}, "run_walk": {"run", "caminar"}}.get(solo or "")
    if grupo is not None:
        activos = _del_grupo(db, viewer, grupo)
        if activos is None:
            return None
        visibles = [d for d in visibles if d.id in activos and (d.id != viewer.id or d.compartir_actividades)]
    duenos = [d for d in visibles if (persona is None or d.id == persona) and d.id not in ocultos]
    items: list[dict] = []
    for d in duenos:
        items += actividades_de(db, d, secret, d.id == viewer.id or d.id in coach or bool(d.compartir_plan),
                                datos if d.id == persona else None)
    items.sort(key=lambda x: (x["fecha"], x["orden"], x["usuario_id"]), reverse=True)
    if cats:
        items = [x for x in items if x["cat"] in cats]
    items = [x for x in items if _tras(x, antes)]
    pagina, hay_mas = items[:por_pagina], len(items) > por_pagina
    por_id = {d.id: d for d in duenos}
    con_foto = grupos.con_foto(db, {x["usuario_id"] for x in pagina})
    reac = reacciones_de(db, viewer, [x["clave"] for x in pagina])
    ncom = conteo_comentarios(db, [x["clave"] for x in pagina], viewer.id)
    salida = []
    idioma = push.idioma_de(viewer)
    for x in pagina:
        u = por_id[x["usuario_id"]]
        if x["cat"] == "run":   # the owner's data.json carries the type word in the owner's language: say it in the viewer's
            x = {**x, "tipo": i18n.t("motor.entreno.carrera" if x["carrera"] else "motor.entreno.run", idioma)}
        if x["cat"] in actividades_json.CATEGORIAS_BASE:   # the same for the default names of the other categories (a name the owner chose stays)
            x = {**x, "tipo": actividades_json.nombre_categoria(x["cat"], x["tipo"], idioma)}
        propia = u.id == viewer.id and x["manual"] and str(x.get("_id") or "").startswith("m")   # only the owner gets the way to edit or delete it
        salida.append({**{k: v for k, v in x.items() if k not in ("orden", "_id")}, **({"editar": f"/actividad/{x['_id'][1:]}"} if propia else {}),
                       "nombre": grupos.nombre_de(u),
                       "foto": f"/perfil/foto/{u.id}" if u.id in con_foto else None,
                       "mia": u.id == viewer.id, "reacciones": reac.get(x["clave"], {}),
                       "comentarios": ncom.get(x["clave"], 0)})
    return {"items": salida, "siguiente": _cursor(pagina[-1]) if hay_mas else None, "emojis": list(EMOJIS), "yo": viewer.id}

router = APIRouter()


@router.get("/api/juntos/feed")
def api_feed(antes: str | None = None, persona: int | None = None, solo: str | None = None, grupo: int | None = None, usuario=Depends(actual), db: Session = Depends(get_db),
             settings=Depends(get_settings)):
    if usuario is None:
        return JSONResponse({"error": "Entra primero."}, status_code=401)
    f = feed(db, usuario, settings.secret_key, antes=antes, persona=persona, solo=solo, grupo=grupo)
    return f if f is not None else JSONResponse({"error": "No encontrado."}, status_code=404)


@router.post("/api/juntos/reaccionar")
def api_reaccionar(request: Request, form=Depends(formulario), usuario=Depends(actual), db: Session = Depends(get_db), settings=Depends(get_settings)):
    if usuario is None:
        return JSONResponse({"error": "Entra primero."}, status_code=401)
    try:
        dueno_id = int(form.get("dueno", ""))
    except ValueError:
        return JSONResponse({"error": "No encontrado."}, status_code=404)
    clave, emoji = str(form.get("clave", "")), str(form.get("emoji", ""))
    dueno = next((d for d in duenos_visibles(db, usuario) if d.id == dueno_id), None)
    if dueno is None:
        return JSONResponse({"error": "No encontrado."}, status_code=404)
    mia = next((x for x in actividades_de(db, dueno, settings.secret_key, False) if x["clave"] == clave), None)
    if mia is None:
        return JSONResponse({"error": "No encontrado."}, status_code=404)
    if emoji not in EMOJIS:
        return JSONResponse({"error": "Emoji no válido."}, status_code=400)
    nueva = False
    previa = db.scalar(select(ReaccionActividad).where(ReaccionActividad.clave == clave, ReaccionActividad.dueno_id == dueno_id,
                                                       ReaccionActividad.de_id == usuario.id, ReaccionActividad.emoji == emoji))
    if previa is not None:
        db.delete(previa)
    else:
        recientes = db.scalar(select(sa.func.count()).select_from(ReaccionActividad).where(
            ReaccionActividad.de_id == usuario.id, ReaccionActividad.creada > ahora() - timedelta(hours=1)))
        if recientes >= MAX_REACCIONES_HORA:
            return JSONResponse({"error": "Demasiadas reacciones."}, status_code=429)
        db.add(ReaccionActividad(clave=clave, dueno_id=dueno_id, de_id=usuario.id, emoji=emoji))
        nueva = True
    db.commit()
    if nueva:   # N2: solo la reacción nueva avisa (quitar no); ya guardada, y si el aviso falla nada cambia
        avisos.reaccion(db, settings, usuario, dueno_id, clave, request.app.state.mandar_push)
    return {"clave": clave, "reacciones": reacciones_de(db, usuario, [clave]).get(clave, {})}


def _actividad(db, usuario, dueno_id, clave, settings):
    """Misma comprobación que las reacciones: la persona es visible para quien mira y esa actividad existe. None = 404."""
    dueno = next((d for d in duenos_visibles(db, usuario) if d.id == dueno_id), None)
    if dueno is None:
        return None
    return next((x for x in actividades_de(db, dueno, settings.secret_key, False) if x["clave"] == clave), None)

def _no_encontrado():
    return JSONResponse({"error": "No encontrado."}, status_code=404)


@router.get("/api/juntos/comentarios")
def api_comentarios(dueno: int = 0, clave: str = "", usuario=Depends(actual), db: Session = Depends(get_db),
                    settings=Depends(get_settings)):
    if usuario is None:
        return JSONResponse({"error": "Entra primero."}, status_code=401)
    if _actividad(db, usuario, dueno, clave, settings) is None:
        return _no_encontrado()
    return comentarios_de(db, usuario, dueno, clave)


@router.post("/api/juntos/comentar")
def api_comentar(request: Request, form=Depends(formulario), usuario=Depends(actual), db: Session = Depends(get_db), settings=Depends(get_settings)):
    if usuario is None:
        return JSONResponse({"error": "Entra primero."}, status_code=401)
    try:
        dueno_id = int(form.get("dueno", ""))
    except ValueError:
        return _no_encontrado()
    clave = str(form.get("clave", ""))
    if _actividad(db, usuario, dueno_id, clave, settings) is None:
        return _no_encontrado()
    texto = str(form.get("texto", "")).strip()
    if not texto:
        return JSONResponse({"error": "Escribe algo."}, status_code=400)
    if len(texto) > MAX_COMENTARIO:
        return JSONResponse({"error": "Máximo 280 caracteres."}, status_code=400)
    recientes = db.scalar(select(sa.func.count()).select_from(Comentario).where(
        Comentario.autor_id == usuario.id, Comentario.creado > ahora() - VENTANA_COMENTARIOS))
    if recientes >= MAX_COMENTARIOS_VENTANA:
        return JSONResponse({"error": "Demasiados comentarios. Espera unos minutos."}, status_code=429)
    db.add(Comentario(clave=clave, dueno_id=dueno_id, autor_id=usuario.id, texto=texto))
    db.commit()
    avisos.comentario(db, settings, usuario, dueno_id, clave, request.app.state.mandar_push)   # N2
    return comentarios_de(db, usuario, dueno_id, clave)


@router.post("/api/juntos/comentario/borrar")
def api_borrar_comentario(request: Request, form=Depends(formulario), usuario=Depends(actual), db: Session = Depends(get_db)):
    if usuario is None:
        return JSONResponse({"error": "Entra primero."}, status_code=401)
    try:
        c = db.get(Comentario, int(form.get("id", "")))
    except ValueError:
        c = None
    if c is None:
        return _no_encontrado()
    if not puede_borrar_comentario(db, usuario, c):
        # quien ni siquiera ve la actividad recibe 404 (no se entera de que el comentario existe); los demás, 403
        visible = any(d.id == c.dueno_id for d in duenos_visibles(db, usuario))
        return JSONResponse({"error": "No puedes borrarlo."}, status_code=403) if visible else _no_encontrado()
    dueno_id, clave = c.dueno_id, c.clave
    db.delete(c)
    db.commit()
    return comentarios_de(db, usuario, dueno_id, clave)
