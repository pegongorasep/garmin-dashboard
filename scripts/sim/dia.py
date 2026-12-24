"""The director's tool for a simulation run: the clock, the periodic jobs, mail codes, state and the prize table.

    .venv/bin/python scripts/sim/dia.py ahora
    .venv/bin/python scripts/sim/dia.py fijar 2026-12-28T08:00
    .venv/bin/python scripts/sim/dia.py avanzar --horas 3 | --dias 1
    .venv/bin/python scripts/sim/dia.py cerrar-dia
    .venv/bin/python scripts/sim/dia.py correo ana@sim.example
    .venv/bin/python scripts/sim/dia.py suscribir ana@sim.example      (a fake phone: push notices are recorded in push.log)
    .venv/bin/python scripts/sim/dia.py estado [--json]
    .venv/bin/python scripts/sim/dia.py premios [--json]

Everything reads or writes ONLY the sim database inside the run directory (`--run`, $SIM_RUN or the last started run).
`estado` and `premios` are read-only and use the app's own functions.
"""
import argparse
import json
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

if str(Path(__file__).resolve().parents[2]) not in sys.path:
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from scripts.sim import comun  # noqa: E402

# What production runs on a schedule (.github/workflows/notificar.yml and limpiar_cuentas.yml, both via `web.cli`).
# cron fields: day of week (0 = Sunday; None = every day) and the UTC hours it fires at.
JOBS = (
    ("limpiar-cuentas", None, {10}),                  # limpiar_cuentas.yml: "0 10 * * *"
    ("notificar-semana", {4}, {16}),                  # notificar.yml: "0 16 * * 4" (Thursday)
    ("notificar-domingo", {0}, set(range(24))),       # notificar.yml: "0 * * * 0" (every hour of Sunday)
    ("notificar-domingo", {1}, set(range(0, 7))),     # notificar.yml: "0 0-6 * * 1" (Monday small hours UTC)
)
NOT_RUN = ("deploy.yml (the Garmin tube: disabled)", "respaldo.yml / prueba_respaldo.yml / keepalive.yml (infrastructure)",
           "pruebas.yml (CI)")
DAY_HOUR = 7   # `cerrar-dia` lands on the next day at this local hour


def _cron_dow(instant: datetime) -> int:
    return (instant.weekday() + 1) % 7


def jobs_at(instant_utc: datetime) -> list[str]:
    """The scheduled jobs that fire at this UTC instant (minute 0), in file order, each once."""
    out = []
    for name, days, hours in JOBS:
        if instant_utc.hour in hours and (days is None or _cron_dow(instant_utc) in days) and name not in out:
            out.append(name)
    return out


def run_job(name: str, db, settings, reloj, instant_utc: datetime) -> str:
    """Runs one job with the same function `web.cli` calls, against the sim database, at the sim instant."""
    from web import avisos, cuentas_limpieza

    naive = instant_utc.replace(tzinfo=None)
    push = comun.grabador_push(reloj.archivo.parent, reloj)
    if name == "limpiar-cuentas":
        return f"borradas={cuentas_limpieza.limpiar_sin_verificar(db, naive)}"
    funcion = avisos.semana if name == "notificar-semana" else avisos.domingo
    cuentas = funcion(db, settings, ahora_utc=naive, mandar=push)
    return ", ".join(f"{k}={v}" for k, v in cuentas.items())


def cerrar_dia(carpeta: Path) -> list[str]:
    """Walks the clock hour by hour to the next day 07:00 local, firing the scheduled jobs at the hours production would. Returns a log."""
    settings, sesiones, reloj = comun.abrir_db(carpeta)
    start = reloj.ahora()
    local = start.astimezone(reloj.zona())
    target_local = datetime.combine(local.date() + timedelta(days=1), datetime.min.time(), tzinfo=reloj.zona()).replace(hour=DAY_HOUR)
    target = target_local.astimezone(timezone.utc)
    log = [f"Cierre del día {local:%Y-%m-%d} ({comun.DIAS[local.weekday()]}) -> {target_local:%Y-%m-%d} {DAY_HOUR:02d}:00 locales"]
    hour = start.replace(minute=0, second=0, microsecond=0) + timedelta(hours=1)
    with sesiones() as db:
        while hour <= target:
            for name in jobs_at(hour):
                reloj.fijar(hour)
                log.append(f"  {hour:%Y-%m-%d %H:%M}Z  {name}: {run_job(name, db, settings, reloj, hour)}")
            hour += timedelta(hours=1)
    reloj.fijar(target)
    log.append(f"Hora simulada ahora: {comun.describir(reloj)}")
    return log


