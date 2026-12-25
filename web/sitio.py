"""El sitio: inicio, `data.json` por persona, el sitio del coach (`/a/<id>/`), textos i18n, fuentes, el catálogo de diseño y
los archivos estáticos de `site/`. Va al final del orden: `/{archivo}` atiende lo que no atendió ninguna otra ruta."""
import json
import logging
import re
import secrets
from datetime import timezone
from html import escape

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse, RedirectResponse, Response
from markupsafe import Markup
from sqlalchemy import select

from dashboard import i18n
from dashboard.ajustes import ConfigError
from viaje import catalogo_vestuario, ciudades

from . import ROOT, app_nativa, auth, calculo, hora, oauth, onboarding, primer_inicio, push, sync_web, version, watch_warnings
from .admin import es_admin, ve_diseno
from .deps import actual, formulario, get_db, render
from .modelos import AvisoOculto, Usuario
from .permisos import puede_editar, puede_ver
from .privacidad import VERSION_AVISO

log = logging.getLogger("web")
router = APIRouter()
SITE = ROOT / "site"
# Archivos del sitio que se sirven tal cual. `data.json` NO está aquí a propósito: sale de /data.json, por usuario.
# `catalogo.html` tampoco está aquí: solo sale por /diseno, para el admin y quien tenga su permiso.
ESTATICOS_SITE = {"base.js": "text/javascript", "app.js": "text/javascript", "notif.js": "text/javascript", "charts.js": "text/javascript",
                  "iconos.js": "text/javascript", "componentes.js": "text/javascript",
                  "componentes_nav.js": "text/javascript", "componentes_datos.js": "text/javascript", "componentes_grupo.js": "text/javascript", "componentes_chat.js": "text/javascript",
                  "arte.js": "text/javascript", "celebraciones.js": "text/javascript", "celebra_hoy.js": "text/javascript", "actualizar.js": "text/javascript", "franja.js": "text/javascript", "vista_comun.js": "text/javascript", "vista_plan.js": "text/javascript", "vista_progreso.js": "text/javascript", "vista_semanas.js": "text/javascript", "vista_grupo.js": "text/javascript", "vista_chat.js": "text/javascript", "vista_feed.js": "text/javascript", "vista_actividades.js": "text/javascript", "vista_sueno.js": "text/javascript", "vista_viajes.js": "text/javascript", "vistas.js": "text/javascript", "viaje.js": "text/javascript", "viaje_mapa.js": "text/javascript", "mapa_vida.js": "text/javascript", "mapa_vida_yucatan.js": "text/javascript", "mapa_vida_holanda.js": "text/javascript", "mapa_vida_camino_primitivo.js": "text/javascript", "mapa_camara.js": "text/javascript", "viaje_pasaporte.js": "text/javascript", "viaje_orden.js": "text/javascript", "viaje_dibujos.js": "text/javascript", "viaje_hoy.js": "text/javascript", "vestuario.js": "text/javascript", "vista_monito.js": "text/javascript", "monito_salida.js": "text/javascript", "monito_salida.html": "text/html", "corredor.js": "text/javascript", "bailes.js": "text/javascript", "mascotas.js": "text/javascript", "escenas.js": "text/javascript", "escenas_yucatan.js": "text/javascript", "escenas_holanda.js": "text/javascript", "escenas_camino_primitivo.js": "text/javascript", "escenas_baja_california.js": "text/javascript", "tema.js": "text/javascript", "detalles.js": "text/javascript", "pronto.js": "text/javascript", "errores.js": "text/javascript", "uso.js": "text/javascript", "catalogo.js": "text/javascript",
                  "styles.css": "text/css", "viaje.css": "text/css", "tokens.css": "text/css", "componentes.css": "text/css",
                  "sw.js": "text/javascript", "manifest.webmanifest": "application/manifest+json",
                  "icono-192.png": "image/png", "icono-512.png": "image/png", "icono-maskable-512.png": "image/png",
                  "icono-aviso.png": "image/png", "favicon-32.png": "image/png", "favicon.svg": "image/svg+xml",
                  "logo.svg": "image/svg+xml", "logo-carga.svg": "image/svg+xml",
                  "logo-suelto.svg": "image/svg+xml", "logo-carga-suelto.svg": "image/svg+xml",
                  "apple-touch-icon.png": "image/png", "dibujo-github.svg": "image/svg+xml",
                  "google5818f826513bb1cf.html": "text/html"}   # Google Search Console ownership (Play developer website); keep it
