"""Comandos de admin: `python -m web.cli invitar|crear-admin|importar`. En producción corren como Cloud Run Job."""
import argparse
import json
import sys
from pathlib import Path

from sqlalchemy import select

from . import auth, cambios, cuentas_limpieza, importar, tubo
from .config import desde_entorno
from .db import crear_motor, crear_sesiones
from .modelos import Ajustes, CacheData, Cambio, Plan, Usuario


def main(argv=None, settings=None, motor=None) -> int:
    ap = argparse.ArgumentParser(prog="python -m web.cli")
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("invitar", help="crea una invitación de un solo uso (14 días) e imprime la liga")
    p.add_argument("--nota", default=None, help="para quién es (p. ej. Adrián)")
    p = sub.add_parser("crear-admin", help="crea (o marca) al administrador")
    p.add_argument("correo")
    p.add_argument("--github-owner", default=None)
    p = sub.add_parser("importar", help="carga config.yaml, plan y data/ de una carpeta a una cuenta")
    p.add_argument("correo")
    p.add_argument("carpeta")
    p.add_argument("--repo-id", default="importar", help="id numérico del repo de GitHub (la sal de los ids de actividad)")
    p = sub.add_parser("vincular", help="liga a mano la cuenta con su repo (repos públicos, como el de Pedro)")
    p.add_argument("correo")
    p.add_argument("repo", help="owner/nombre")
    p.add_argument("repo_id", type=int, help="id numérico del repo (GITHUB_REPOSITORY_ID)")
    p = sub.add_parser("deshacer-cambio", help="deshace un cambio del historial (p. ej. el que dejó cargar-plan-viejo)")
    p.add_argument("cambio_id", type=int)
    p = sub.add_parser("cargar-plan-viejo", help="reemplaza el plan de la cuenta por el plan viejo (plan.json) convertido al formato v6")
    p.add_argument("correo")
    p.add_argument("--archivo", default=None, help="plan viejo en un archivo local (solo en tu compu); por defecto se busca en el historial de la cuenta")
    p.add_argument("--nivel", default="base", help="nivel v6 de la conversión (supuesto: base)")
    p.add_argument("--carrera", default="2027-01-10", help="fecha de la carrera de 10 km (meta con fecha; no cambia las sesiones)")
    p.add_argument("--km", type=int, default=10)
    p.add_argument("--si", action="store_true", help="sin esto solo imprime el resumen y no escribe nada")
    p = sub.add_parser("notificar-semana", help="aviso semanal «te faltan sesiones» (idempotente por semana); imprime solo cuentas")
    p.add_argument("--ensayo", action="store_true", help="no manda ni guarda nada: solo cuenta a quién avisaría")
    p = sub.add_parser("notificar-domingo", help="aviso «Tu semana» del domingo a las 19:00 locales de cada quien (idempotente por semana); imprime solo cuentas")
    p.add_argument("--ensayo", action="store_true", help="no manda ni guarda nada: solo cuenta a quién avisaría")
    p = sub.add_parser("diagnostico-fuentes", help="imprime los últimos diagnósticos que subió la app de una cuenta (Health Connect / Apple Salud)")
    p.add_argument("correo")
    sub.add_parser("premios-reporte", help="cuántas personas alcanzarían cada premio de baile por zona con sus km de hoy (anónimo; no escribe nada)")
    sub.add_parser("tubo-reporte", help="how many people still use the Garmin tube (counts only; writes nothing)")
    sub.add_parser("grupos-reporte", help="groups by member count and groups with a trip on the long routes (vuelta, vuelta_holanda) with their km; counts only, no names or ids (read-only)")
    sub.add_parser("demo-reiniciar", help="rebuilds the store reviewers' demo world relative to today (REVISOR_CORREO must be set); prints only counts")
    sub.add_parser("limpiar-cuentas", help="borra las cuentas que nunca entraron (sin verificar, de más de 24 h); imprime cuántas")
    p = sub.add_parser("deshacer-union", help="undoes an account merge (web/fusion.py) by its id in `fusiones`")
    p.add_argument("fusion_id", type=int)
    p = sub.add_parser("actividades-recientes", help="prints one account's recent activity rows (source, times, distance, hidden); changes nothing")
    p.add_argument("correo")
    p.add_argument("--dias", type=int, default=7)
    p = sub.add_parser("sueno-reciente", help="prints one account's recent nights (hours, stages, HRV, source); changes nothing")
    p.add_argument("correo")
    p.add_argument("--dias", type=int, default=7)
    p = sub.add_parser("pedir-fuentes", help="asks ONE account's phone app to re-read N days and/or send a diagnostic; without --si only prints")
    p.add_argument("correo", help="e-mail, name or username")
    p.add_argument("--dias", type=int, default=7)
    p.add_argument("--releer", action="store_true")
    p.add_argument("--diagnostico", action="store_true")
    p.add_argument("--si", action="store_true", help="without this it only prints what it would do")
    p = sub.add_parser("inbody-reciente", help="prints one account's stored InBody measurements (marks day/year swapped twins); changes nothing")
    p.add_argument("--correo", required=True)
    p.add_argument("--n", type=int, default=30)
    p = sub.add_parser("inbody-quitar", help="removes ONE InBody measurement by date (through the change history, undoable); without --si only shows it")
    p.add_argument("--correo", required=True)
    p.add_argument("--fecha", required=True, help="AAAA-MM-DD")
    p.add_argument("--si", action="store_true", help="without this it only prints what it would remove")
    p = sub.add_parser("revisar-cuentas", help="prints both accounts' summary and what a merge would do; changes nothing")
    p.add_argument("correo1")
    p.add_argument("correo2")
    args = ap.parse_args(argv)

    settings = settings or desde_entorno()
    motor = motor or crear_motor(settings.database_url)
    db = crear_sesiones(motor)()
    try:
        if args.cmd == "invitar":
            admin = db.scalar(select(Usuario).where(Usuario.es_admin.is_(True)))
            token = auth.crear_invitacion(db, admin.id if admin else None, args.nota)
            print(f"{settings.base_url}/invitacion/{token}")
            print("(una sola vez, vence en 14 días)", file=sys.stderr)
        elif args.cmd == "limpiar-cuentas":
            print(f"Cuentas sin verificar borradas: {cuentas_limpieza.limpiar_sin_verificar(db)}")
        elif args.cmd == "demo-reiniciar":
            from datetime import datetime, timezone
            from . import demo_mundo, fotos_chat
            if not (settings.revisor_correo and auth.es_correo_prueba(settings.revisor_correo)):
                print("Falta REVISOR_CORREO (una dirección .test)", file=sys.stderr)
                return 1
            fotos_chat.configurar(settings)
            ids = demo_mundo.construir(db, settings, datetime.now(timezone.utc).replace(tzinfo=None))
            print(f"Mundo de demostración listo: {len(ids)} cuentas")
        elif args.cmd == "diagnostico-fuentes":
            from .sources import store as sources_store
            u = _find_account(db, args.correo)
            if u is None:
                return 1
            for line in sources_store.diagnostic_lines(db, u.id):
                print(line)
        elif args.cmd == "pedir-fuentes":
            u = _find_account(db, args.correo)
            if u is None:
                return 1
            return _order_sources(db, u, args)
        elif args.cmd == "actividades-recientes":
            u = _find_account(db, args.correo)
            if u is None:
                return 1
            lines = _recent_activities(db, u.id, args.dias)
            print(f"Cuenta #{u.id} @{u.usuario}: {len(lines)} actividades en {args.dias} días", flush=True)
            for line in lines:
                print(line, flush=True)
        elif args.cmd == "sueno-reciente":
            u = _find_account(db, args.correo)
            if u is None:
                return 1
            lines = _recent_nights(db, u.id, args.dias)
            print(f"Cuenta #{u.id} @{u.usuario}: {len(lines)} noches en {args.dias} días", flush=True)
            for line in lines:
                print(line, flush=True)
        elif args.cmd == "inbody-reciente":
            u = _find_account(db, args.correo)
            if u is None:
                return 1
            lines = _recent_inbody(db, u.id, args.n)
            print(f"Cuenta #{u.id} @{u.usuario}: {len(lines)} mediciones InBody", flush=True)
            for line in lines:
                print(line, flush=True)
        elif args.cmd == "inbody-quitar":
            return _remove_inbody(db, args)
        elif args.cmd == "premios-reporte":
            from . import premios
            print(premios.reporte(db))
        elif args.cmd == "tubo-reporte":
            from .modelos import ahora
            print(tubo.report(db, ahora()))
        elif args.cmd == "grupos-reporte":
            from . import viaje_grupo
            print(viaje_grupo.reporte(db))
        elif args.cmd == "crear-admin":
            u = auth.crear_admin(db, args.correo)
            if args.github_owner:
                u.github_owner = args.github_owner
                db.commit()
            print(f"Admin listo: {u.correo}")
        elif args.cmd == "vincular":
            u = auth.buscar_por_correo(db, args.correo)
            if u is None or args.repo.count("/") != 1:
                print("Cuenta o repo no válidos (usa owner/nombre)", file=sys.stderr)
                return 1
            tubo.vincular(db, u, args.repo, args.repo_id, None, f"Repo vinculado a mano: {args.repo}")
            u.github_owner = u.github_owner or args.repo.split("/")[0]
            db.commit()
            print(f"Vinculado: {u.correo} -> {args.repo} ({args.repo_id})")
        elif args.cmd == "deshacer-cambio":
            c = db.get(Cambio, args.cambio_id)
            if c is None:
                print("No existe ese cambio", file=sys.stderr)
                return 1
            cambios.deshacer(db, db.get(Usuario, c.atleta_id), c.id, via="sistema")
            db.query(CacheData).filter(CacheData.usuario_id == c.atleta_id).delete()
            db.commit()
            print(f"Cambio #{c.id} deshecho")
        elif args.cmd == "notificar-semana":
            from . import avisos   # los logs de Actions son públicos: solo cuentas, nunca nombres, correos ni ids
            c = avisos.semana(db, settings, ensayo=args.ensayo)
            print(("Ensayo: " if args.ensayo else "") + ", ".join(f"{k}={v}" for k, v in c.items()))
        elif args.cmd == "notificar-domingo":
            from . import avisos
            c = avisos.domingo(db, settings, ensayo=args.ensayo)
            print(("Ensayo: " if args.ensayo else "") + ", ".join(f"{k}={v}" for k, v in c.items()))
        elif args.cmd == "deshacer-union":
            from . import fusion
            from .modelos import Fusion
            f = db.get(Fusion, args.fusion_id)
            if f is None:
                print("No existe esa unión", file=sys.stderr)
                return 1
            try:
                fusion.deshacer(db, f)
            except fusion.FusionError as e:
                print(f"No se pudo deshacer: {e.codigo}", file=sys.stderr)
                return 1
            print(f"Unión #{f.id} deshecha")
        elif args.cmd == "revisar-cuentas":
            return _revisar_cuentas(db, settings, args)
        elif args.cmd == "cargar-plan-viejo":
            return _cargar_plan_viejo(db, args)
        else:
            u = auth.buscar_por_correo(db, args.correo)
            if u is None:
                print(f"No hay cuenta con {args.correo}", file=sys.stderr)
                return 1
            print(importar.importar_carpeta(db, u, args.carpeta, salt=args.repo_id))
        return 0
    finally:
        db.close()


