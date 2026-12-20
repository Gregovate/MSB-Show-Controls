"""Run synthetic checks without arguments or replay a winter show with DAY CAR_ZIP GATE_ZIP."""
import argparse
import ast
import sys
import unittest
from bisect import bisect_right
from datetime import date, datetime, timedelta
from pathlib import Path
from types import SimpleNamespace

import yaml
from jinja2 import Environment, StrictUndefined
from measure_counter_trips import read_log

PACKAGE = Path(__file__).resolve().parents[1] / 'ha/packages/exit_slowdown.yaml'


class Watch:
    """Evaluate all attributes and state against the same previous snapshot, as in HA."""
    def __init__(self):
        spec = yaml.safe_load(PACKAGE.read_text(encoding='utf-8'))['template'][0]['sensor'][0]
        compile_template = Environment(undefined=StrictUndefined).from_string
        self.state = compile_template(spec['state'])
        self.attrs = {k: compile_template(v) for k, v in spec['attributes'].items()}
        self.old = SimpleNamespace(state='unknown', attributes={})

    def tick(self, t, n, x, gate='on'):
        data = {'binary_sensor.msb_show_open': gate,
                'sensor.msb_in_park_cars_canonical': str(n),
                'sensor.msb_gate_counter_exit_cars': str(x)}
        ctx = dict(this=self.old, states=data.__getitem__, now=lambda: t)
        state = self.state.render(**ctx).strip()
        attrs = {k: ast.literal_eval(v.render(**ctx).strip()) for k, v in self.attrs.items()}
        self.old = SimpleNamespace(state=state, attributes=attrs)
        return state


class ExitTest(unittest.TestCase):
    def setUp(self):
        self.watch, self.t, self.x = Watch(), datetime(2026, 12, 19, 17), 0
        for _ in range(16):
            self.step(5)

    def step(self, count, n=120, gate='on', minutes=1):
        self.t += timedelta(minutes=minutes)
        self.x += count
        return self.watch.tick(self.t, n, self.x, gate)

    def test_stop_and_recovery(self):
        states = [self.step(0) for _ in range(22)]
        self.assertEqual(states, ['Monitoring'] * 2 + ['Slowdown'] * 20)
        self.assertEqual([self.step(4) for _ in range(4)], ['Slowdown'] * 3 + ['Monitoring'])

    def test_brief_pause(self):
        self.assertNotIn('Slowdown', [self.step(i) for i in (0, 5, 5, 5)])

    def test_low_and_closed(self):
        self.assertEqual([self.step(0, 79) for _ in range(5)], ['Low occupancy'] * 5)
        self.assertEqual(self.step(0, gate='off'), 'Idle')

    def test_bad_data(self):
        self.assertEqual(self.step(0, 'unavailable'), 'Check counters')
        self.assertEqual(self.step(0), 'Sampling')
        self.assertEqual(self.step(-1), 'Check counters')

    def test_gap(self):
        self.assertEqual(self.step(0, minutes=2), 'Sampling')

    def test_boundary(self):
        self.assertEqual([self.step(3) for _ in range(4)], ['Monitoring'] * 3 + ['Slowdown'])


def replay(day, car, gate):
    # Only the normal 5-9 PM admission window. No simulated alerts after closing.
    def series(path, device):
        events = read_log(path, device, day)
        if len(events) != max(events):
            raise ValueError('Investigate missing ordinals first')
        return list(events.values())

    ins, outs = series(car, 'Car'), series(gate, 'Gate')
    watch = Watch()
    for i in range(240):
        t = datetime.combine(day, datetime.min.time()) + timedelta(hours=17, minutes=i)
        x = bisect_right(outs, t)
        n = bisect_right(ins, t) - x
        previous = watch.old.state
        state = watch.tick(t, n, x)
        if state != previous and 'Slowdown' in (state, previous):
            a = watch.old.attributes
            print(t, state, n, a['recent_cpm'], a['reference_cpm'])


if __name__ == '__main__':
    if len(sys.argv) == 1:
        unittest.main()
    else:
        parser = argparse.ArgumentParser(description=__doc__)
        parser.add_argument('day', type=date.fromisoformat)
        parser.add_argument('car', type=Path)
        parser.add_argument('gate', type=Path)
        replay(**vars(parser.parse_args()))
