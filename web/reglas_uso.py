"""Terms of use: current version, who is exempt from the gate, and recording an acceptance. Pure helpers (no routes)."""
from . import auth
from .modelos import Usuario

VERSION = 1   # bump when the rules change materially: everyone is asked again

# Paths that never ask for the acceptance: leaving, reading the rules and privacy, language, the sign-in itself,
# static files, and everything that is not a browser page (native app, data tube, MCP/OAuth).
EXENTAS = ("/salir", "/privacidad", "/reglas", "/idioma", "/entrar", "/invitacion", "/estaticos", "/salud", "/instalar",
           "/api/app/", "/api/tubo/", "/mcp", "/oauth", "/.well-known/")


def exenta(ruta: str) -> bool:
    return ruta.startswith(EXENTAS)


def pendiente(settings, u: Usuario | None) -> bool:
    """True if this person must accept the current rules before using the pages."""
    return bool(settings.exigir_reglas and u is not None and (u.reglas_aceptadas is None or (u.reglas_version or 0) < VERSION))


def aceptar(db, u: Usuario) -> None:
    u.reglas_aceptadas, u.reglas_version = auth.ahora(), VERSION
    db.commit()


def aceptar_si_nueva(db, u: Usuario | None) -> None:
    """Sign-up checkbox: only a brand-new account (never signed in) records it, so typing someone else's address
    with the box ticked cannot mark an existing person as having accepted."""
    if u is not None and u.verificado is None and u.reglas_aceptadas is None:
        aceptar(db, u)
