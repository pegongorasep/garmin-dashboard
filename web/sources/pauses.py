"""Workout time rule (docs/PLAN_PAUSAS.md): the apps send facts about pauses, the server decides what counts."""

MIN_COUNTED_S = 1
TOLERANCE_S = 2   # pauses may exceed the total by this much (clock rounding between sources)


def counted_seconds(total_s: float, sent_s: float, manual_s=None, auto_s=None, unknown_s=None) -> int:
    """Seconds that count as workout time. Manual pauses are removed; automatic ones count as time. When the source
    cannot tell the kind (`unknown_s`) all pauses are removed. With no pause fields at all (old apps) the duration sent stays."""
    if manual_s is not None or auto_s is not None:
        counted = total_s - (manual_s or 0)
    elif unknown_s is not None:
        counted = total_s - unknown_s
    else:
        counted = sent_s
    return max(MIN_COUNTED_S, round(counted))
