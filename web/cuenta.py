"""F7a: descargar mis datos (ZIP de JSON) y borrar mi cuenta (todo, sin dejar filas; solo queda un registro anónimo)."""
import io
import json
import zipfile

import sqlalchemy as sa
from fastapi import APIRouter, Depends, Request
from fastapi.responses import RedirectResponse, Response
from sqlalchemy import select
from sqlalchemy.orm import Session

from . import auth, grupos, menciones, push, salidas, viaje_estado
from .deps import actual, formulario, get_db, render
from .sources import store as sources_store
from .modelos import (InvitacionPersona, Grupo, ActivityHeartRate, Bloqueo, RestingHeartRate, Noche, SourceDiagnostic, RutaSalida, ChatMensaje, ChatReaccion, ActividadManual, FotoPerfil, Logro, Ajustes, CacheData, Cambio, ClienteOAuth, CodigoOAuth, Coach, Consentimiento, DatoGarmin, InBody,
                      CodigoLogin, CorreoCuenta, PruebaCorreo, Invitacion, LigaLogin, Plan, Sesion, CuentaBorrada, Subida, TokenOAuth, Usuario, Fusion, AvisoOculto, SalidaGrupo, Sincronizacion,
                      NotificacionApagada, NotificacionEnviada, SuscripcionPush, Dispositivo, ConexionFuente, Lectura, LecturaInbody, FormatoVisto, PasoLugar, Premio, PremioKm, Reporte, Sello, UsoDiario, VestuarioPuesto, Viaje, ViajeTramo)

PALABRA = "BORRAR"


def _fecha(d):
    return d.isoformat(timespec="seconds") if d else None


