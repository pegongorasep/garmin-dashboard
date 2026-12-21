"""Serve a disposable demo for the iOS simulator and Android emulator."""

from dataclasses import replace
from datetime import timedelta
from pathlib import Path
from tempfile import TemporaryDirectory

import uvicorn
from alembic import command
from alembic.config import Config

from web import demo_mundo, hora, viaje_estado
from web.app import crear_app
from web.config import Settings
from web.modelos import Usuario, ahora

ROOT = Path(__file__).resolve().parents[2]
PORT = 8001
# The normal account UI, with a reserved domain that cannot receive mail.
SCREENSHOT_EMAIL = "alex@example.invalid"


def main() -> None:
    with TemporaryDirectory(prefix="ahi-screenshots-") as workspace:
        directory = Path(workspace)
        settings = Settings(
            database_url=f"sqlite:///{directory / 'screenshots.db'}",
            base_url=f"http://localhost:{PORT}",
            fotos_dir=str(directory / "photos"),
        )
        app = crear_app(settings)
        engine = app.state.motor
        try:
            migrations = Config(str(ROOT / "web" / "alembic.ini"))
            migrations.set_main_option("script_location", str(ROOT / "web" / "alembic"))
            migrations.attributes["connection"] = engine
            command.upgrade(migrations, "head")
            with app.state.sesiones() as db:
                # Reuse the demo data without enabling the reviewer's sign-in flow.
                now = ahora()
                ids = demo_mundo.construir(db, replace(settings, revisor_correo=SCREENSHOT_EMAIL), now)
                runner = db.get(Usuario, ids["revisor"])
                runner.idioma = None  # The app's locale chooses the web language.
                viaje_estado.empezar(db, runner, "yucatan", "izamal", hora.hoy_de(now, None) - timedelta(days=7))
            uvicorn.run(app, host="127.0.0.1", port=PORT)
        finally:
            engine.dispose()


if __name__ == "__main__":
    main()
