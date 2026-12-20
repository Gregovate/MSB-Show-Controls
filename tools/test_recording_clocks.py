"""GAL | Offline rendering tests for the actual Clock Health MQTT template."""
from datetime import datetime, timedelta
from pathlib import Path
import math
import unittest

import yaml
from jinja2 import StrictUndefined
from jinja2.sandbox import ImmutableSandboxedEnvironment


class RecordingClocks(unittest.TestCase):
    def setUp(self):
        path = Path(__file__).resolve().parents[1] / "ha/dashboard/overview.yaml"
        view, = [v for v in yaml.safe_load(path.read_text(encoding="utf-8"))["views"]
                 if v.get("path") == "clock-health"]
        env = ImmutableSandboxedEnvironment(undefined=StrictUndefined)
        self.template = env.from_string(view["cards"][0]["content"])
        self.now = datetime(2026, 12, 18, 13, 50)
        self.car = dict(system=str(self.now), source="NTP", pending=False,
                        active="192.168.3.1", lastServer="192.168.3.1", rtcHealth="Aligned",
                        rtcOffsetMs=0, rtcUncertaintyMs=0, rtcLastSync="Unavailable",
                        rtcCorrectionMs=None)
        self.gate = dict(self.car, system=str(self.now-timedelta(seconds=14)))

    def render(self):
        def attr(entity, key):
            return (self.car if "_car_" in entity else self.gate).get(key)
        return self.template.render(state_attr=attr, has_value=lambda _: True,
                                    now=lambda: self.now, is_number=math.isfinite,
                                    strptime=lambda v, f, default: datetime.strptime(v, f) if v != "None" else default)

    def test_limit(self):
        self.assertIn("PASS · 0 ms", self.render())
        self.car.update(rtcOffsetMs=-400, rtcUncertaintyMs=50)
        self.gate.update(rtcOffsetMs=449, rtcUncertaintyMs=100)
        for c, label in [(449, "PASS · 999"), (450, "FAIL · 1000"), (451, "FAIL · 1001")]:
            self.gate["rtcOffsetMs"] = c
            result = self.render()
            self.assertIn(label, result)
            self.assertIn("Gate ahead", result)

    def test_unverified(self):
        for change in [dict(rtcOffsetMs=None), dict(rtcUncertaintyMs=-1), dict(rtcOffsetMs=False),
                       dict(rtcUncertaintyMs=None), dict(rtcOffsetMs="0"), dict(system=None),
                       dict(system=str(self.now-timedelta(seconds=60))), dict(rtcHealth="Measuring"),
                       dict(pending=True), dict(source="RTC"), dict(lastServer="different"),
                       dict(active="backup", lastServer="backup")]:
            with self.subTest(change=change):
                self.gate = dict(self.car, **change)
                self.assertIn("UNVERIFIED", self.render())

    def test_matching_backup(self):
        for item in [self.car, self.gate]:
            item.update(active="time.cloudflare.com", lastServer="time.cloudflare.com")
        self.assertIn("PASS · 0 ms", self.render())


if __name__ == "__main__":
    unittest.main()