# ── e-mail and fake phones ──

def _fake_p256dh() -> str:
    from cryptography.hazmat.primitives import serialization
    from cryptography.hazmat.primitives.asymmetric import ec

    from web import push

    point = ec.generate_private_key(ec.SECP256R1()).public_key().public_bytes(
        serialization.Encoding.X962, serialization.PublicFormat.UncompressedPoint)
    return push.b64(point)


def subscribe(carpeta: Path, email: str) -> str:
    """Registers a fake FCM device on the account's newest session so the push notices are built and recorded in push.log."""
    from sqlalchemy import select

    from web import auth, push
    from web.modelos import Dispositivo, Sesion, SuscripcionPush

    _, sesiones, _ = comun.abrir_db(carpeta)
    with sesiones() as db:
        u = auth.buscar_por_correo(db, email)
        if u is None:
            raise comun.SimError(f"No hay cuenta con {email}.")
        sesion = db.scalar(select(Sesion).where(Sesion.usuario_id == u.id).order_by(Sesion.creada.desc()).limit(1))
        if sesion is None:
            raise comun.SimError(f"{email} todavía no ha entrado (no tiene sesión).")
        token = f"sim-token-{u.id}"
        if db.scalar(select(Dispositivo).where(Dispositivo.token == token)) is None:
            db.add(Dispositivo(usuario_id=u.id, sesion_id=sesion.id, token=token, plataforma="android"))
        # The weekly jobs only look at people who turned notifications on and have a Web Push subscription. The app deletes any
        # subscription whose host is not a known push service (web/push.py host_permitido) and skips ones with invalid keys, so
        # the fake one uses an allowed host and a real P-256 key; nothing is ever sent there (the recorder intercepts delivery).
        endpoint = f"https://updates.push.services.mozilla.com/sim/{u.id}"
        fila = db.scalar(select(SuscripcionPush).where(SuscripcionPush.endpoint == endpoint))
        if fila is None:
            db.add(SuscripcionPush(usuario_id=u.id, sesion_id=sesion.id, endpoint=endpoint, p256dh=_fake_p256dh(), auth=push.b64(bytes(16))))
        else:
            fila.sesion_id = sesion.id
        u.notificaciones = True
        db.commit()
        return token


# ── state ──

def _viaje_personal(db, u) -> dict | None:
    from web import viaje_estado, viaje_largo

    viaje = viaje_estado.viaje_de(db, u)
    if viaje is None:
        return None
    if not viaje.ruta:
        return {"pais": viaje.pais, "ruta": None, "estado": "abandonado" if viaje.abandonado else "sin ruta"}
    abierto = viaje_estado.tramo_abierto(db, viaje)
    ruta = viaje_largo.de_tramo(viaje.pais, abierto, False) if abierto is not None else None   # with the length the trip started with
    total = ruta["km"] if ruta else None
    km = round(viaje_estado.km_actual(db, u, viaje), 2)
    return {"pais": viaje.pais, "ruta": viaje.ruta, "sentido": viaje_estado.sentido_de(viaje), "km": km, "de": total,
            "pct": round(100 * km / total) if total else None}


def _viaje_grupo(db, grupo_id: int) -> dict | None:
    from web import viaje_grupo as vg

    viaje = vg.viaje_de(db, grupo_id)
    if viaje is None:
        return None
    if not viaje.ruta:
        return {"pais": viaje.pais, "ruta": None, "estado": "llegó / sin ruta"}
    sentido = viaje.sentido or "ida"
    datos = vg._Datos(db, viaje, grupo_id)
    km = round(sum(datos.km_vivo(t) for t in vg._de_la_ruta(datos.tramos, viaje.ruta, sentido)), 2)
    propios = vg._de_la_ruta(datos.tramos, viaje.ruta, sentido)
    ruta = vg._ruta_actual(viaje, datos.tramos) if propios else None   # with the length the trip started with
    total = ruta["km"] if ruta else None
    return {"pais": viaje.pais, "ruta": viaje.ruta, "sentido": sentido, "km": km, "de": total,
            "pct": round(100 * km / total) if total else None}