def _find_account(db, query: str):
    """The account of an e-mail, or of a name or username only when exactly one matches; prints why when there is none."""
    u = auth.buscar_por_correo(db, query) if "@" in query else None
    if u is None and "@" not in query:
        like = f"%{query.lower()}%"
        found = list(db.scalars(select(Usuario).where(
            (Usuario.nombre.ilike(like)) | (Usuario.apodo.ilike(like)) | (Usuario.usuario.ilike(like)))))
        exact = [f for f in found if (f.usuario or "") == query.lower().lstrip("@")]
        found = exact or found
        if len(found) > 1:
            print(f"{len(found)} cuentas coinciden; usa el correo: " + ", ".join(f"#{f.id} @{f.usuario}" for f in found), file=sys.stderr)
            return None
        u = found[0] if found else None
    if u is None:
        print(f"No hay cuenta con {query}", file=sys.stderr)
    return u


def _order_sources(db, u, args) -> int:
    """Raises one account's re-read and/or diagnostic counters (web/sources/config.py); prints ids, never the e-mail."""
    from .sources import config
    if not (args.releer or args.diagnostico):
        print("Nada que pedir: usa --releer y/o --diagnostico", file=sys.stderr)
        return 1
    releer_n, days, diag_n = config.account_counters(u)
    if args.releer:
        releer_n, days = releer_n + 1, args.dias
    if args.diagnostico:
        diag_n += 1
    f = config.fuentes((releer_n, days, diag_n))
    print(f"Cuenta #{u.id} @{u.usuario}: releer {f['releer']} diagnostico {f['diagnostico']}" + ("" if args.si else " (ensayo: usa --si)"))
    if args.si:
        u.fuentes_releer_n, u.fuentes_dias, u.fuentes_diag_n = releer_n, days, diag_n
        db.commit()
    return 0


