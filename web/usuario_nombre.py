"""@usernames: normalize, validate and generate the unique handle every account has (`usuarios.usuario`).

The handle is lowercase `[a-z0-9._]`, 3–20 chars, never starts/ends with a dot, no `..`, not reserved. Everything that
decides what is valid or free lives here (routes, the migration backfill and the account-creation hook all call it).
The functions are pure; only `libre` / `asignar_a_nuevas` touch a session, and import the models lazily so the migration
can import this module without the app.
"""
import re
import unicodedata

MIN, MAX = 3, 20
RESERVADOS = frozenset({
    "admin", "administrador", "administrator", "ahilallevas", "ahi", "ahilalleva", "soporte", "support", "root", "api", "app",
    "ayuda", "help", "null", "none", "undefined", "demo", "revisor", "reviewer", "test", "tests", "prueba", "sistema",
    "system", "moderador", "moderator", "mod", "staff", "equipo", "team", "coach", "grupo", "grupos", "perfil", "ajustes",
    "settings", "login", "logout", "entrar", "salir", "registro", "www", "mail", "correo", "contacto", "info", "legal",
    "privacidad", "terminos", "mcp", "oauth", "garmin", "strava", "anonimo", "anonymous", "todos", "everyone", "here",
})
_VALIDO = re.compile(r"[a-z0-9._]+")
_NO_VALIDO = re.compile(r"[^a-z0-9._]+")


def normalizar(texto: str | None) -> str:
    """Lowercase, accents stripped («Gómez» -> gomez, ñ -> n), whitespace trimmed, a leading @ removed."""
    s = unicodedata.normalize("NFKD", (texto or "").strip())
    s = "".join(c for c in s if not unicodedata.combining(c)).lower()
    return s[1:] if s.startswith("@") else s


def sin_acentos(texto: str | None) -> str:
    """Same folding for free text (names): lowercase, no accents, an @ is kept as is."""
    s = unicodedata.normalize("NFKD", (texto or "").strip())
    return "".join(c for c in s if not unicodedata.combining(c)).lower()


def error_de(usuario: str) -> str | None:
    """None if `usuario` (already normalized) is valid; else a short code: largo | caracteres | punto | reservado."""
    if not (MIN <= len(usuario) <= MAX):
        return "largo"
    if not _VALIDO.fullmatch(usuario):
        return "caracteres"
    if usuario[0] == "." or usuario[-1] == "." or ".." in usuario:
        return "punto"
    if usuario in RESERVADOS:
        return "reservado"
    return None


def valido(usuario: str) -> bool:
    return error_de(usuario) is None


def _pieza(texto: str | None) -> str:
    """First word of a name as `[a-z0-9]` only («María José» -> maria)."""
    palabras = sin_acentos(texto).split()
    return _NO_VALIDO.sub("", palabras[0]) if palabras else ""


def _local(correo: str | None) -> str:
    """Email local part reduced to a handle base (`pedro+x@..` -> pedro), never the domain."""
    local = sin_acentos(correo).partition("@")[0].partition("+")[0]
    base = re.sub(r"\.{2,}", ".", _NO_VALIDO.sub("", local)).strip(".")
    return base


def base_de_nombre(nombre: str | None, apellido: str | None) -> str:
    n, a = _pieza(nombre), _pieza(apellido)
    return f"{n}.{a}" if n and a else n or a


def candidatos(nombre: str | None, apellido: str | None, correo: str | None):
    """Endless candidates, best first: pedro.gongora, pedro.gongora2…; then the email local part; then corredor1, corredor2…"""
    for base in (base_de_nombre(nombre, apellido), _local(correo), "corredor"):
        if len(base) < MIN and base != "corredor":
            continue
        for n in range(1, 100000):
            sufijo = "" if n == 1 and base != "corredor" else str(n)
            cand = base[: MAX - len(sufijo)].rstrip(".") + sufijo
            if error_de(cand) is None:
                yield cand
            if n > 200 and base != "corredor":
                break


def generar(nombre: str | None, apellido: str | None, correo: str | None, tomado) -> str:
    """The first valid candidate for which `tomado(candidate)` is false (`tomado` gets lowercase handles)."""
    for cand in candidatos(nombre, apellido, correo):
        if not tomado(cand):
            return cand
    raise RuntimeError("unreachable")   # pragma: no cover  (candidates are endless)


def es_de_correo(usuario: str | None, correo: str | None) -> bool:
    """True if `usuario` looks auto-generated from the email local part (so a later name should replace it)."""
    base = _local(correo)
    if not usuario or len(base) < MIN:
        return False
    return re.fullmatch(re.escape(base[:MAX - 1].rstrip(".")) + r"\d{0,3}", usuario) is not None


# --- database side (models imported lazily) --------------------------------------------------------------------------

def libre(db, usuario: str, ignorar_id: int | None = None) -> bool:
    """No other account holds this handle (stored lowercase, so the comparison is case-insensitive)."""
    from sqlalchemy import select

    from .modelos import Usuario
    q = select(Usuario.id).where(Usuario.usuario == usuario.lower())
    if ignorar_id is not None:
        q = q.where(Usuario.id != ignorar_id)
    return db.scalar(q.limit(1)) is None


def asignar(db, u, nombre: str | None = None, apellido: str | None = None) -> str:
    """Gives `u` a generated handle from its name (or email). Does not commit."""
    with db.no_autoflush:
        u.usuario = generar(nombre if nombre is not None else u.nombre, apellido if apellido is not None else u.apellido,
                            u.correo, lambda c: not libre(db, c, u.id))
    return u.usuario


def _antes_de_flush(db, contexto, instancias) -> None:
    """Every new live account leaves the session with a handle, whichever path created it (email, Google, Apple, admin, demo…)."""
    from .modelos import Usuario
    pendientes = [o for o in db.new if isinstance(o, Usuario) and o.usuario is None]
    pendientes += [o for o in db.dirty if isinstance(o, Usuario) and o.usuario is None and o.borrado is None
                   and o.fusionada_en is None and o.nombre and o.apellido]
    if not pendientes:
        return
    en_este = {o.usuario for o in db.new if isinstance(o, Usuario) and o.usuario}
    for o in pendientes:
        with db.no_autoflush:
            o.usuario = generar(o.nombre, o.apellido, o.correo,
                                lambda c: c in en_este or not libre(db, c, getattr(o, "id", None)))
        en_este.add(o.usuario)


def instalar() -> None:
    from sqlalchemy import event
    from sqlalchemy.orm import Session
    event.listen(Session, "before_flush", _antes_de_flush)