FUENTES = {"Lexend-latin.woff2"}
_PREFIJOS_ESTATICOS = ("/estaticos/", "/fuentes/", "/i18n/")
_TEXTO = (".js", ".css", ".svg", ".webmanifest", ".json")
_RUTA_I18N_COACH = re.compile(r"^/a/\d+/i18n/[^/]+\.json$")
_RUTA_DATA_COACH = re.compile(r"^/a/\d+/data\.json$")


def es_estatico(ruta: str) -> bool:
    """Rutas que no necesitan saber quién eres (ni tocar la base): archivos de `site/`, estáticos, fuentes, textos y /salud."""
    return (ruta == "/salud" or ruta.startswith(_PREFIJOS_ESTATICOS) or ruta[1:] in ESTATICOS_SITE
            or bool(_RUTA_I18N_COACH.match(ruta)))


def es_comprimible(ruta: str) -> bool:
    """Rutas que se sirven con gzip: texto de estáticos, textos i18n y data.json. Nunca páginas HTML (CSRF, BREACH),
    /mcp, /oauth, /api, fuentes ni imágenes."""
    if ruta == "/data.json" or _RUTA_DATA_COACH.match(ruta) or _RUTA_I18N_COACH.match(ruta):
        return True
    if ruta.startswith("/i18n/") or ruta.startswith("/estaticos/"):
        return ruta.endswith(_TEXTO)
    return ruta[1:] in ESTATICOS_SITE and ruta.endswith(_TEXTO)


