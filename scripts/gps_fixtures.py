"""Generates the shared GPS outing fixtures in apps/shared/gps_fixtures/*.json (deterministic: seeded noise).

Only the scripted events are produced here. The `expected` block of each file is RECORDED from the Android app
(see apps/shared/gps_fixtures/README.md); an existing `expected` block is kept as it is, so regenerating the events
and recording again are two separate steps.

Usage: python scripts/gps_fixtures.py
"""
import json
import math
import random
from pathlib import Path

OUT_DIR = Path(__file__).resolve().parent.parent / "apps" / "shared" / "gps_fixtures"
EXPECTED_MARKER = '\n  "expected": '
METERS_PER_DEGREE = 111_195.0
START_LAT = 19.4326
START_LON = -99.1332


class Track:
    """A moving person on a flat map: heading in degrees clockwise from north, position in degrees."""

    def __init__(self, rng, lat=START_LAT, lon=START_LON, heading=0.0):
        self.rng = rng
        self.lat = lat
        self.lon = lon
        self.heading = heading
        self.events = []

    def advance(self, meters):
        rad = math.radians(self.heading)
        self.lat += math.cos(rad) * meters / METERS_PER_DEGREE
        self.lon += math.sin(rad) * meters / (METERS_PER_DEGREE * math.cos(math.radians(self.lat)))

    def fix(self, t_ms, noise_m, accuracy_m, lat=None, lon=None):
        """One fix at the current position (or at the given one) with gaussian noise in meters."""
        base_lat = self.lat if lat is None else lat
        base_lon = self.lon if lon is None else lon
        dlat = self.rng.gauss(0, noise_m) / METERS_PER_DEGREE
        dlon = self.rng.gauss(0, noise_m) / (METERS_PER_DEGREE * math.cos(math.radians(base_lat)))
        self.events.append({
            "type": "fix", "t_ms": t_ms, "lat": round(base_lat + dlat, 7), "lon": round(base_lon + dlon, 7),
            "accuracy_m": accuracy_m, "alt_m": None,
        })

    def mark(self, kind, t_ms):
        self.events.append({"type": kind, "t_ms": t_ms})

    def move(self, start_s, seconds, speed_mps, noise_m=1.5, accuracy=(4.0, 9.0), turn_every_s=None, jitter_ms=0):
        """One fix per second for `seconds`, walking at `speed_mps`; returns the t_ms of the last fix."""
        t_ms = start_s * 1000
        for second in range(1, seconds + 1):
            if turn_every_s and second % turn_every_s == 0:
                self.heading += 90.0
            self.advance(speed_mps * (1.0 + 0.15 * math.sin(second / 7.0)))
            t_ms = (start_s + second) * 1000 + (self.rng.randint(-jitter_ms, jitter_ms) if jitter_ms else 0)
            self.fix(t_ms, noise_m, round(self.rng.uniform(*accuracy), 1))
        return t_ms

    def stand(self, start_s, seconds, noise_m, accuracy=6.0):
        t_ms = start_s * 1000
        for second in range(1, seconds + 1):
            t_ms = (start_s + second) * 1000
            self.fix(t_ms, noise_m, accuracy)
        return t_ms


def walk_city():
    t = Track(random.Random(1))
    t.fix(0, 0.7, 6.0)
    last = t.move(0, 1000, 1.3, noise_m=0.7, turn_every_s=150, jitter_ms=80)
    return "Walk through a city: 1000 s at about 1.3 m/s with a right turn every 150 s, noise 0.7 m.", t.events, last + 1000


def run_splits():
    t = Track(random.Random(2), heading=40.0)
    t.fix(0, 1.0, 4.0)
    last = t.move(0, 1000, 3.0, noise_m=1.0, accuracy=(3.0, 6.0), jitter_ms=80)
    return "Steady run of about 3 km at about 3 m/s: three kilometer splits.", t.events, last + 1000


def standstill_jitter():
    t = Track(random.Random(3))
    t.fix(0, 1.0, 5.0)
    t.move(0, 40, 1.4)
    t.stand(40, 120, noise_m=2.5, accuracy=8.0)
    last = t.move(160, 40, 1.4)
    return "Walk, 120 s standing still while the GPS dances about 2.5 m, walk again.", t.events, last + 1000


def tunnel_gap():
    t = Track(random.Random(4), heading=90.0)
    t.fix(0, 1.0, 4.0)
    t.move(0, 60, 3.0, noise_m=1.0, accuracy=(3.0, 6.0))
    t.advance(3.0 * 90)  # keeps running 90 s without any fix
    for second in range(1, 61):
        t.advance(3.0)
        t.fix(150_000 + second * 1000, 1.0, round(t.rng.uniform(3.0, 6.0), 1))
    return "Run, 90 s without any fix (tunnel), keep running.", t.events, 211_000


def bad_accuracy_burst():
    t = Track(random.Random(5), heading=180.0)
    t.fix(0, 1.0, 5.0)
    for second in range(1, 121):
        t.advance(1.5)
        t_ms = second * 1000
        if 40 <= second < 50:
            wrong_lat = t.lat + t.rng.gauss(0, 40.0) / METERS_PER_DEGREE
            wrong_lon = t.lon + t.rng.gauss(0, 40.0) / METERS_PER_DEGREE
            accuracy = 999.0 if second == 45 else round(t.rng.uniform(35.0, 80.0), 1)
            t.fix(t_ms, 0.0, accuracy, lat=wrong_lat, lon=wrong_lon)
        else:
            t.fix(t_ms, 1.0, round(t.rng.uniform(4.0, 8.0), 1))
    return "Walk with 10 s of fixes above 30 m of accuracy (one with no accuracy at all).", t.events, 121_000