def week_km(db, uid: int, week: dict, stats: dict) -> dict:
    """The week as the trips count it: running and walking km from every source (watch, phone apps, the app's own forms)."""
    from web import viaje_km

    inicio, fin = week.get("inicio"), week.get("fin")
    rows = [r for r in viaje_km.con_clase(db, [uid], datetime.fromisoformat(inicio).date()).get(uid, []) if r[0].isoformat() <= fin] if inicio else []
    return {"inicio": inicio, "fin": fin, "km_correr": round(sum(k for _, c, k in rows if c == "correr"), 2),
            "km_caminar": round(sum(k for _, c, k in rows if c == "caminar"), 2), "actividades": len(rows),
            "km_plan": stats.get("km", 0)}


def account_state(db, u, reloj, pushes: list[dict]) -> dict:
    from sqlalchemy import func, select

    from web import calculo, chat, premios
    from web.modelos import Dispositivo, Grupo, MiembroGrupo, Premio, Sello

    now = reloj.ahora().replace(tzinfo=None)
    data = calculo.calcular(db, u, ahora_utc=now)
    week = (data.get("semanas_hoy") or [{}])[data.get("semana_hoy_idx") or 0]
    stats = week.get("stats") or {}
    groups = db.execute(select(Grupo, MiembroGrupo).join(MiembroGrupo, MiembroGrupo.grupo_id == Grupo.id)
                        .where(MiembroGrupo.usuario_id == u.id)).all()
    unread = chat.sin_leer(db, u.id, [g.id for g, _ in groups])
    members = {g.id: db.scalar(select(func.count()).select_from(MiembroGrupo).where(MiembroGrupo.grupo_id == g.id))
               for g, _ in groups}
    tokens = set(db.scalars(select(Dispositivo.token).where(Dispositivo.usuario_id == u.id)))
    return {
        "id": u.id, "correo": u.correo, "usuario": u.usuario, "nombre": u.nombre,
        "semana": week_km(db, u.id, week, stats),
        "viaje": _viaje_personal(db, u),
        "grupos": [{"id": g.id, "nombre": g.nombre, "miembros": members[g.id], "pausado": m.pausado, "sin_leer": unread.get(g.id, 0),
                    "viaje": _viaje_grupo(db, g.id)} for g, m in groups],
        "sellos": [{"ruta": s.ruta, "clave": s.clave, "fecha": s.fecha.isoformat(), "idas": s.idas, "regresos": s.regresos}
                   for s in db.scalars(select(Sello).where(Sello.usuario_id == u.id).order_by(Sello.fecha, Sello.id))],
        "premios": [{"zona": p.zona, "clave": p.clave, "fecha": p.fecha.isoformat()}
                    for p in db.scalars(select(Premio).where(Premio.usuario_id == u.id, Premio.zona != premios.MARCA_ZONA).order_by(Premio.id))],
        "puntos": premios.puntos_por_zona(db, u.id),
        "km_por_zona": premios.km_por_zona(db, u.id),
        "avisos_push": [{"sim": p["sim"], "titulo": p.get("title"), "texto": p.get("body")} for p in pushes if p.get("token") in tokens],
    }


def read_state(carpeta: Path) -> list[dict]:
    from sqlalchemy import select

    from web.modelos import Usuario

    _, sesiones, reloj = comun.abrir_db(carpeta)
    pushes = comun.leer_log(carpeta / "push.log")
    with sesiones() as db:
        users = db.scalars(select(Usuario).where(Usuario.borrado.is_(None), Usuario.verificado.isnot(None)).order_by(Usuario.id)).all()
        return [account_state(db, u, reloj, pushes) for u in users]


def format_state(states: list[dict], reloj) -> str:
    out = [f"Hora simulada: {comun.describir(reloj)}"]
    for s in states:
        out.append(f"\n== @{s['usuario']} ({s['correo']}, id {s['id']})")
        w = s["semana"]
        out.append(f"  semana {w['inicio']}..{w['fin']}: {w['km_correr']} km corridos + {w['km_caminar']} km caminados "
                   f"({w['actividades']} actividad(es))")
        v = s["viaje"]
        out.append("  viaje personal: " + ("ninguno" if v is None else _fmt_trip(v)))
        for g in s["grupos"]:
            gv = g["viaje"]
            out.append(f"  grupo «{g['nombre']}» ({g['miembros']} personas{', pausado' if g['pausado'] else ''}): "
                       f"viaje {'ninguno' if gv is None else _fmt_trip(gv)}; chat sin leer: {g['sin_leer']}")
        out.append("  sellos: " + (", ".join(f"{x['ruta']}[{x['clave']}] {x['fecha']} (ida×{x['idas']} regreso×{x['regresos']})" for x in s["sellos"]) or "ninguno"))
        out.append("  premios: " + (", ".join(f"{x['zona']}/{x['clave']} {x['fecha']}" for x in s["premios"]) or "ninguno"))
        out.append(f"  puntos por zona: {s['puntos']}  km por zona: {s['km_por_zona']}")
        out.append(f"  avisos push recibidos: {len(s['avisos_push'])}" + "".join(f"\n    {a['sim']} «{a['titulo']}» {a['texto']}" for a in s["avisos_push"][-5:]))
    return "\n".join(out)