def datos_de(db: Session, u: Usuario) -> dict[str, object]:
    """Todo lo que pertenece a la persona, y nada de otra (sin hashes ni ids de otras personas)."""
    ajustes, plan = db.get(Ajustes, u.id), db.get(Plan, u.id)
    coaches = db.scalars(select(Coach).where(Coach.atleta_id == u.id).order_by(Coach.creado)).all()
    atletas = db.scalars(select(Coach).where(Coach.coach_id == u.id).order_by(Coach.creado)).all()
    conex = db.execute(select(TokenOAuth, ClienteOAuth.nombre).join(ClienteOAuth, ClienteOAuth.client_id == TokenOAuth.client_id)
                       .where(TokenOAuth.usuario_id == u.id).order_by(TokenOAuth.creado)).all()
    foto = db.get(FotoPerfil, u.id)
    return {
        "cuenta.json": {"correo": u.correo, "correos_extra": [c.correo for c in db.scalars(select(CorreoCuenta).where(CorreoCuenta.usuario_id == u.id).order_by(CorreoCuenta.id))], "apodo": u.apodo, "usuario": u.usuario, "buscable_por_nombre": bool(u.buscable_por_nombre), "nombre": u.nombre, "apellido": u.apellido,
                        "foto": "foto_perfil.webp" if foto else None, "repo": u.repo, "sensor": u.sensor, "creado": _fecha(u.creado),
                        "ve_sistema_de_diseno": bool(u.ve_diseno), "viajes_en_orden_prueba": bool(u.viajes_en_orden), "letra": u.letra, "unidades": u.unidades, "apple_ligada": bool(u.apple_sub),
                        "reglas_aceptadas": _fecha(u.reglas_aceptadas), "reglas_version": u.reglas_version},
        "uniones_de_cuentas.json": [{"fecha": _fecha(f.creado), "metodo": f.metodo, "deshecha": _fecha(f.deshecha_en),
                                     "correo_de_la_otra_cuenta": f.movido.get("correo_principal", {}).get("original")}
                                    for f in db.scalars(select(Fusion).where(Fusion.queda_id == u.id).order_by(Fusion.id))],
        "ajustes.json": ajustes.config if ajustes else None,
        "plan.json": plan.plan if plan else None,
        "inbody.json": [{"fecha": i.fecha, **i.valores} for i in
                        db.scalars(select(InBody).where(InBody.usuario_id == u.id).order_by(InBody.fecha))],
        "datos_garmin.json": [{"tipo": d.tipo, "clave": d.clave, "contenido": d.contenido} for d in
                              db.scalars(select(DatoGarmin).where(DatoGarmin.usuario_id == u.id).order_by(DatoGarmin.id))],
        "actividades_manuales.json": [{"fecha": a.fecha.isoformat(), "tipo": a.tipo, "distancia_m": a.distancia_m,
                                       "duracion_s": a.duracion_s, "esfuerzo": a.esfuerzo, "fc_prom": a.fc_prom, "nota": a.nota, "sesion": a.sesion,
                                       "origen": a.origen, "source_id": a.source_id, "fc_max": a.fc_max, "inicio": _fecha(a.inicio) if a.inicio else None, "fin": _fecha(a.fin) if a.fin else None, "oculta": a.oculta,
                                       "creada": _fecha(a.creada), "actualizada": _fecha(a.actualizada)}
                                      for a in db.scalars(select(ActividadManual).where(ActividadManual.usuario_id == u.id)
                                                          .order_by(ActividadManual.fecha, ActividadManual.id))],
        "rutas_salida.json": [{"salida_id": a.salida_id, "fecha": a.fecha.isoformat(), "puntos": r.puntos}
                              for r, a in db.execute(select(RutaSalida, ActividadManual).join(ActividadManual, ActividadManual.id == RutaSalida.actividad_id)
                                                     .where(ActividadManual.usuario_id == u.id).order_by(ActividadManual.id))],
        "frecuencia_cardiaca_actividades.json": [{"fuente": a.origen, "source_id": a.source_id, "fecha": a.fecha.isoformat(), "muestras": h.samples}
                                                 for h, a in db.execute(select(ActivityHeartRate, ActividadManual).join(ActividadManual, ActividadManual.id == ActivityHeartRate.actividad_id)
                                                                        .where(ActividadManual.usuario_id == u.id).order_by(ActividadManual.id))],
        "frecuencia_cardiaca_reposo.json": [{"fecha": r.fecha.isoformat(), "bpm": r.bpm, "fuente": r.fuente} for r in
                                            db.scalars(select(RestingHeartRate).where(RestingHeartRate.usuario_id == u.id).order_by(RestingHeartRate.fecha))],
        "sueno_y_hrv.json": [{"fecha": n.fecha.isoformat(), "dormido_s": n.dormido_s, "profundo_s": n.profundo_s, "ligero_s": n.ligero_s,
                              "rem_s": n.rem_s, "despierto_s": n.despierto_s, "vfc_ms": n.vfc_ms, "vfc_tipo": n.vfc_tipo,
                              "fuente": n.fuente, "app": n.app}
                             for n in db.scalars(select(Noche).where(Noche.usuario_id == u.id).order_by(Noche.fecha))],
        "diagnosticos_fuentes.json": [{"fuente": d.fuente, "datos": d.datos, "fecha": _fecha(d.creado)} for d in sources_store.diagnostics_of(db, u.id)],
        "historial_cambios.json": [{"fecha": _fecha(c.fecha), "via": c.via, "hecho_por_ti": c.autor_id == u.id,
                                    "descripcion": c.descripcion, "antes": c.antes, "despues": c.despues}
                                   for c in db.scalars(select(Cambio).where(Cambio.atleta_id == u.id).order_by(Cambio.id))],
        "logros.json": [{"tipo": g.tipo, "clave": g.clave, "fecha": g.fecha.isoformat(), "detalle": g.detalle}
                        for g in db.scalars(select(Logro).where(Logro.usuario_id == u.id).order_by(Logro.tipo, Logro.clave))],
        "consentimientos.json": [{"version_aviso": c.version_aviso, "fecha": _fecha(c.fecha)} for c in
                                 db.scalars(select(Consentimiento).where(Consentimiento.usuario_id == u.id))],
        "accesos_coach.json": {"coaches_con_acceso_a_tus_datos": [{"desde": _fecha(c.creado)} for c in coaches],
                               "personas_cuyos_datos_ves_como_coach": [{"desde": _fecha(c.creado)} for c in atletas]},
        "notificaciones.json": {"preferencia": push.estado(u),   # sin_elegir | encendidas | apagadas
                                "apagadas": [n.tipo for n in db.scalars(select(NotificacionApagada).where(NotificacionApagada.usuario_id == u.id)
                                                                         .order_by(NotificacionApagada.tipo))],
                                "dispositivos": [{"desde": _fecha(s.creada)} for s in
                                                 db.scalars(select(SuscripcionPush).where(SuscripcionPush.usuario_id == u.id).order_by(SuscripcionPush.creada))]},
        "conexiones_fuente.json": [{"creada": _fecha(c.created_at), "ultimo_uso": _fecha(c.last_used_at), "revocada": _fecha(c.revoked_at)} for c in
                                   db.scalars(select(ConexionFuente).where(ConexionFuente.usuario_id == u.id).order_by(ConexionFuente.id))],
        "lecturas.json": [{"articulo": l.articulo, "leida": l.leida, "fecha": _fecha(l.fecha)} for l in
                          db.scalars(select(Lectura).where(Lectura.usuario_id == u.id).order_by(Lectura.articulo))],
        "lecturas_inbody.json": [{"fecha": _fecha(l.creada)} for l in
                                 db.scalars(select(LecturaInbody).where(LecturaInbody.usuario_id == u.id).order_by(LecturaInbody.id))],
        "formatos_vistos.json": [{"tipo": f.tipo, "modelo_leido": f.modelo_leido, "encabezados": f.encabezados, "veces": f.veces,
                                  "primera": _fecha(f.primera), "ultima": _fecha(f.ultima)}
                                 for f in db.scalars(select(FormatoVisto).where(FormatoVisto.usuario_id == u.id).order_by(FormatoVisto.id))],
        "chat.json": {"mensajes": [{"grupo": c.grupo_id, "texto": menciones.legible(db, c.grupo_id, c.texto, push.idioma_de(u)), "fecha": _fecha(c.creado),
                                    "foto": None if c.foto_ancho is None else {"ancho": c.foto_ancho, "alto": c.foto_alto}} for c in
                                   db.scalars(select(ChatMensaje).where(ChatMensaje.autor_id == u.id, ChatMensaje.tipo == "persona",
                                                                        ChatMensaje.borrado.is_(False)).order_by(ChatMensaje.id))],
                      "reacciones": [{"mensaje": r.mensaje_id, "emoji": r.emoji, "fecha": _fecha(r.creada)} for r in
                                     db.scalars(select(ChatReaccion).where(ChatReaccion.usuario_id == u.id).order_by(ChatReaccion.id))]},
        "reportes.json": [{"tipo": r.tipo, "motivo": r.motivo, "nota": r.nota, "fecha": _fecha(r.creado), "estado": r.estado} for r in
                          db.scalars(select(Reporte).where(Reporte.reportante_id == u.id).order_by(Reporte.id))],
        "bloqueos.json": [{"persona": grupos.nombre_de(b), "fecha": _fecha(f)} for b, f in
                          db.execute(select(Usuario, Bloqueo.creado).join(Bloqueo, Bloqueo.bloqueado_id == Usuario.id)
                                     .where(Bloqueo.bloqueador_id == u.id, Usuario.borrado.is_(None)).order_by(Bloqueo.id))],   # your own blocks only
        "invitaciones.json": _invitaciones(db, u),
        "viaje.json": _viaje_json(db, u),
        "uso.json": _uso(db, u),
        "conexiones_ia.json": [{"nombre": n, "creada": _fecha(t.creado), "ultimo_uso": _fecha(t.ultimo_uso)} for t, n in conex],
    }


