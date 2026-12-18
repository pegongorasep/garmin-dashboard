"""Zona horaria y «hoy» de una persona: el único lugar que lee la zona y convierte de UTC a hora local."""
from datetime import date, datetime, timezone
from zoneinfo import ZoneInfo

from dashboard.fechas import ZONA_DEFAULT


def zona_de(crudo_o_cfg) -> str:
    """Nombre de la zona de los ajustes guardados (`perfil.zona_horaria`) o del config normalizado (`timezone`).
    Ausente o inválida: `ZONA_DEFAULT`."""
    c = crudo_o_cfg or {}
    zona = c.get("timezone") or (c.get("perfil") or {}).get("zona_horaria") or ZONA_DEFAULT
    try:
        ZoneInfo(zona)
    except Exception:   # noqa: BLE001 - zona rara: la de fábrica
        return ZONA_DEFAULT
    return zona


def local(instante: datetime, zona: str) -> datetime:
    """Un instante (UTC naive, como se guarda en la base; con tz también vale) en hora local de `zona`, con tz."""
    if instante.tzinfo is None:
        instante = instante.replace(tzinfo=timezone.utc)
    return instante.astimezone(ZoneInfo(zona))


def hoy_de(reloj_o_ahora, crudo_o_cfg) -> date:
    """La fecha de hoy en la zona de la persona. `reloj_o_ahora`: el reloj (función sin argumentos) o un instante (naive = UTC)."""
    ahora = reloj_o_ahora() if callable(reloj_o_ahora) else reloj_o_ahora
    return local(ahora, zona_de(crudo_o_cfg)).date()


def misma_hora(zona_a: str, zona_b: str, ahora: datetime) -> bool:
    """¿Las dos zonas marcan la misma hora en este instante (mismo desfase UTC)? `ahora`: naive = UTC."""
    return local(ahora, zona_a).utcoffset() == local(ahora, zona_b).utcoffset()