def negritas(texto) -> Markup:
    """Escapa el texto y convierte **x** en <strong>x</strong> (para los textos de i18n que llevan negritas)."""
    return Markup(re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", str(escape(texto))))


def barra_prueba(correo: str, idioma: str) -> str:
    """Franja fija de las cuentas de prueba, con su correo y «Salir»: para no confundirlas con la propia."""
    return (f'<div id="barra-prueba"><div class="barra-coach" role="status"><span>{escape(i18n.t("prueba.barra", idioma, correo=correo))}</span>'
            f'<a href="/salir">{escape(i18n.t("prueba.salir", idioma))}</a></div></div>')


def dialogo_aviso(request: Request, csrf: str) -> str:
    """El aviso de privacidad cambió: diálogo sobre Hoy para aceptar la versión nueva."""
    return request.app.state.plantillas.get_template("_aviso_nuevo.html").render(t=request.state.t, csrf=csrf, version=VERSION_AVISO)


def pie_sitio(idioma: str, csrf: str = "", ruta: str = "/") -> str:
    """Pie y registro del service worker que la web agrega al sitio, en el idioma de quien lo ve."""
    opciones = "".join(
        f'<option value="{c}" lang="{c}"{" selected" if c == idioma else ""}>{i18n.t("idioma." + c, idioma)}</option>' for c in ("es", "en"))
    form = (f'<form class="pie-idioma" method="post" action="/idioma"><input type="hidden" name="csrf" value="{escape(csrf, quote=True)}">'
            f'<input type="hidden" name="siguiente" value="{escape(ruta, quote=True)}">'
            f'<label for="pie-idioma-sel" class="sr">{i18n.t("idioma.titulo", idioma)}</label>'
            f'<svg class="ico-svg" viewBox="0 0 24 24" width="16" height="16" aria-hidden="true" focusable="false" fill="none" stroke="currentColor" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="8.5"/><path d="M3.5 12h17"/><path d="M12 3.5c2.4 2.4 3.6 5.2 3.6 8.5s-1.2 6.1-3.6 8.5c-2.4-2.4-3.6-5.2-3.6-8.5S9.6 5.9 12 3.5z"/></svg><select id="pie-idioma-sel" name="idioma">{opciones}</select>'
            f'<noscript><button type="submit">{i18n.t("idioma.guardar", idioma)}</button></noscript></form>') if csrf else ""
    v = version.version_app()
    version_html = f' · <span class="pie-version"><button type="button" data-version-app>{v}</button></span>' if v else ""
    return (f'<footer class="pie"><p>{i18n.t("pie.consejo", idioma)}</p>'
            f'<div class="pie-fila">{form}<p><a href="/privacidad">{i18n.t("pie.privacidad", idioma)}</a> · <a href="/reglas">{i18n.t("pie.reglas", idioma)}</a>{version_html}</p></div></footer>'
            f'<script src="{version.con_version("/actualizar.js")}" data-texto="{i18n.t("sitio.version_nueva", idioma)}" data-accion="{i18n.t("sitio.version_actualizar", idioma)}" '
            f'data-cuerpo="{i18n.t("sitio.version_cuerpo", idioma)}" data-luego="{i18n.t("sitio.version_luego", idioma)}" '
            f'data-actualizando="{i18n.t("sitio.version_actualizando", idioma)}" data-cuerpo-v="{i18n.t("sitio.version_cuerpo_v", idioma)}" '
            f'data-accion-v="{i18n.t("sitio.version_actualizar_v", idioma)}" data-buscando="{i18n.t("sitio.version_buscando", idioma)}" '
            f'data-al-dia="{i18n.t("sitio.version_al_dia", idioma)}"></script>'
            f'<script src="{version.con_version("/franja.js")}" data-campo="{escape(csrf, quote=True)}" data-solicitando="{escape(i18n.t("sync.solicitando", idioma), quote=True)}" data-fallo="{escape(i18n.t("sync.solicitud_error", idioma), quote=True)}"></script>')


@router.get("/instalar")
def instalar(request: Request, siguiente: str = "/"):
    if app_nativa.es_app(request):   # already inside the native app: nothing to install, go straight on
        return RedirectResponse(oauth.ruta_relativa(siguiente), 303)
    return render(request, "instalar.html", siguiente=oauth.ruta_relativa(siguiente))

@router.get("/")
def inicio(request: Request, usuario=Depends(actual), db=Depends(get_db)):
    if usuario is None:
        if app_nativa.es_app(request):   # the native apps have their own entry flow: straight to sign-in, never the marketing page
            return RedirectResponse("/entrar", 303)
        return render(request, "landing.html", status=200)   # public home: the landing (it changes with the language, so no shared cache)
    renueva = False
    if not onboarding.completo(db, usuario):
        renueva = onboarding.renueva_aviso(db, usuario)
        if not renueva:
            return RedirectResponse("/perfil", 303)   # nombre y aviso de privacidad, la primera vez (E1)
    pendiente = request.cookies.get(oauth.COOKIE_VOLVER, "")
    if oauth.LIGA_GRUPO.fullmatch(pendiente) and not renueva:   # the group invitation opened before signing up
        return RedirectResponse(f"{pendiente}?auto=1", 303)   # just signed up through that invitation: joining needs no second tap
    cookie = request.cookies.get(auth.COOKIE_CSRF)
    nueva = cookie is None
    cookie = cookie or secrets.token_urlsafe(24)
    campo = auth.campo_csrf(request.app.state.settings.secret_key, cookie)
    html = version.versionar_html((SITE / "index.html").read_text()).replace("</main>", "</main>" + pie_sitio(request.state.idioma, campo, "/"), 1)
    # Nombre, avisos ya entendidos, el interruptor de notificaciones y token CSRF van solo en esta página (nunca en data.json). Las páginas no se
    # guardan en el service worker; no-store por si acaso.
    ocultos = {a.aviso_id: a.huella for a in db.scalars(select(AvisoOculto).where(AvisoOculto.usuario_id == usuario.id))}
    attrs = {"data-nombre": usuario.nombre or "", "data-avisos-ocultos": json.dumps(ocultos), "data-csrf": campo,
             "data-grupos": str(calculo.contar_grupos(db, usuario)),
             "data-notif": push.estado(usuario), "data-notif-clave": push.clave_publica(request.app.state.settings)}
    if primer_inicio.entreno(db, usuario, primer_inicio.tiene_plan(db, usuario)):   # el JS no pinta la barra antes de tener data.json (V1 de docs/historial/PLAN_VIAJES.md)
        attrs["data-entreno"] = "1"
    if usuario.letra in ("grande", "muy_grande"):   # la letra crece desde el primer cuadro (V6)
        html = html.replace('<html lang="es">', f'<html lang="es" data-letra="{usuario.letra}">', 1)
    html = html.replace('<main id="app">', '<main id="app" ' + " ".join(f'{k}="{escape(v, quote=True)}"' for k, v in attrs.items()) + ">", 1)
    if auth.es_correo_prueba(usuario.correo):
        html = html.replace('<body class="cargando-app">', '<body class="cargando-app">' + barra_prueba(usuario.correo, request.state.idioma), 1)
    if renueva:
        html = html.replace("</body>", dialogo_aviso(request, campo) + "</body>", 1)
    resp = HTMLResponse(html, headers={"Cache-Control": "no-store"})
    if nueva:
        resp.set_cookie(auth.COOKIE_CSRF, cookie, httponly=True, secure=request.app.state.settings.cookie_segura, samesite="lax", path="/")
    return resp

@router.post("/avisos/ocultar")
def ocultar_aviso(request: Request, form=Depends(formulario), usuario=Depends(actual), db=Depends(get_db)):
    """«Entendido»: la persona da por visto un aviso hasta que cambie su huella. Solo en su propia cuenta."""
    if usuario is None or not puede_editar(db, usuario, usuario.id):
        raise HTTPException(403)
    aviso_id, huella = str(form.get("id", "")), str(form.get("huella", ""))
    if not re.fullmatch(r"[a-z_]{1,20}", aviso_id) or not re.fullmatch(r"[0-9a-f]{1,16}", huella):
        raise HTTPException(422)
    fila = db.get(AvisoOculto, (usuario.id, aviso_id))
    if fila is None:
        db.add(AvisoOculto(usuario_id=usuario.id, aviso_id=aviso_id, huella=huella))
    else:
        fila.huella = huella
    db.commit()
    return JSONResponse({"ok": True})

@router.get("/diseno")
def diseno(request: Request, usuario=Depends(actual), abre: str = ""):
    """Catálogo del sistema de diseño: el admin y quien tenga su permiso; a los demás (y sin sesión) un 404 como si no existiera.
    `?abre=<grupo>` es la liga que se comparte (el JS abre ese grupo): sin sesión manda a entrar y de ahí regresa."""
    volver = f"/diseno?abre={abre}"
    if usuario is None and oauth.LIGA_DISENO.fullmatch(volver):
        resp = RedirectResponse("/entrar", 303)
        resp.set_cookie(oauth.COOKIE_VOLVER, volver, max_age=1800, httponly=True, secure=request.app.state.settings.cookie_segura,
                        samesite="lax", path="/")
        return resp
    if not ve_diseno(usuario, request.app.state.settings):
        raise HTTPException(404)
    html = (SITE / "catalogo.html").read_text()
    lista = escape(json.dumps(ciudades(), ensure_ascii=False), quote=True)   # las escenas de Tu viaje, de los datos de las rutas
    zonas = catalogo_vestuario()   # el probador del vestuario: cada cosa con su nombre (viaje.cosa.<id>)
    for z in zonas:
        for c in z["cosas"]:
            c["nombre"] = i18n.t(f"viaje.cosa.{c['id']}", "es")
    vestuario = escape(json.dumps(zonas, ensure_ascii=False), quote=True)
    html = html.replace('<main id="catalogo"', f'<main id="catalogo" data-ciudades="{lista}" data-vestuario="{vestuario}"', 1)
    return HTMLResponse(version.versionar_html(html))

def data_de(request: Request, db, usuario, atleta_id: int, pref: str = "") -> Response:
    if not puede_ver(db, usuario, atleta_id):
        raise HTTPException(404)   # 404 y no 403: no confirma que exista
    atleta = db.get(Usuario, atleta_id)
    try:
        salida = calculo.calcular(db, atleta, ahora_utc=request.app.state.reloj().astimezone(timezone.utc).replace(tzinfo=None), pref=pref,
                                  idioma=request.state.idioma,
                                  sync=sync_web.sync_ui(request.app.state.settings, atleta) if atleta.id == getattr(usuario, 'id', None) else None,
                                  editable=puede_editar(db, usuario, atleta_id),
                                  registrar=atleta.id == getattr(usuario, 'id', None),   # el coach no escribe logros de su atleta
                                  viaje=atleta.id == getattr(usuario, 'id', None))   # Tu viaje en Hoy: solo la propia persona
        propia = atleta.id == getattr(usuario, "id", None)
        if app_nativa.es_app(request):   # fuera de la caché (que es igual para app y navegador)
            salida = {**salida, "ui": {**salida["ui"], "app": True}}
            if propia:   # quiet warnings about missing watch data: the native apps only, never a coach
                today = hora.hoy_de(request.app.state.reloj, {"timezone": salida["ui"].get("zona")})
                salida = watch_warnings.apply(db, atleta.id, salida, today)
        if propia:
            salida = {**salida, "ui": {**salida["ui"], **calculo.ui_modo(usuario, request.state.idioma, primer_inicio.tiene_plan(db, usuario))}}   # letra y ☰: fuera de la caché
        if es_admin(usuario, request.app.state.settings):
            salida = {**salida, "ui": {**salida["ui"], "menu_admin": calculo.menu_admin(request.state.idioma)}}
        elif ve_diseno(usuario, request.app.state.settings):
            salida = {**salida, "ui": {**salida["ui"], "menu": calculo.con_diseno(salida["ui"].get("menu") or [], request.state.idioma)}}
        return JSONResponse({**salida, "idioma": request.state.idioma})   # el sitio se pinta en el idioma de quien lo ve
    except calculo.SinConfig:
        raise HTTPException(404)
    except ConfigError as e:
        log.error("config inválida de %s: %s", atleta_id, e)
        return JSONResponse({"error": "Tus ajustes no son válidos."}, status_code=500)
    except calculo.DataInvalido:
        return JSONResponse({"error": "No se pudo preparar tu información."}, status_code=500)

@router.get("/data.json")
def data_json(request: Request, usuario=Depends(actual), db=Depends(get_db)):
    if usuario is None:
        return JSONResponse({"error": "Entra primero."}, status_code=401)
    return data_de(request, db, usuario, usuario.id)

@router.get("/a/{atleta_id}/data.json")
def data_atleta(request: Request, atleta_id: int, usuario=Depends(actual), db=Depends(get_db)):
    return data_de(request, db, usuario, atleta_id, "" if usuario is not None and usuario.id == atleta_id else f"/a/{atleta_id}")

@router.get("/a/{atleta_id}")
def sitio_atleta_sin_slash(atleta_id: int):
    return RedirectResponse(f"/a/{atleta_id}/", 308)

@router.get("/a/{atleta_id}/")
def sitio_atleta(atleta_id: int, request: Request, usuario=Depends(actual), db=Depends(get_db)):
    """El mismo sitio, visto por el coach: los archivos van con ruta absoluta y data.json sigue relativo (/a/<id>/data.json)."""
    if not puede_ver(db, usuario, atleta_id):
        raise HTTPException(404)
    cookie = request.cookies.get(auth.COOKIE_CSRF)
    nueva = cookie is None
    cookie = cookie or secrets.token_urlsafe(24)
    campo = auth.campo_csrf(request.app.state.settings.secret_key, cookie)
    pie = pie_sitio(request.state.idioma, campo, request.url.path)
    html = version.versionar_html((SITE / "index.html").read_text()).replace("</main>", "</main>" + pie, 1)   # rutas absolutas y con versión
    # Al coach que puede editar, solo el token CSRF (para «Repetir semanas» y marcar carrera, que van a /a/<id>/...). Nombre, avisos
    # entendidos, grupos y notificaciones son de la cuenta propia: nunca aquí.
    if usuario.id != atleta_id and puede_editar(db, usuario, atleta_id):
        html = html.replace('<main id="app">', f'<main id="app" data-csrf="{escape(campo, quote=True)}">', 1)
    resp = HTMLResponse(html, headers={"Cache-Control": "no-store"})
    if nueva:
        resp.set_cookie(auth.COOKIE_CSRF, cookie, httponly=True, secure=request.app.state.settings.cookie_segura, samesite="lax", path="/")
    return resp

@router.get("/fuentes/{archivo}")
def fuente(archivo: str):
    if archivo not in FUENTES:
        raise HTTPException(404)
    return FileResponse(SITE / "fuentes" / archivo, media_type="font/woff2",
                        headers={"Cache-Control": "public, max-age=31536000, immutable"})

@router.get("/i18n/{archivo}")
@router.get("/a/{atleta_id}/i18n/{archivo}")   # el sitio del coach pide los textos con ruta relativa
def textos_sitio(archivo: str, atleta_id: int | None = None):
    """Los textos del sitio (JS) en un idioma: salen del catálogo, nunca atrasados. Son públicos (no llevan datos)."""
    idioma = archivo[:-5] if archivo.endswith(".json") else ""
    if idioma not in i18n.idiomas():
        raise HTTPException(404)
    return JSONResponse(i18n.catalogo_sitio(idioma), headers={"Cache-Control": "no-cache"})

@router.get("/{archivo}")   # siempre al final: el resto del sitio, solo la lista de arriba
def sitio(archivo: str):
    tipo = ESTATICOS_SITE.get(archivo)
    if tipo is None:
        raise HTTPException(404)
    return FileResponse(SITE / archivo, media_type=tipo)
