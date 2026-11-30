"""«¿Por qué?»: de cada parte del sitio a su lectura de Aprende (`data.json` › `ui.porques`). Puro: sin I/O ni reloj.

Solo la web tiene Aprende: sin `config["aprende_url"]` no hay ligas (build local). Aquí se elige la lectura; el sitio solo pinta la liga.
Cada slug que se pueda emitir va en `SLUGS` (una prueba exige que exista en aprende/temas.yaml)."""

SEMAFORO = "semaforo"
ZONAS = "zonas"
DESCARGA = "volumen"
DOLOR = "dolor"   # «Estoy enfermo o lastimado» (página del plan; la pone web/plan_web.py)
FACIL = "zona-2"
FACIL_EMPEZANDO = "ir-despacio"
LARGA = "long-run"
CALIDAD = "calidad"
INTERVALOS = "vo2max"
TROTE_CAMINATA = "trote-caminata"
CARRERA = "carrera"
DIA_CARRERA = "dia-carrera"

SLUGS = (SEMAFORO, ZONAS, DESCARGA, DOLOR, FACIL, FACIL_EMPEZANDO, LARGA, CALIDAD, INTERVALOS, TROTE_CAMINATA, CARRERA, DIA_CARRERA)


def _camina(pasos: list) -> bool:
    """¿Alterna con caminata? El calentamiento, el enfriamiento y las caminatas opcionales no cuentan."""
    return any(_camina(p.get("steps") or []) if p.get("kind") == "repeat" else p.get("kind") == "walk" and not p.get("optional")
               for p in pasos or [])


def _rapida(pasos: list) -> bool:
    """¿Algún paso en Z3 o más? (una sesión «variada» que la persona armó)."""
    return any(_rapida(p.get("steps") or []) if p.get("kind") == "repeat" else any(z in str(p.get("zone")) for z in ("Z3", "Z4", "Z5"))
               for p in pasos or [])


def slug_sesion(sesion: dict, semana: dict, nivel: str | None = None, dia_carrera: bool = False) -> str:
    """La lectura de una sesión (como sale en `plan.semanas`). En orden: carrera y sus semanas previas, partes rápidas, larga,
    trote y caminata, y si no, fácil. `dia_carrera`: la carrera es hoy o mañana."""
    if sesion.get("carrera") or semana.get("kind") in ("taper", "carrera") or semana.get("evento") in ("carrera", "descarga_carrera"):
        return DIA_CARRERA if dia_carrera else CARRERA
    tipo = sesion.get("tipo")
    if tipo == "calidad" or (tipo == "variada" and _rapida(sesion.get("steps"))):
        return INTERVALOS if sesion.get("calidad_tipo") == "intervalos" else CALIDAD
    if tipo == "larga":
        return LARGA
    if _camina(sesion.get("steps")):
        return TROTE_CAMINATA
    return FACIL_EMPEZANDO if nivel == "empezando" else FACIL


def porques(base: str, plan: dict, dias_carrera: int | None = None, sin_plan: bool = False) -> dict:
    """`ui.porques`: {semaforo, zonas, descarga, sesiones: {"<n>/<id>": url}}. `plan` = `data.json["plan"]`; `dias_carrera`: los de
    la cuenta regresiva (None = sin carrera por venir). Sin plan no hay sesiones."""
    url = lambda slug: f"{base}/{slug}"   # noqa: E731
    cerca = dias_carrera is not None and dias_carrera <= 1
    sesiones = {} if sin_plan else {
        f"{w['n']}/{s['id']}": url(slug_sesion(s, w, plan.get("nivel"), cerca and w["n"] == plan.get("semana_actual")))
        for w in plan.get("semanas") or [] for s in w.get("sessions") or []}
    return {"semaforo": url(SEMAFORO), "zonas": url(ZONAS), "descarga": url(DESCARGA), "sesiones": sesiones}
