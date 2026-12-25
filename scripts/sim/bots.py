"""Director tool: scripted «bot» accounts that never open the app, so a simulated group can be large.

    .venv/bin/python scripts/sim/bots.py crear bot01 bot02 ... [--nombre-base Corredor]
    .venv/bin/python scripts/sim/bots.py unir <invitation link or token> bot01 bot02 ...

`crear` registers botNN@sim.example through the same HTTP routes a browser uses (code by e-mail read from the mail recorder, «soy nuevo»,
profile form with privacy acceptance). `unir` signs each bot in with its saved session cookie (`bot_<name>.json` in the run directory;
a new sign-in when it expired) and joins the group through `/grupos/unirse/<token>`. After `crear`, `actividad.py botNN@sim.example`
works. No direct database writes; only 127.0.0.1. A 429 means the per-IP sign-in limiter (in memory) is full: restart the server.
"""
import argparse
import json
import re
import sys
import time
from pathlib import Path

import httpx

if str(Path(__file__).resolve().parents[2]) not in sys.path:
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from scripts.sim import comun  # noqa: E402

DOMAIN = "sim.example"
CSRF_FIELD = re.compile(r'name="csrf"\s+value="([^"]+)"')
TOKEN_IN_LINK = re.compile(r"/grupos/unirse/([^/?#\s]+)")


class RateLimited(comun.SimError):
    pass


def email_of(name: str) -> str:
    return name if "@" in name else f"{name}@{DOMAIN}"


def short_name(name: str) -> str:
    return name.partition("@")[0]


class Bot:
    """One bot's browser: an httpx client with a cookie jar, CSRF-aware, persisted in `bot_<name>.json`."""

    def __init__(self, base: str, folder: Path, name: str):
        self.folder, self.name, self.email = folder, short_name(name), email_of(name)
        self.file = folder / f"bot_{self.name}.json"
        self.http = httpx.Client(base_url=base, timeout=30, follow_redirects=False)
        # own cookie jar: the app sets `Secure` cookies and httpx would not send them over plain http://127.0.0.1
        self.cookies: dict[str, str] = json.loads(self.file.read_text()).get("cookies", {}) if self.file.exists() else {}

    def save(self) -> None:
        self.file.write_text(json.dumps({"email": self.email, "cookies": self.cookies}))

    def _remember(self, r: httpx.Response) -> httpx.Response:
        for line in r.headers.get_list("set-cookie"):
            first, *attrs = [part.strip() for part in line.split(";")]
            key, _, value = first.partition("=")
            gone = not value or any(a.lower() == "max-age=0" for a in attrs)
            if gone:
                self.cookies.pop(key, None)
            else:
                self.cookies[key] = value
        return r

    def page(self, path: str) -> httpx.Response:
        return self._remember(self.http.get(path, headers={"Cookie": "; ".join(f"{k}={v}" for k, v in self.cookies.items())}))

    def csrf(self, html: str) -> str:
        found = CSRF_FIELD.search(html)
        if not found:
            raise comun.SimError(f"{self.name}: no CSRF field on the page.")
        return found.group(1)

    def post(self, path: str, fields: dict, from_page: str | None = None) -> httpx.Response:
        """POST a form with the CSRF token taken from `from_page` (default: the same path) and the cookie jar."""
        html = self.page(from_page or path).text
        r = self._remember(self.http.post(path, data={"csrf": self.csrf(html), **fields},
                                          headers={"Cookie": "; ".join(f"{k}={v}" for k, v in self.cookies.items())}))
        if r.status_code == 429:
            raise RateLimited(f"{self.name}: HTTP 429 from {path}: the sign-in limiter (per IP, in memory) is full. Restart the server.")
        return r

    def signed_in(self) -> bool:
        r = self.page("/perfil")
        return r.status_code == 200

    def wait_code(self, before: int) -> str:
        for _ in range(40):
            if len(comun.leer_log(self.folder / "correo.log")) > before:
                break
            time.sleep(0.25)
        mail = comun.ultimo_correo(self.folder, self.email)
        if mail is None or not mail["codigo"] or len(comun.leer_log(self.folder / "correo.log")) <= before:
            raise comun.SimError(f"{self.name}: no code arrived for {self.email}.")
        return mail["codigo"]

    def request_and_send_code(self, new: bool) -> httpx.Response:
        before = len(comun.leer_log(self.folder / "correo.log"))
        r = self.post("/entrar", {"correo": self.email, "reglas": "on"} if new else {"correo": self.email, "existente": "1"})
        if r.status_code >= 400:
            raise comun.SimError(f"{self.name}: /entrar answered HTTP {r.status_code}.")
        return self.post("/entrar/codigo", {"correo": self.email, "codigo": self.wait_code(before)}, from_page="/entrar")

    def sign_in(self) -> None:
        r = self.request_and_send_code(new=False)
        if r.status_code != 303:
            raise comun.SimError(f"{self.name}: sign-in failed (HTTP {r.status_code}).")
        self.save()

    def register(self, first: str, last: str, username: str) -> None:
        r = self.request_and_send_code(new=True)
        if r.status_code != 303 or "/cuenta/nueva/" not in r.headers.get("location", ""):
            raise comun.SimError(f"{self.name}: expected the «¿Es tu primera vez?» page, got HTTP {r.status_code} "
                                 f"{r.headers.get('location', '')}.")
        question = r.headers["location"]
        r = self.post(f"{question}/crear", {}, from_page=question)
        if r.status_code != 303:
            raise comun.SimError(f"{self.name}: «Sí, soy nuevo» failed (HTTP {r.status_code}).")
        r = self.post("/perfil", {"nombre": first, "apellido": last, "usuario": username, "acepto": "on"})
        if r.status_code != 303:
            error = re.search(r'class="error[^"]*"[^>]*>([^<]+)', r.text)
            raise comun.SimError(f"{self.name}: profile form failed (HTTP {r.status_code}) {error.group(1).strip() if error else ''}")
        self.save()