def _viaje_json(db: Session, u: Usuario) -> dict:
    """Tu viaje (km por tramo, sellos y fechas de paso por cada lugar; nunca actividades) para la descarga de datos."""
    viaje = db.scalar(select(Viaje).where(Viaje.usuario_id == u.id))
    tramos = db.scalars(select(ViajeTramo).where(ViajeTramo.usuario_id == u.id).order_by(ViajeTramo.id))
    return {"viaje": None if viaje is None else {"pais": viaje.pais, "ruta": viaje.ruta, "desde": viaje.desde.isoformat(),
                                               "ruta_abandonada": bool(viaje.abandonado), "sentido": viaje_estado.sentido_de(viaje)},
            "tramos": [{"ruta": t.ruta, "desde": t.desde.isoformat(), "descuento_km": t.descuento_km, "previo_km": t.previo_km,
                        "km_fijo": t.km_fijo, "km_ruta": t.km_ruta,
                        "cerrado": t.cerrado, "sentido": viaje_estado.sentido_de(t)} for t in tramos],
            "sellos": [{"pais": x.pais, "ruta": x.ruta, "origen": x.clave, "grupo": x.grupo_nombre, "fecha": x.fecha.isoformat(),
                        "idas": x.idas, "regresos": x.regresos, "de_paso": bool(x.de_paso)}
                       for x in db.scalars(select(Sello).where(Sello.usuario_id == u.id).order_by(Sello.fecha, Sello.id))],
            "lugares": [{"pais": x.pais, "ruta": x.ruta, "origen": x.clave, "lugar": x.lugar, "fecha": x.fecha.isoformat()}
                        for x in db.scalars(select(PasoLugar).where(PasoLugar.usuario_id == u.id).order_by(PasoLugar.fecha, PasoLugar.id))],
            "vestuario_puesto": [{"zona": x.zona, "ranura": x.ranura, "cosa": x.cosa, "ultima": x.ultima}
                                 for x in db.scalars(select(VestuarioPuesto).where(VestuarioPuesto.usuario_id == u.id).order_by(VestuarioPuesto.id))],
            "premios": [{"zona": x.zona, "clave": x.clave, "fecha": x.fecha.isoformat(), "eleccion": x.eleccion}
                        for x in db.scalars(select(Premio).where(Premio.usuario_id == u.id, Premio.zona != "_").order_by(Premio.id))],
            "premios_km": [{"zona": x.zona, "grupo": x.grupo_id is not None, "km": x.km}
                           for x in db.scalars(select(PremioKm).where(PremioKm.usuario_id == u.id).order_by(PremioKm.id))]}