def _fmt_trip(v: dict) -> str:
    if v.get("ruta") is None:
        return f"{v.get('pais')} sin ruta ({v.get('estado')})"
    return f"{v['pais']}/{v['ruta']} {v['sentido']} {v['km']}/{v['de']} km ({v['pct']}%)"


# ── the prize table ──

def catalogue() -> list[dict]:
    """Everything the app can award, with its rule: dances / pet / gold per zone, a stamp per route, a clothing item per place."""
    import viaje as datos_viaje
    from dashboard import i18n
    from dashboard import premios as motor
    from web import premios

    items = []
    for zona in datos_viaje.PAISES:
        data = datos_viaje.cargar(zona)
        points = motor.puntos_para(zona)
        km = motor.umbrales(zona)
        if data["tipo"] == "region":
            unit = "rutas distintas terminadas (un punto por ruta; caminando o corriendo cuenta igual)"
        else:
            unit = "lugares clave alcanzados: " + ", ".join(data.get("puntos") or [])
        for clave in motor.CLAVES:
            title, _ = premios.textos(zona, clave, False, "es")
            items.append({"zona": zona, "tipo": "premio", "id": clave, "nombre": title,
                          "regla": f"{points[clave]} punto(s) = {unit}  [referencia: {km[clave]} km de camino]"})
        items.append({"zona": zona, "tipo": "premio", "id": "oro", "nombre": "Sello de oro de la zona",
                      "regla": "llegar a todos los destinos de la zona: " + ", ".join(sorted(motor.destinos(zona)))})
        for grupo, rutas in ((False, data["rutas"]), (True, data["grupo"])):
            for r in rutas:
                items.append({"zona": zona, "tipo": "sello", "id": ("g:" if grupo else "") + r["id"], "nombre": r["nombre"],
                              "regla": f"llegar al final de la ruta {'de grupo' if grupo else 'personal'} «{r['id']}» ({r['km']} km)"})
        for cosa, x in sorted(datos_viaje.vestuario(zona)["cosas"].items(), key=lambda kv: kv[1]["orden"]):
            nombre = i18n.t(f"viaje.cosa.{cosa}", "es")
            lugar = x["lugar"]
            donde = [(p["km"], r["id"]) for r in data["rutas"] for p in r["paradas"] if p["id"] == lugar]
            km_lugar = f"km {min(donde)[0]:g} de la ruta «{min(donde)[1]}»" if donde else "solo en rutas de grupo"
            items.append({"zona": zona, "tipo": "ropa", "id": cosa, "nombre": nombre if nombre != f"viaje.cosa.{cosa}" else cosa,
                          "regla": f"cruzar {lugar} ({km_lugar}; ranura {x['ranura'] or 'mejora de ' + str(x['sobre'])})"})
    return items


def earned(db, uid: int, items: list[dict]) -> dict[tuple, str]:
    """{(tipo, zona, id): ISO day} for what the account has so far."""
    from sqlalchemy import func, select

    from dashboard import vestuario as v
    from web import premios
    from web.modelos import PasoLugar, Premio, Sello

    got: dict[tuple, str] = {}
    for p in db.scalars(select(Premio).where(Premio.usuario_id == uid, Premio.zona != premios.MARCA_ZONA)):
        got[("premio", p.zona, p.clave)] = p.fecha.isoformat()
    for s in db.scalars(select(Sello).where(Sello.usuario_id == uid)):
        key = ("sello", s.pais, ("" if s.clave == "p" else "g:") + s.ruta.removesuffix("__caminata"))
        got[key] = min(got.get(key, "9999"), s.fecha.isoformat())
    for zona, claves in premios.calificados(db, uid).items():   # earned by the rules but not stored yet (the app stores it lazily)
        for clave in claves:
            got.setdefault(("premio", zona, clave), "pendiente")
    por: dict[str, list] = {}
    for pais, lugar, fecha in db.execute(select(PasoLugar.pais, PasoLugar.lugar, func.min(PasoLugar.fecha))
                                         .where(PasoLugar.usuario_id == uid).group_by(PasoLugar.pais, PasoLugar.lugar)):
        por.setdefault(pais, []).append((lugar, fecha))
    for zona, lugares in por.items():
        for c in v.coleccion(zona, lugares):
            got[("ropa", zona, c["cosa"])] = c["fecha"].isoformat() if c["fecha"] else "?"
    return got