def _recent_nights(db, user_id: int, days: int) -> list[str]:
    """One JSON line per stored night of the last `days` days."""
    from datetime import date, timedelta
    from .modelos import Noche
    since = date.today() - timedelta(days=days)
    minutes = lambda s: None if s is None else round(s / 60)   # noqa: E731
    return [json.dumps({
        "fecha": n.fecha.isoformat(), "horas": None if n.dormido_s is None else round(n.dormido_s / 3600, 2),
        "min_profundo": minutes(n.profundo_s), "min_ligero": minutes(n.ligero_s), "min_rem": minutes(n.rem_s),
        "min_despierto": minutes(n.despierto_s), "vfc_ms": n.vfc_ms, "vfc_tipo": n.vfc_tipo, "fuente": n.fuente, "app": n.app},
        ensure_ascii=False) for n in db.scalars(select(Noche).where(Noche.usuario_id == user_id, Noche.fecha >= since).order_by(Noche.fecha))]


def _recent_inbody(db, user_id: int, n: int) -> list[str]:
    """One JSON line per stored measurement (newest first, at most `n`); `gemela` names the date of the day/year swapped twin."""
    from . import inbody_fecha
    from .modelos import InBody
    rows = list(db.scalars(select(InBody).where(InBody.usuario_id == user_id).order_by(InBody.fecha.desc(), InBody.id.desc())))
    out = []
    for r in rows[:max(n, 0)]:
        v = r.valores or {}
        twins = [o.fecha for o in rows if o is not r and inbody_fecha.es_gemela({**(o.valores or {}), "fecha": o.fecha}, {**v, "fecha": r.fecha})]
        line = {"fecha": r.fecha, "origen": v.get("origen"), "peso_kg": v.get("peso_kg"), "pgc": v.get("pgc"), "mme_kg": v.get("mme_kg"),
                "actualizado": r.actualizado.isoformat() if r.actualizado else None}
        if twins:
            line["gemela"] = twins
        out.append(json.dumps(line, ensure_ascii=False))
    return out