def _invitaciones(db: Session, u: Usuario) -> dict:
    """Group invitations sent or received by search (state and dates), for the data download."""
    def filas(donde, otro_col):
        return [{"grupo": g.nombre, "persona": grupos.nombre_de(o), "estado": i.estado, "creada": _fecha(i.creada), "respondida": _fecha(i.respondida), "vence": _fecha(i.vence)}
                for i, g, o in db.execute(select(InvitacionPersona, Grupo, Usuario).join(Grupo, Grupo.id == InvitacionPersona.grupo_id)
                                          .join(Usuario, Usuario.id == otro_col).where(donde).order_by(InvitacionPersona.id))]
    return {"enviadas": filas(InvitacionPersona.de_id == u.id, InvitacionPersona.para_id),
            "recibidas": filas(InvitacionPersona.para_id == u.id, InvitacionPersona.de_id)}


def _uso(db: Session, u: Usuario) -> list[dict]:
    """Cuántas veces al día abrió la app, entró a cada pantalla o tocó una notificación (90 días), para la descarga de datos."""
    return [{"dia": x.dia.isoformat(), "evento": x.evento, "veces": x.veces}
            for x in db.scalars(select(UsoDiario).where(UsoDiario.usuario_id == u.id).order_by(UsoDiario.dia, UsoDiario.evento))]


def zip_de(db: Session, u: Usuario) -> bytes:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        for nombre, contenido in datos_de(db, u).items():
            z.writestr(nombre, json.dumps(contenido, ensure_ascii=False, indent=2, default=str))
        foto = db.get(FotoPerfil, u.id)
        if foto is not None:
            z.writestr("foto_perfil.webp", foto.contenido)
    return buf.getvalue()


