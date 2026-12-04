"""Exercise the installed HA payload and released bridge, using the operator's slot."""
from datetime import datetime
import unittest

from test_signs import ZONE, engine, bridge, patch, payload, state_fixture


class FoodSlotTests(unittest.TestCase):
    when = "2026-12-03T19:00:00"
    entity = "sensor.msb_season_food_total"

    def setUp(self):
        self.state = state_fixture()
        self.state.update({
            self.entity: "13819",
        })
        self.attrs = {self.entity: {"season": 2026, "goal_percent": 9.5,
                                    "reporting_day": "2026-12-03"}}

    def playlists(self):
        cfg = payload(self.state, self.when, self.attrs)
        return [engine.playlist(cfg, sign, datetime.now(ZONE))[0]
                for sign in ("HWY 42", "Front Entrance")]

    def test_both_signs_render_current_and_corrected_values(self):
        for weight, pct, expected in [("13819", 9.5, "13,819"), ("14500", 10, "14,500"), ("0", 0, "0")]:
            self.state[self.entity] = weight
            self.attrs[self.entity]["goal_percent"] = pct
            for items in self.playlists():
                slot = next(m for m in items if m["id"] == 17)
                self.assertEqual(slot["lines"], [expected + " LBS", f"{pct:.1f}% OF GOAL"])
                self.assertEqual((slot["seconds"], slot["background"], slot["text_color"]),
                                 (7, (0, 0, 12), (100, 100, 100)))
                with patch.object(bridge, "FONT", "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"):
                    self.assertEqual(len(bridge.render(slot)[1]), 16)

    def test_percentage_only_suppressed_on_stale_wrong_season_or_unavailable(self):
        self.state["input_text.msb_signs_message_17_line1"] = "FOOD"
        for value, attrs in [
            ("unknown", {}), ("unavailable", {}), ("13819", {"goal_percent": None}),
            ("13819", {"season": 2025}), ("13819", {"reporting_day": "2026-12-02"}),
            ("13819", {"reporting_day": "2026-12-04"}),
        ]:
            with self.subTest(value=value, attrs=attrs):
                self.state[self.entity] = value
                with patch.dict(self.attrs[self.entity], attrs):
                    for items in self.playlists():
                        self.assertNotIn(17, [m["id"] for m in items])
                        self.assertIn(12, [m["id"] for m in items])

    def test_literal_text_remains_an_operator_choice(self):
        self.state["input_text.msb_signs_message_17_line1"] = "THANK YOU"
        self.state["input_text.msb_signs_message_17_line2"] = "FOOD DONORS"
        del self.state[self.entity]
        for items in self.playlists():
            self.assertEqual(next(m["lines"] for m in items if m["id"] == 17),
                             ["THANK YOU", "FOOD DONORS"])
