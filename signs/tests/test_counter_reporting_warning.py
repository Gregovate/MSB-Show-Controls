"""Replay the December 5 dashboard fault against the park's alert templates."""
from datetime import datetime, timedelta
from pathlib import Path
import unittest
from zoneinfo import ZoneInfo

import yaml
from jinja2 import Environment


class CounterReportingWarning(unittest.TestCase):
    def test_stale_heartbeat_while_online_and_recovery(self):
        path = Path(__file__).resolve().parents[2] / "ha/packages/kiosk_alerts.yaml"
        package = yaml.safe_load(path.read_text())
        now = datetime(2026, 12, 5, 18, 13, 19, tzinfo=ZoneInfo("America/Chicago"))
        state = {}
        env = Environment()

        def as_timestamp(value, default=None):
            if isinstance(value, datetime):
                return value.timestamp()
            try:
                return datetime.fromisoformat(value).timestamp()
            except ValueError:
                return default

        env.globals.update(states=lambda name: state.get(name, "unknown"),
                           now=lambda: now, as_timestamp=as_timestamp)
        signal = env.from_string(package["template"][0]["sensor"][0]["state"])
        rule = package["automation"][0]
        decision = rule["actions"][-1]
        cleared = env.from_string(decision["if"][0]["value_template"])
        notice = decision["else"][0]
        message = env.from_string(notice["data"]["message"])
        dismissal = decision["then"][0]
        self.assertEqual(notice["action"], "persistent_notification.create")
        self.assertEqual(dismissal["action"], "persistent_notification.dismiss")
        self.assertEqual(notice["data"]["notification_id"], dismissal["data"]["notification_id"])
        for key in ("gate", "car"):
            state[f"sensor.msb_{key}_counter_msb_{key}_counter_status_2"] = "online"
        for gate_age, car_age, affected in [(0, 0, ()), (18000, 0, ("Gate",)),
                                            (300, 300, ("Gate", "Car")), (0, 300, ("Car",)), (0, 0, ())]:
            with self.subTest(gate_age=gate_age, car_age=car_age):
                for key, age in (("gate", gate_age), ("car", car_age)):
                    stamp = now - timedelta(seconds=age)
                    state[f"sensor.msb_{key}_counter_{key}_counter_heartbeat"] = stamp.isoformat()
                health = signal.render().strip()
                self.assertEqual(cleared.render(health=health).strip(), str(not affected))
                for label in ("Gate", "Car"):
                    self.assertEqual(label + " Counter" in message.render(health=health), label in affected)
        self.assertIn("monitoring unavailable", message.render(health="unavailable"))