def _remove_inbody(db, args) -> int:
    """Removes one measurement by date through `cambios.aplicar_cambio` (history, undoable); dry run without --si."""
    from datetime import date
    u = _find_account(db, args.correo)
    if u is None:
        return 1
    try:
        date.fromisoformat(args.fecha)
    except ValueError:
        print(f"Fecha no válida: {args.fecha} (usa AAAA-MM-DD)", file=sys.stderr)
        return 1
    meds = cambios.instantanea(db, u.id, ("inbody",))["inbody"]
    med = next((m for m in meds if m.get("fecha") == args.fecha), None)
    if med is None:
        print(f"No hay medición InBody del {args.fecha} en #{u.id}", file=sys.stderr)
        return 1
    resumen = f"{med['fecha']} origen={med.get('origen')} peso_kg={med.get('peso_kg')} pgc={med.get('pgc')} mme_kg={med.get('mme_kg')}"
    if not args.si:
        print(f"Quitaría de #{u.id}: {resumen} (agrega --si para quitarla)")
        return 0
    c = cambios.aplicar_cambio(db, u, None, "sistema", f"Quitó la medición InBody del {args.fecha} (admin)",
                               {"inbody": [m for m in meds if m.get("fecha") != args.fecha]})
    db.query(CacheData).filter(CacheData.usuario_id == u.id).delete()
    db.commit()
    print(f"Quitada de #{u.id}: {resumen}; cambio #{c.id} (se deshace con deshacer-cambio {c.id})")
    return 0


