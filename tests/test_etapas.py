"""O1 (docs/PLAN_VIAJES_EN_ORDEN.md): the pure rule of trips in order. Every row of the plan's examples table plus properties."""
import itertools
import random

import pytest

from dashboard import etapas

SEVEN = [1, 2, 3, 4, 5, 6, 7]


def test_example_nothing_done_does_1_then_2():
    assert etapas.open_stages(SEVEN, set()) == [1]
    assert etapas.next_stage(SEVEN, {1}, 1) == 2


def test_example_four_done_picks_5_then_6_7_and_back_to_1():
    done = {4}
    assert set(etapas.open_stages(SEVEN, done)) == {1, 5}
    done.add(5)
    assert etapas.next_stage(SEVEN, done, 5) == 6
    done.add(6)
    assert etapas.next_stage(SEVEN, done, 6) == 7
    done.add(7)
    assert etapas.next_stage(SEVEN, done, 7) == 1


def test_example_four_done_picks_1_does_2_and_3_then_5():
    done = {4, 1}
    assert etapas.next_stage(SEVEN, done, 1) == 2
    done.add(2)
    assert etapas.next_stage(SEVEN, done, 2) == 3
    done.add(3)
    assert etapas.next_stage(SEVEN, done, 3) == 5


def test_example_midway_4_then_repeat_2_returns_to_4():
    done = {1, 2, 3}
    assert etapas.next_stage(SEVEN, done, 2, aside=4) == 4


def test_aside_cleared_semantics_and_invalid_aside_ignored():
    done = {1, 2, 3}
    assert etapas.next_stage(SEVEN, done | {4}, 4, aside=4) == 5   # finishing the aside one is a normal finish
    assert etapas.next_stage(SEVEN, done, 2, aside=6) == 4         # 6 is closed: cannot be the half-done one
    assert etapas.next_stage(SEVEN, done, 2, aside=9) == 4         # unknown id


def test_example_all_done_repeat_3_goes_to_4_and_wraps_after_last():
    done = set(SEVEN)
    assert etapas.next_stage(SEVEN, done, 3) == 4
    assert etapas.next_stage(SEVEN, done, 7) == 1


def test_finished_stage_counts_as_done_even_if_caller_forgot():
    assert etapas.next_stage(SEVEN, set(), 1) == 2


def test_offer_do_repeat_locked():
    done = {1, 2}
    assert etapas.offer(SEVEN, done, 3) == etapas.Offer("do", None)
    assert etapas.offer(SEVEN, done, 1) == etapas.Offer("repeat", None)
    assert etapas.offer(SEVEN, done, 5) == etapas.Offer("locked", 4)
    assert etapas.offer(SEVEN, set(), 1) == etapas.Offer("do", None)
    assert etapas.offer(SEVEN, set(), 2) == etapas.Offer("locked", 1)
    with pytest.raises(ValueError):
        etapas.offer(SEVEN, done, 99)


def test_offer_done_stage_is_repeat_even_if_previous_is_not_done():
    assert etapas.offer(SEVEN, {4}, 4) == etapas.Offer("repeat", None)


def test_length_team_alone_walking_and_both():
    assert etapas.stage_km(300.0) == 300.0
    assert etapas.stage_km(300.0, alone=True) == pytest.approx(100.0)
    assert etapas.stage_km(300.0, walking=True) == 150.0
    assert etapas.stage_km(300.0, alone=True, walking=True) == pytest.approx(50.0)
    assert etapas.stage_km(110.0, alone=True) == 110.0 / 3     # exact float, no rounding


def test_trip_lengths_from_the_plan_table():
    yucatan = [90, 120, 150, 210, 240, 270, 300]
    assert sum(yucatan) == 1380 and etapas.stage_km(sum(yucatan), alone=True) == pytest.approx(460)
    assert etapas.stage_km(1640, alone=True, walking=True) == pytest.approx(273.33, abs=0.01)


def test_property_next_is_always_open_for_any_done_set():
    for n in (1, 2, 5, 7):
        order = list(range(1, n + 1))
        for bits in itertools.product([0, 1], repeat=n):
            done = {s for s, b in zip(order, bits) if b}
            for finished in order:
                nxt = etapas.next_stage(order, done, finished)
                assert nxt in etapas.open_stages(order, done | {finished})


def test_property_aside_when_valid_is_chosen_and_open():
    order = list(range(1, 8))
    rng = random.Random(7)
    for _ in range(300):
        done = {s for s in order if rng.random() < 0.5}
        finished = rng.choice(order)
        aside = rng.choice(order)
        nxt = etapas.next_stage(order, done, finished, aside)
        assert nxt in etapas.open_stages(order, done | {finished})
        if aside not in done | {finished} and aside in etapas.open_stages(order, done | {finished}):
            assert nxt == aside


def test_property_automatic_rule_always_completes_the_trip():
    order = list(range(1, 8))
    rng = random.Random(11)
    for _ in range(200):
        done = {s for s in order if rng.random() < 0.5}
        opened = etapas.open_stages(order, done)
        current = rng.choice(opened)
        done = set(done)
        for _step in range(len(order) + 1):
            done.add(current)
            if set(order) <= done:
                break
            current = etapas.next_stage(order, done, current)
            assert current not in done
        assert set(order) <= done


def test_open_stages_ignores_unknown_done_ids_and_empty_order():
    assert etapas.open_stages([], set()) == []
    assert etapas.open_stages(SEVEN, {99}) == [1]
    with pytest.raises(ValueError):
        etapas.next_stage([], set(), 1)
