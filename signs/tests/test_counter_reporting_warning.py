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

        def as_datetime(value, default=None):
            try:
                return datetime.fromisoformat(value)
            except ValueError:
                return default

        env.globals.update(as_datetime=as_datetime, is_state=lambda name, value: state.get(name) == value,
                           states=lambda name: state.get(name, "unknown"),
                           now=lambda: now, as_timestamp=as_timestamp)
        signal = env.from_string(package["template"][0]["sensor"][0]["state"])
        rule = package["automation"][0]
        decision = rule["actions"][-1]
        cleared = env.from_string(decision["if"][0]["value_template"])
        notice = decision["else"][0]
        message = env.from_string(rule["actions"][-2]["variables"]["detail"])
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

    def test_phone_and_panel_receive_both_faults(self):
        path = Path(__file__).resolve().parents[2] / "ha/packages/kiosk_alerts.yaml"
        package = yaml.safe_load(path.read_text())
        clock = datetime(2026, 12, 5, 17, 10, 45, tzinfo=ZoneInfo("America/Chicago"))
        current = {"sensor.msb_gate_reset_watch": "Unconfirmed", "sensor.msb_gate_counter_exit_cars": "3",
                   "input_text.msb_counter_alarm_phone": "notify.mobile_app_operator"}
        for key, sample in (("car", clock), ("gate", clock.replace(hour=13, minute=0))):
            current[f"sensor.msb_{key}_counter_msb_{key}_counter_status_2"] = "online"
            current[f"sensor.msb_{key}_counter_{key}_counter_heartbeat"] = sample.replace(tzinfo=None).isoformat()
        attrs = {"deadline_epoch": int(clock.replace(second=0).timestamp()), "before_exits": 3}
        env = Environment()
        env.globals.update(states=lambda name: current.get(name, "unknown"),
                           is_state=lambda name, value: current.get(name) == value,
                           state_attr=lambda name, attr: attrs[attr], now=lambda: clock,
                           as_timestamp=lambda stamp, default=None: stamp.timestamp(),
                           as_datetime=lambda v, default=None: datetime.fromtimestamp(v, clock.tzinfo)
                           if isinstance(v, int) else datetime.fromisoformat(v))
        health = env.from_string(package["template"][0]["sensor"][0]["state"]).render().strip()
        self.assertIn("Gate Counter: check heartbeat", health)
        self.assertIn("opening reset unconfirmed", health)
        rule = package["automation"][0]["actions"]
        detail = env.from_string(rule[-2]["variables"]["detail"]).render(health=health)
        self.assertIn("Expected Gate reset 17:10", detail)
        self.assertIn("before reset 3", detail)
        phone = env.from_string(rule[-3]["variables"]["phone_action"]).render()
        panel, mobile = rule[-1]["else"]
        self.assertEqual(panel["action"], "persistent_notification.create")
        self.assertEqual(env.from_string(mobile["then"][0]["action"]).render(phone_action=phone),
                         "notify.mobile_app_operator")
        self.assertEqual(panel["data"]["message"], mobile["then"][0]["data"]["message"])