def _recent_activities(db, user_id: int, days: int) -> list[str]:
    """One JSON line per activity row (manual/phone) and per Garmin activity in the last `days` days; no names or notes."""
    from datetime import date, timedelta
    from .modelos import ActividadManual, DatoGarmin
    since = date.today() - timedelta(days=days)
    out = []
    for r in db.scalars(select(ActividadManual).where(ActividadManual.usuario_id == user_id, ActividadManual.fecha >= since)
                        .order_by(ActividadManual.fecha, ActividadManual.id)):
        out.append(json.dumps({
            "id": r.id, "origen": r.origen, "fecha": r.fecha.isoformat(), "tipo": r.tipo, "km": round((r.distancia_m or 0) / 1000, 2),
            "min": round(r.duracion_s / 60, 1), "inicio": r.inicio and r.inicio.isoformat(timespec="seconds"),
            "fin": r.fin and r.fin.isoformat(timespec="seconds"), "zona": r.zona, "fc": r.fc_prom, "oculta": r.oculta,
            "pausa_manual_s": r.pausa_manual_s, "pausa_auto_s": r.pausa_auto_s, "pausa_s": r.pausa_s,
            "tipo_origen": r.tipo_origen, "pausas": len(r.pausas or []), "extras": sorted(r.extras or {}),
            "source_id": (r.source_id or "")[:12] or None, "salida": bool(r.salida_id),
            "creada": r.creada.isoformat(timespec="seconds")}, ensure_ascii=False))
    for (c,) in db.execute(select(DatoGarmin.contenido).where(DatoGarmin.usuario_id == user_id, DatoGarmin.tipo == "actividad")):
        ini = str(c.get("startTimeLocal") or "")
        if ini[:10] >= since.isoformat():
            out.append(json.dumps({"origen": "garmin", "inicio_local": ini, "km": round((c.get("distance") or 0) / 1000, 2),
                                   "min": round((c.get("duration") or 0) / 60, 1)}, ensure_ascii=False))
    return out


def _es_plan_viejo(p) -> bool:
    return isinstance(p, dict) and bool(p.get("weeks")) and bool(p.get("start")) and (p.get("meta") or {}).get("motor") != "v6"


def _buscar_plan_viejo(db, u, archivo=None):
    """(plan viejo, de dónde salió). Con --archivo lee ese archivo; si no, busca en la base: el plan actual y luego el historial
    de cambios (`antes`/`despues`, más nuevos primero). Así el plan personal no viaja en la imagen."""
    if archivo:
        return json.loads(Path(archivo).read_text()), f"archivo {archivo}"
    fila = db.get(Plan, u.id)
    if fila is not None and _es_plan_viejo(fila.plan):
        return fila.plan, "el plan actual de la cuenta"
    for c in db.scalars(select(Cambio).where(Cambio.atleta_id == u.id).order_by(Cambio.id.desc())):
        for lado, dato in (("antes", c.antes), ("despues", c.despues)):
            for cand in (dato, dato.get("plan") if isinstance(dato, dict) else None):
                if _es_plan_viejo(cand):
                    return cand, f"historial de la cuenta (cambio #{c.id}, «{lado}»)"
    return None, ""


