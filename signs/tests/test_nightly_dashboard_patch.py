"""Verify the installer preserves operator-edited cameras and all unrelated cards."""
from copy import deepcopy
from pathlib import Path
import sys
import unittest

from jinja2 import Environment
import yaml

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools"))
from install_nightly_traffic import audit_kind, patch_balance, patch_dashboard, walk


class DashboardPatch(unittest.TestCase):
    def test_balance_card_never_estimates_from_stale_gate_exits(self):
        tracked = yaml.safe_load((ROOT / "ha/dashboard/overview.yaml").read_text())
        live = deepcopy(tracked)
        card, = [c for c in walk(live) if audit_kind(c) == "balance"]
        card["content"] = "Gate sample · Kiosk entries − exits"
        patched = patch_balance(live)
        self.assertEqual(patched, tracked)
        template, = [c["content"] for c in walk(patched) if audit_kind(c) == "balance"]
        states = {"sensor.msb_car_counter_enter_cars": "399", "sensor.msb_gate_counter_exit_cars": "3"}
        env = Environment()
        env.globals.update(states=lambda name: states.get(name, "unknown"),
                           is_number=lambda value: str(value).lstrip("-").isdigit())
        for value in ("unknown", "unavailable", "0", "138"):
            with self.subTest(value=value):
                states["sensor.msb_in_park_cars_canonical"] = value
                message = env.from_string(template).render()
                self.assertNotIn("396", message)
                self.assertIn(f"{value} cars in park" if value.isdigit() else "Occupancy unavailable", message)

    def test_preserves_custom_camera_and_is_repeatable(self):
        dashboard = yaml.safe_load((ROOT / "ha/dashboard/overview.yaml").read_text())
        view, = [v for v in dashboard["views"] if v.get("path") == "car-count-audit"]
        cards = list(walk(view))
        camera = next(c for c in cards if c.get("type") == "custom:webrtc-camera")
        camera["entity"] = "camera.operator_selection"
        expected = deepcopy(dashboard)
        clock = next(c for c in cards if c.get("type") == "clock")
        balance = next(c for c in cards if "Gate sample" in c.get("content", ""))
        for card in (clock, balance):
            self.assertEqual(card.pop("grid_options")["columns"], 6)
        self.assertEqual(patch_dashboard(dashboard, overview=True), expected)
        for section in view["sections"]:
            section["cards"] = [c for c in section["cards"] if c.get("type") != "clock"]
        for c in cards:
            body = c.get("content", "")
            if "msb_gate_accepted_exit_timing" in body:
                c["content"] = "{{ states('sensor.msb_gate_counter_exit_a_b_follow_ms') }}"
            if "msb_in_park_cars_canonical" in body and "Gate sample" in body:
                c["content"] = "Gate sample · Kiosk entries − exits"
        self.assertEqual(patch_dashboard(dashboard, overview=True), expected)
        self.assertEqual(patch_dashboard(expected, overview=True), expected)
