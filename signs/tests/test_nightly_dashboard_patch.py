"""Verify the installer preserves operator-edited cameras and all unrelated cards."""
from copy import deepcopy
from pathlib import Path
import sys
import unittest

import yaml

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools"))
from install_nightly_traffic import patch_dashboard, walk


class DashboardPatch(unittest.TestCase):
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
