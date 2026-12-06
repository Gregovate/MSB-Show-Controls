"""Replay Gate and HA events through the installed opening-reset templates."""
from ast import literal_eval
from datetime import datetime
from pathlib import Path
import re
import unittest
from zoneinfo import ZoneInfo

from jinja2 import Environment
import yaml

YAML = Path(__file__).resolve().parents[2] / "ha/packages/kiosk_alerts.yaml"
PACKAGE = yaml.safe_load(YAML.read_text())
WATCH = "sensor.msb_gate_reset_watch"
EXITS = "sensor.msb_gate_counter_exit_cars"


class ResetWatch(unittest.TestCase):
    def setUp(self):
        self.attrs = {}
        self.states = {EXITS: "3", "input_datetime.msb_show_start_time": "17:00:00",
                       "input_number.gatecounter_start_offset_min": "10",
                       "input_datetime.msb_show_down_date": "2026-12-24",
                       "binary_sensor.msb_show_season": "on", "input_boolean.msb_show_force_close": "off"}
        self.env = Environment()
        self.env.filters["regex_match"] = lambda value, pattern: re.match(pattern, value) is not None
        self.env.globals.update(states=lambda k: self.states.get(k, "unknown"),
                                state_attr=lambda name, key: self.attrs.get(key),
                                is_state=lambda k, value: self.states.get(k) == value,
                                now=lambda: self.clock, as_timestamp=lambda dt: dt.timestamp(),
                                today_at=lambda s: self.clock.replace(hour=int(s[:2]), minute=int(s[3:5]), second=0),
                                strptime=lambda s, fmt, fallback: datetime.strptime(s, fmt) if s else fallback)
        self.watch = PACKAGE["template"][1]

    def tick(self, time, event="clock", daily=None, report=None):
        self.clock = datetime.fromisoformat("2026-12-05 " + time).replace(tzinfo=ZoneInfo("America/Chicago"))
        trigger = {"id": event, "from_state": {"state": self.states[EXITS]}}
        if daily is not None:
            self.states[EXITS] = str(daily)
        if event == "heartbeat":
            trigger["payload_json"] = report
        values = {"trigger": trigger}
        def render(body):
            # HA strips rendered text before parsing numbers, booleans and mappings.
            text = self.env.from_string(body).render(values).strip()
            try:
                return literal_eval(text)
            except (ValueError, SyntaxError):
                return text
        for action in self.watch["actions"]:
            values.update({k: render(v) for k, v in action["variables"].items()})
        sensor = self.watch["sensor"][0]
        result = render(sensor["state"])
        self.attrs = {k: render(v) for k, v in sensor["attributes"].items()}
        self.states[WATCH] = result
        return result

    def beat(self, time, count, daily=None, sample=None):
        return self.tick(time, "heartbeat", daily, {"now": "2026-12-05 " + (sample or time), "exit": count})

    def test_saturday_stale_three_and_separate_heartbeat_alarm(self):
        self.beat("17:09:30", 3, sample="13:00:43")
        self.assertEqual(self.tick("17:10:45"), "Unconfirmed")
        self.assertEqual(int(self.attrs["before_exits"]), 3)
        self.assertEqual(self.beat("18:17:29", 283, daily=283), "Unconfirmed")

    def test_fresh_nonzero_and_stuck_badge(self):
        self.beat("17:09:58", 3)
        self.assertEqual(self.beat("17:10:45", 3), "Unconfirmed")
        self.assertEqual(self.beat("17:10:48", 0), "Unconfirmed")

    def test_car_leaves_before_next_heartbeat(self):
        self.beat("17:09:45", 3)
        self.tick("17:10:02", "zero", 0)
        self.assertEqual(self.beat("17:10:15", 1, daily=1), "Confirmed")
        self.assertEqual(self.tick("17:10:45"), "Confirmed")
        self.assertEqual(self.tick("19:30:00"), "Confirmed")

    def test_stale_and_fresh_zero(self):
        self.tick("17:09:45", daily=0)
        self.assertEqual(self.beat("17:10:45", 0, sample="17:09:59"), "Unconfirmed")
        self.assertEqual(self.beat("17:10:49", 0), "Confirmed")

    def test_closure_late_install_and_offset(self):
        self.states["input_number.gatecounter_start_offset_min"] = "12"
        self.assertEqual(self.tick("17:10:45"), "Waiting")
        self.assertEqual(self.tick("17:12:45"), "Unconfirmed")
        self.assertEqual(self.tick("18:30:00"), "Unconfirmed")
        self.assertEqual(self.attrs["before_exits"], "unknown")
        self.states["input_boolean.msb_show_force_close"] = "on"
        self.assertEqual(self.tick("18:30:15"), "Not scheduled")