def _cargar_plan_viejo(db, args) -> int:
    from plan import convertir_viejo as cv
    u = auth.buscar_por_correo(db, args.correo)
    if u is None:
        print(f"No hay cuenta con {args.correo}", file=sys.stderr)
        return 1
    try:
        viejo, origen = _buscar_plan_viejo(db, u, args.archivo)
    except (OSError, ValueError) as ex:
        print(f"No se pudo leer el plan viejo: {ex}", file=sys.stderr)
        return 1
    if viejo is None:
        print("No encuentro un plan viejo (weeks + start, sin meta v6) en el historial de la cuenta; usa --archivo", file=sys.stderr)
        return 1
    print(f"Plan viejo tomado de: {origen}")
    try:
        plan = cv.convertir(viejo, nivel=args.nivel)
    except (ValueError, KeyError) as ex:
        print(f"No se pudo convertir: {ex}", file=sys.stderr)
        return 1
    print("\n".join(cv.resumen(plan)))
    print(f"Evento: carrera de {args.km} km el {args.carrera} (meta con fecha; las sesiones no cambian)")
    if not args.si:
        print("Prueba en seco: no se escribió nada. Agrega --si para reemplazar el plan.")
        return 0
    fila = db.get(Ajustes, u.id)
    if fila is None:
        print("La cuenta no tiene ajustes de entreno; no hay dónde poner la carrera", file=sys.stderr)
        return 1
    ajustes = cv.ajustes_con_carrera(fila.config, plan, args.carrera, args.km)
    desc = f"Plan viejo cargado en formato v6: {len(plan['weeks'])} semanas desde {plan['start']}, carrera de {args.km} km el {args.carrera}"
    c = cambios.aplicar_cambio(db, u, None, "sistema", desc, {"ajustes": ajustes, "plan": plan})   # el plan de hoy queda en `antes`
    db.query(CacheData).filter(CacheData.usuario_id == u.id).delete()
    db.commit()
    print(f"Listo (cambio #{c.id}). El plan anterior quedó guardado en ese cambio.")
    print(f"Para deshacer: en la web, Cambios, «Deshacer» el cambio #{c.id}; o con el Job: "
          f"gcloud run jobs execute ahi-cli --args=\"-m,web.cli,deshacer-cambio,{c.id}\"")
    return 0


def _revisar_cuentas(db, settings, args) -> int:
    """Read-only: both summaries and the outcome a merge would have (who stays, refusal if any)."""
    from . import fusion
    cuentas = [auth.buscar_por_correo(db, c) for c in (args.correo1, args.correo2)]
    if None in cuentas:
        print("Falta una de las cuentas", file=sys.stderr)
        return 1
    for u in cuentas:
        r = fusion.resumen(db, u)
        print(f"#{r['id']} {r['correo']}: {r['km']} km, {r['actividades']} actividades, plan={r['tiene_plan']}, grupos={len(r['grupos'])}, "
              f"conectada={r['conectada']}, tiene_datos={r['tiene_datos']}, creada={r['creado']:%Y-%m-%d}")
    queda, absorbida, ambos = fusion.decidir(db, *cuentas)
    razon = fusion.razon_rechazo(db, queda, absorbida, settings)
    print(f"Se quedaría #{queda.id}; #{absorbida.id} quedaría guardada sin poder entrar" + ("; las dos tienen datos: la persona escoge" if ambos else ""))
    print("Rechazo: " + razon if razon else "Se puede unir")
    for g in fusion._plan_grupos(db, queda, absorbida):
        print(f"  grupo {g['grupo_id']}: {g['accion']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