def borrar_cuenta(db: Session, u: Usuario, registrar: bool = True) -> None:
    """Borra todas las filas de la persona (Coach en ambos sentidos, OAuth, sesiones, ligas, invitaciones...) y deja
    solo un registro anónimo con la fecha."""
    uid = u.id
    for otra in db.scalars(select(Usuario).where(Usuario.fusionada_en == uid)).all():   # accounts merged into this one go with it (no orphan data)
        borrar_cuenta(db, otra, registrar=False)
    db.execute(sa.update(Usuario).where(Usuario.fusionada_en == uid).values(fusionada_en=None))
    db.execute(sa.delete(Fusion).where(sa.or_(Fusion.queda_id == uid, Fusion.absorbida_id == uid)))
    db.execute(sa.update(Cambio).where(Cambio.autor_id == uid).values(autor_id=None))   # lo que hizo en datos de otros queda sin autor
    db.execute(sa.update(Invitacion).where(Invitacion.usada_por == uid).values(usada_por=None))
    db.execute(sa.delete(CodigoOAuth).where(CodigoOAuth.usuario_id == uid))
    db.execute(sa.delete(TokenOAuth).where(TokenOAuth.usuario_id == uid))
    db.execute(sa.delete(Coach).where(sa.or_(Coach.atleta_id == uid, Coach.coach_id == uid)))
    db.execute(sa.delete(Cambio).where(Cambio.atleta_id == uid))
    grupos.quitar_de_todos(db, uid)
    viaje_estado.borrar_viaje(db, uid)
    db.execute(sa.delete(Invitacion).where(Invitacion.creada_por == uid))
    db.execute(sa.update(Reporte).where(Reporte.resuelto_por == uid).values(resuelto_por=None))
    db.execute(sa.delete(Bloqueo).where(sa.or_(Bloqueo.bloqueador_id == uid, Bloqueo.bloqueado_id == uid)))   # both directions
    db.execute(sa.delete(Reporte).where(sa.or_(Reporte.reportante_id == uid, Reporte.reportado_id == uid)))   # made by the person, or about them
    salidas.borrar_rutas_de(db, uid)
    for modelo in (CorreoCuenta, PruebaCorreo, CacheData, LigaLogin, CodigoLogin, Sesion, Consentimiento, DatoGarmin, FotoPerfil, Subida, Ajustes, Plan, InBody, ActividadManual,
                   AvisoOculto, SalidaGrupo, Sincronizacion, Logro, SuscripcionPush, Dispositivo, ConexionFuente, NotificacionApagada, NotificacionEnviada, Lectura, LecturaInbody, FormatoVisto, VestuarioPuesto, Premio, PremioKm, UsoDiario, RestingHeartRate, Noche, SourceDiagnostic):
        db.execute(sa.delete(modelo).where(modelo.usuario_id == uid))
    db.delete(u)
    if registrar:   # `cuentas_borradas` cuenta personas que se fueron; las que nunca entraron (limpieza) no cuentan
        db.add(CuentaBorrada())
    db.commit()

router = APIRouter()


def _lo_que_tiene(db: Session, u: Usuario) -> dict:
    """Which optional lines the delete text shows: the GitHub copy only for who has one, the coach / AI line only for who has a link."""
    con_coach = db.scalar(select(Coach.id).where(sa.or_(Coach.atleta_id == u.id, Coach.coach_id == u.id)).limit(1)) is not None
    con_ia = db.scalar(select(TokenOAuth.id).where(TokenOAuth.usuario_id == u.id).limit(1)) is not None
    return {"con_github": bool(u.repo or u.repo_id), "con_coach": con_coach or con_ia}


@router.get("/privacidad/mis-datos")
def mis_datos(request: Request, usuario=Depends(actual), db: Session = Depends(get_db)):
    if usuario is None:
        return RedirectResponse("/entrar", 303)
    return render(request, "mis_datos.html", atleta=usuario, pref="", palabra=PALABRA, **_lo_que_tiene(db, usuario))


@router.get("/privacidad/mis-datos/descargar")
def descargar(usuario=Depends(actual), db: Session = Depends(get_db)):
    if usuario is None:
        return RedirectResponse("/entrar", 303)
    return Response(zip_de(db, usuario), media_type="application/zip",
                    headers={"Content-Disposition": 'attachment; filename="mis-datos-ahi-la-llevas.zip"'})


@router.post("/privacidad/mis-datos/borrar")
def borrar(request: Request, form=Depends(formulario), usuario=Depends(actual), db: Session = Depends(get_db)):
    if usuario is None:
        return RedirectResponse("/entrar", 303)
    if usuario.fusionada_en is not None:   # a merged account cannot sign in; never offered
        return RedirectResponse("/entrar", 303)
    if str(form.get("confirmar", "")).strip() != PALABRA:
        return render(request, "mis_datos.html", status=400, atleta=usuario, pref="", palabra=PALABRA, **_lo_que_tiene(db, usuario),
                      error=request.state.t("err.palabra", palabra=PALABRA))
    uid = usuario.id
    borrar_cuenta(db, usuario)
    request.app.state.memoria_idioma.olvidar_persona(uid)
    resp = render(request, "cuenta_borrada.html", sin_sesion=True)   # la página borra la copia de data.json (actualizar.js)
    resp.delete_cookie(auth.COOKIE_SESION, path="/")
    resp.headers["Clear-Site-Data"] = '"cache"'   # solo la caché HTTP (ver `salir` en entrada.py)
    return resp
