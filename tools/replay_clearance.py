"""Render the HA clearance templates offline against verified local counter archives."""
import argparse
import csv
from bisect import bisect_right
from datetime import date, datetime, time, timedelta, timezone
from pathlib import Path
from types import SimpleNamespace

import yaml
from jinja2 import Environment, StrictUndefined
from measure_counter_trips import read_log

PACKAGE = Path(__file__).resolve().parents[1] / "ha/packages/park_clearance.yaml"
# Winter show nights use Central Standard Time. Recorded wall times have no offset.
CST = timezone(timedelta(hours=-6))
SAMPLES = {
    date(2026, 12, 19): {
        "20:48:20": (1100, 980, "21:29"),
        "20:56:46": (1111, 1021, ""),
        "21:06:43": (1114, 1065, "21:17"),
        "21:19:04": (1114, 1113, "21:20"),
    }
}


def as_datetime(value, default=None):
    try:
        return datetime.fromisoformat(value)
    except (ValueError, TypeError):
        return default


class States(dict):
    def __call__(self, key):
        return self.get(key, "unknown")


def load_templates():
    env = Environment(undefined=StrictUndefined)
    sensors = yaml.safe_load(PACKAGE.read_text(encoding="utf-8"))["template"][0]["sensor"]
    return [(s["default_entity_id"], env.from_string(s["state"])) for s in sensors]


def render(templates, t, end, entries, exits, last_in, last_out, rin, rout,
           healthy=True, force="off"):
    """Simulate settled HA states. No network, live heartbeat or HA derivative implied."""
    states = States({
        "sensor.msb_effective_entry_closing_time": end.isoformat(),
        "binary_sensor.msb_show_open": "on" if t < end else "off",
        "binary_sensor.msb_show_season": "on",
        "input_boolean.msb_show_force_close": force,
        "sensor.msb_in_park_cars_canonical": str(entries - exits) if healthy else "unavailable",
        "sensor.msb_enter_rate_cars_s": str(rin),
        "sensor.msb_exit_rate_cars_s": str(rout),
    })
    states.sensor = SimpleNamespace(
        msb_car_counter_enter_cars=SimpleNamespace(state=str(entries), last_changed=last_in),
        msb_gate_counter_exit_cars=SimpleNamespace(state=str(exits), last_changed=last_out))
    for key, template in templates:
        value = template.render(
            states=states, now=lambda: t, as_datetime=as_datetime,
            as_local=lambda x: x.astimezone(CST), timedelta=timedelta,
            today_at=lambda h: datetime.combine(t.date(), time.fromisoformat(h), CST),
            is_number=lambda s: s.isdigit()).strip()
        states[key] = "unknown" if value in ("", "None") else value
    return [states[key] for key, _ in templates]


def history(events, t):
    # Only count records in (t - 300 seconds, t]. Zero crossings is a known zero.
    count = bisect_right(events, t)
    recent = count - bisect_right(events, t - timedelta(minutes=5))
    return count, events[count - 1] if count else None, recent / 300


def replay(day, car, gate, cutoff, output):
    def at(clock):
        return datetime.combine(day, time.fromisoformat(clock), CST)

    def series(path, device):
        log = read_log(path, device, day)
        if len(log) != max(log):
            raise ValueError(f"{device} ordinal gap. Investigate before replay.")
        return [stamp.replace(tzinfo=CST) for stamp in log.values()]

    ins, outs = series(car, "Car"), series(gate, "Gate")
    end = at(cutoff)
    templates = load_templates()
    samples = SAMPLES.get(day, {})
    reference = at("21:18") if day == date(2026, 12, 19) else None

    def error(eta):
        return round((eta - reference).total_seconds() / 60, 2) if eta and reference else ""

    # Include the original audit instants as well as regular one-minute readings.
    times = {at("20:30") + timedelta(minutes=i) for i in range(91)}
    with output.open("x", newline="", encoding="utf-8") as stream:
        writer = csv.writer(stream)
        writer.writerow("local phase in out signed in_per_min out_per_min baseline candidate margin_min lor igloo ha_in ha_out ha_display provisional_reference baseline_error_min candidate_error_min ha_error_min".split())
        for t in sorted(times | {at(h) for h in samples} | {end}):
            e, a, rin = history(ins, t)
            x, b, rout = history(outs, t)
            if not a or not b:
                raise ValueError("Both counters need a known pre-replay baseline")
            phase, eta, margin, lor, igloo = render(templates, t, end, e, x, a, b, rin, rout)
            base = max(t, end) + timedelta(seconds=(e-x)/rout) if e > x and rout else None
            he, hx, shown = samples.get(t.strftime("%H:%M:%S"), ("", "", ""))
            writer.writerow([t, phase, e, x, e-x, round(rin*60, 2), round(rout*60, 2),
                             base or "", eta, margin, lor, igloo, he, hx, shown,
                             reference or "", error(base), error(as_datetime(eta)),
                             error(at(shown)) if shown else ""])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("day", type=date.fromisoformat)
    parser.add_argument("car", type=Path)
    parser.add_argument("gate", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--cutoff", default="21:00", help="effective admission cutoff HH:MM CST")
    args = parser.parse_args()
    replay(**vars(args))
