"""Seed the local temporary DB (web/dev.db) with fake data for the emulator rig (scripts/emulador.sh).

Creates an admin (admin@prueba.test) and two members (ana@, beto@prueba.test) in one group, with fake
training data (plan + runs), chat messages including photos. Idempotent: skips if the group already exists.
Only ever touches the SQLite dev DB: refuses to run against anything else.
"""
import sys
from datetime import timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from sqlalchemy import select  # noqa: E402

from web import auth, datos_prueba, fotos_chat  # noqa: E402
from web.config import Settings  # noqa: E402
from web.db import crear_motor, crear_sesiones  # noqa: E402
from web.modelos import ChatMensaje, Grupo, MiembroGrupo, Usuario, ahora  # noqa: E402

GROUP = "Grupo de prueba"
USERS = ("admin", "ana", "beto")


def make_photo(settings, group_id: int, seed: int) -> tuple[str, int, int]:
    from io import BytesIO

    from PIL import Image, ImageDraw

    w, h = (900, 1200) if seed % 2 else (1200, 800)   # portrait and landscape
    im = Image.new("RGB", (w, h), ((seed * 70) % 256, (seed * 120 + 60) % 256, (seed * 40 + 120) % 256))
    ImageDraw.Draw(im).ellipse((w // 4, h // 4, 3 * w // 4, 3 * h // 4), fill=(250, 250, 250))
    buf = BytesIO()
    im.save(buf, "JPEG")
    jpeg, width, height = fotos_chat.recodificar(buf.getvalue())
    return fotos_chat.guardar(settings, group_id, jpeg), width, height


def main() -> int:
    settings = Settings(database_url="", base_url="http://localhost:8000")   # empty = web/dev.db
    assert settings.database_url.startswith("sqlite"), "dev DB only"
    db = crear_sesiones(crear_motor(settings.database_url))()
    fotos_chat.configurar(settings)
    if db.scalar(select(Grupo.id).where(Grupo.nombre == GROUP)):
        print("Already seeded.")
        return 0
    users = []
    for name in USERS:
        email = f"{name}@prueba.test"
        if name == "admin":
            u = auth.crear_admin(db, email)
        else:
            u = auth.buscar_por_correo(db, email)
            if u is None:
                u = Usuario(correo=email, verificado=ahora())
                db.add(u)
                db.commit()
        users.append(u)
    hoy = (ahora() - timedelta(hours=6)).date()
    for u in users:
        datos_prueba.llenar(db, u, "constante", {"corridas", "plan", "salud"}, hoy, "Prueba")
    g = Grupo(nombre=GROUP, creado_por=users[0].id)
    db.add(g)
    db.flush()
    for i, u in enumerate(users):
        db.add(MiembroGrupo(grupo_id=g.id, usuario_id=u.id, rol="admin" if i == 0 else "miembro"))
    db.commit()
    t0 = ahora() - timedelta(hours=3)
    lines = ["Hola equipo", "Quien corre manana?", "Yo voy a las 6", "Mira que bonito el parque", "Buen ritmo hoy",
             "Cuanto hicieron?", "10K facil", "Nos vemos", "Descanso hoy", "Otra foto del domingo"]
    for i in range(14):
        author = users[i % 3]
        photo = make_photo(settings, g.id, i) if i % 3 == 2 or i in (5, 11) else None
        db.add(ChatMensaje(grupo_id=g.id, autor_id=author.id, tipo="persona", texto=lines[i % len(lines)],
                           creado=t0 + timedelta(minutes=8 * i), **(
                               {"foto_clave": photo[0], "foto_ancho": photo[1], "foto_alto": photo[2]} if photo else {})))
    db.commit()
    print("Seeded: admin@, ana@, beto@prueba.test + group with chat photos")
    return 0


if __name__ == "__main__":
    sys.exit(main())
