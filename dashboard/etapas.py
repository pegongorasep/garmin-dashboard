"""Trips in order (docs/PLAN_VIAJES_EN_ORDEN.md, O1): the pure rule. No database, no I/O.

A trip is an ordered list of stage ids. A stage is open when it is the first or the one before it is done.
"""
from typing import NamedTuple

ALONE_DIVISOR = 3     # alone: a third of the team distance
WALKING_DIVISOR = 2   # walking: half of it; both combine


class Offer(NamedTuple):
    action: str                  # "do" | "repeat" | "locked"
    finish_first: object = None  # for "locked": the stage before, which has to be finished first


def open_stages(order: list, done) -> list:
    """The open stages, in order: the first one, and every stage whose previous one is done."""
    done = set(done)
    return [stage for index, stage in enumerate(order) if index == 0 or order[index - 1] in done]


def offer(order: list, done, stage) -> Offer:
    """What tapping a stage offers: do it, repeat it (already done), or closed with the stage to finish first."""
    if stage not in order:
        raise ValueError(f"unknown stage {stage!r}")
    done = set(done)
    if stage in done:
        return Offer("repeat")
    index = order.index(stage)
    if index == 0 or order[index - 1] in done:
        return Offer("do")
    return Offer("locked", order[index - 1])


def next_stage(order: list, done, finished, aside=None):
    """The stage that starts right after `finished` is completed (`finished` counts as done even if missing from `done`).

    1. `aside`: the half-done stage left by a manual pick (ignored if it is done, closed or unknown);
    2. the next one not done going forward from `finished`;
    3. the first one not done from the start;
    4. all done: the one that follows in order (another lap), the first after the last.
    Cases 2 and 3 always give an open stage, because every stage before the pick is done or is `finished`.
    """
    if not order or finished not in order:
        raise ValueError("finished stage is not part of the trip")
    done = set(done) | {finished}
    if aside is not None and aside not in done and aside in open_stages(order, done):
        return aside
    start = order.index(finished)
    for stage in order[start + 1:]:
        if stage not in done:
            return stage
    for stage in order:
        if stage not in done:
            return stage
    return order[(start + 1) % len(order)]


def stage_km(team_km: float, alone: bool = False, walking: bool = False) -> float:
    """Length of a stage for this person or group. Exact float: round only to display."""
    km = float(team_km)
    if alone:
        km = km / ALONE_DIVISOR
    if walking:
        km = km / WALKING_DIVISOR
    return km