def base_url(folder: Path) -> str:
    port = (folder / "puerto").read_text().strip() if (folder / "puerto").exists() else str(comun.PORT_DEFAULT)
    return f"http://127.0.0.1:{port}"


def cmd_crear(folder: Path, names: list[str], base_name: str) -> None:
    for name in names:
        bot = Bot(base_url(folder), folder, name)
        if bot.file.exists() and bot.signed_in():
            print(f"{bot.email}: already exists, session ok")
            continue
        suffix = re.sub(r"\D", "", bot.name) or bot.name
        bot.register(base_name, f"Bot{suffix}", f"{base_name}{bot.name}".lower())
        print(f"{bot.email}: created as {base_name} Bot{suffix}")


def cmd_unir(folder: Path, link: str, names: list[str]) -> None:
    found = TOKEN_IN_LINK.search(link)
    token = found.group(1) if found else link.strip()
    for name in names:
        bot = Bot(base_url(folder), folder, name)
        if not bot.file.exists() or not bot.signed_in():
            bot.sign_in()
        r = bot.post(f"/grupos/unirse/{token}", {}, from_page=f"/grupos/unirse/{token}")
        where = r.headers.get("location", "")
        if r.status_code == 303 and where.startswith("/grupos/"):
            print(f"{bot.email}: joined ({where})")
        else:
            print(f"{bot.email}: could NOT join (HTTP {r.status_code} {where})")
        bot.save()


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--run")
    sub = parser.add_subparsers(dest="cmd", required=True)
    c = sub.add_parser("crear")
    c.add_argument("names", nargs="+")
    c.add_argument("--nombre-base", default="Corredor")
    u = sub.add_parser("unir")
    u.add_argument("link")
    u.add_argument("names", nargs="+")
    args = parser.parse_args(argv)
    try:
        folder = comun.run_dir(args.run)
        if args.cmd == "crear":
            cmd_crear(folder, args.names, args.nombre_base)
        else:
            cmd_unir(folder, args.link, args.names)
    except comun.SimError as e:
        print(e, file=sys.stderr)
        return 1
    except httpx.HTTPError as e:
        print(f"Network error: {e}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