def jump_outlier():
    t = Track(random.Random(6), heading=270.0)
    t.fix(0, 1.0, 4.0)
    for second in range(1, 61):
        t.advance(3.0)
        if second == 30:
            t.fix(second * 1000, 0.0, 5.0, lat=t.lat + 600.0 / METERS_PER_DEGREE)  # one fix 600 m away
        else:
            t.fix(second * 1000, 1.0, round(t.rng.uniform(3.0, 6.0), 1))
    return "Run with a single fix that lands 600 m away and comes back (an impossible jump).", t.events, 61_000


def pause_resume():
    t = Track(random.Random(7), heading=0.0)
    t.fix(0, 1.0, 4.0)
    t.move(0, 60, 3.0, noise_m=1.0, accuracy=(3.0, 6.0))
    t.mark("pause", 60_500)
    t.mark("resume", 120_000)
    t.advance(200.0)  # walked while the outing was paused
    for second in range(1, 61):
        t.advance(3.0)
        t.fix(120_000 + second * 1000, 1.0, round(t.rng.uniform(3.0, 6.0), 1))
    return "Run, pause for 60 s while the person moves 200 m, resume and run on.", t.events, 181_000


def recovery():
    t = Track(random.Random(8), heading=135.0)
    t.fix(0, 1.0, 4.0)
    t.move(0, 90, 3.0, noise_m=1.0, accuracy=(3.0, 6.0))
    t.mark("restart", 300_000)
    t.advance(500.0)  # the person kept going while the app was dead
    for second in range(1, 61):
        t.advance(3.0)
        t.fix(300_000 + second * 1000, 1.0, round(t.rng.uniform(3.0, 6.0), 1))
    return (
        "Run 90 s, the process dies, the app comes back at 300 s (the gap counts as a pause) and runs 60 s more. "
        "Evaluated 20 s after the last fix: pace hidden, GPS light off.",
        t.events, 380_000,
    )


def recovery_far_jump():
    t = Track(random.Random(10), heading=135.0)
    t.fix(0, 1.0, 4.0)
    t.move(0, 90, 3.0, noise_m=1.0, accuracy=(3.0, 6.0))
    t.mark("restart", 300_000)
    t.advance(5000.0)  # 5 km away when the app comes back: nobody travels that fast on foot
    for second in range(1, 61):
        t.advance(3.0)
        t.fix(300_000 + second * 1000, 1.0, round(t.rng.uniform(3.0, 6.0), 1))
    return (
        "Run 90 s, the process dies, the app comes back at 300 s and the first fixes are 5 km away (23 m/s over the "
        "gap): the step back counts nothing, the fixes keep being judged against the last good one.",
        t.events, 380_000,
    )


def long_stop_then_walk():
    t = Track(random.Random(11), heading=0.0)
    t.fix(0, 0.5, 4.0)
    t.move(0, 60, 3.0, noise_m=0.5, accuracy=(3.0, 5.0))
    t.stand(60, 120, noise_m=0.8, accuracy=5.0)
    last = t.move(180, 60, 1.3, noise_m=0.5, accuracy=(3.0, 5.0))
    return "Run 60 s, stand 120 s at a light (GPS fixes keep arriving), then walk 60 s.", t.events, last + 1000


def traffic_light_stop():
    t = Track(random.Random(9), heading=0.0)
    t.fix(0, 0.5, 4.0)
    t.move(0, 60, 3.0, noise_m=0.5, accuracy=(3.0, 5.0))
    t.stand(60, 40, noise_m=0.4, accuracy=5.0)
    last = t.move(100, 60, 3.0, noise_m=0.5, accuracy=(3.0, 5.0))
    return "Run, 40 s stopped at a traffic light (almost no jitter), run again.", t.events, last + 1000


SCENARIOS = {
    "walk_city": walk_city,
    "run_splits": run_splits,
    "standstill_jitter": standstill_jitter,
    "tunnel_gap": tunnel_gap,
    "bad_accuracy_burst": bad_accuracy_burst,
    "jump_outlier": jump_outlier,
    "pause_resume": pause_resume,
    "recovery": recovery,
    "recovery_far_jump": recovery_far_jump,
    "traffic_light_stop": traffic_light_stop,
    "long_stop_then_walk": long_stop_then_walk,
}


def render(description, events, now_ms, expected_text):
    lines = ["{", f'  "description": {json.dumps(description)},', f'  "now_ms": {now_ms},', '  "events": [']
    for i, event in enumerate(events):
        comma = "," if i < len(events) - 1 else ""
        lines.append("    " + json.dumps(event, separators=(", ", ": ")) + comma)
    lines.append("  ],")
    return "\n".join(lines) + EXPECTED_MARKER + expected_text + "\n}\n"


def kept_expected(path):
    """The `expected` block already in the file (verbatim), or `null` when there is none yet."""
    if not path.exists():
        return "null"
    text = path.read_text()
    start = text.find(EXPECTED_MARKER)
    if start < 0:
        return "null"
    return text[start + len(EXPECTED_MARKER):].rstrip().removesuffix("}").rstrip()


def main():
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    for name, build in SCENARIOS.items():
        description, events, now_ms = build()
        path = OUT_DIR / f"{name}.json"
        path.write_text(render(description, events, now_ms, kept_expected(path)))
        print(f"{name}: {len(events)} events")


if __name__ == "__main__":
    main()