def prize_table(carpeta: Path) -> tuple[list[dict], list[dict]]:
    from sqlalchemy import select

    from web.modelos import Usuario

    _, sesiones, _ = comun.abrir_db(carpeta)
    items = catalogue()
    with sesiones() as db:
        users = db.scalars(select(Usuario).where(Usuario.borrado.is_(None), Usuario.verificado.isnot(None)).order_by(Usuario.id)).all()
        accounts = [{"usuario": u.usuario, "correo": u.correo, "ganado": {"|".join(k): d for k, d in earned(db, u.id, items).items()}}
                    for u in users]
    return items, accounts


def format_prizes(items: list[dict], accounts: list[dict]) -> str:
    names = [a["usuario"] or a["correo"] for a in accounts]
    head = f"{'zona':<17}{'tipo':<7}{'id':<18}" + "".join(f"{n[:10]:<12}" for n in names) + "regla"
    rows = [head, "-" * len(head)]
    for it in items:
        cells = []
        for a in accounts:
            day = a["ganado"].get("|".join((it["tipo"], it["zona"], it["id"])))
            cells.append(f"{(day if day == 'pendiente' else day[5:]) if day else '—':<12}")
        rows.append(f"{it['zona']:<17}{it['tipo']:<7}{it['id'][:17]:<18}" + "".join(cells) + it["regla"])
    totals = [f"{sum(1 for it in items if '|'.join((it['tipo'], it['zona'], it['id'])) in a['ganado'])}/{len(items)}" for a in accounts]
    rows.append(f"{'ganado':<42}" + "".join(f"{t:<12}" for t in totals) + "(MM-DD simulado en que se ganó; «pendiente» = ya cumple la regla pero la app aún no lo guarda)")
    return "\n".join(rows)


# ── CLI ──

def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--run", default=None, help="corrida (nombre o ruta); por defecto la última iniciada")
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("ahora")
    sub.add_parser("fijar").add_argument("fecha", help="YYYY-MM-DDTHH:MM, hora local de la simulación")
    p = sub.add_parser("avanzar")
    group = p.add_mutually_exclusive_group(required=True)
    group.add_argument("--horas", type=float)
    group.add_argument("--dias", type=float)
    sub.add_parser("cerrar-dia")
    sub.add_parser("correo").add_argument("email")
    sub.add_parser("suscribir").add_argument("email")
    for name in ("estado", "premios"):
        sub.add_parser(name).add_argument("--json", action="store_true")
    args = ap.parse_args(argv)
    try:
        carpeta = comun.run_dir(args.run)
        reloj = comun.abrir_reloj(carpeta)
        if args.cmd == "ahora":
            print(comun.describir(reloj))
        elif args.cmd == "fijar":
            reloj.fijar(datetime.fromisoformat(args.fecha))
            print(comun.describir(reloj))
        elif args.cmd == "avanzar":
            reloj.fijar(reloj.ahora() + timedelta(hours=args.horas if args.horas is not None else 24 * args.dias))
            print(comun.describir(reloj))
        elif args.cmd == "cerrar-dia":
            print("\n".join(cerrar_dia(carpeta)))
            print("Trabajos programados que NO se simulan: " + "; ".join(NOT_RUN))
        elif args.cmd == "correo":
            c = comun.ultimo_correo(carpeta, args.email)
            if c is None:
                raise comun.SimError(f"No se ha mandado ningún correo a {args.email}.")
            print(f"{c['sim']}  «{c['asunto']}»\ncódigo: {c['codigo']}\nliga: {c['liga']}")
        elif args.cmd == "suscribir":
            print(f"Teléfono falso registrado ({subscribe(carpeta, args.email)}): los avisos push se anotan en push.log")
        elif args.cmd == "estado":
            states = read_state(carpeta)
            print(json.dumps(states, ensure_ascii=False, indent=1) if args.json else format_state(states, reloj))
        elif args.cmd == "premios":
            items, accounts = prize_table(carpeta)
            print(json.dumps({"premios": items, "cuentas": accounts}, ensure_ascii=False, indent=1) if args.json
                  else format_prizes(items, accounts))
    except comun.SimError as e:
        print(e, file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
