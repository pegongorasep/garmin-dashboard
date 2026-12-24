"""The ladder of route levels: which levels are open (docs/PLAN_NIVELES_RUTAS.md). Pure: levels in, levels out.

Personal: levels 1 and 2 are open; finishing a route of level N opens N+1 and N+2. Group: 1 to 3 are open, the same rule. The levels finished
are those of any zone with a ladder, in either version (running or walking)."""
from collections.abc import Iterable

NIVELES = 7
ABIERTOS_PERSONAL = 2
ABIERTOS_GRUPO = 3
GRUPO_DESDE = 6   # the personal levels from which the closed text also says «or do it as a group»


def abiertos(terminados: Iterable[int], grupo: bool = False) -> set[int]:
    """The open levels given the levels already finished (history included)."""
    out = set(range(1, (ABIERTOS_GRUPO if grupo else ABIERTOS_PERSONAL) + 1))
    for n in terminados:
        out |= {n + 1, n + 2}
    return {n for n in out if 1 <= n <= NIVELES}


def para_abrir(nivel: int, abiertos_: set[int]) -> int:
    """The level to finish to open `nivel`: the lowest open one among the two below it. If neither is open yet, the one two below: the text
    must stay true (finishing a lower level would not open this route), and that row says in turn what opens it."""
    directos = sorted(n for n in (nivel - 2, nivel - 1) if n in abiertos_)
    return directos[0] if directos else max(1, nivel - 2)
