"""Exercise the actual generated HA payload, bridge playlist and mocked sACN."""
from datetime import datetime
from unittest.mock import patch
import unittest

from test_signs import ZONE, engine, bridge, payload, state_fixture, FakeSender

FOOD = "sensor.msb_season_food_total"
FONT = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"


class HolidayRotation(unittest.TestCase):
    def setUp(self):
        self.state = state_fixture()
        self.state[FOOD] = "116000"
        self.attrs = {FOOD: {"season": 2026, "goal_percent": 80.0,
                             "reporting_day": "2026-12-24"}}

    def config(self, when="2026-12-24T18:00:00"):
        return payload(self.state, when, self.attrs)

    def items(self, when="2026-12-24T18:00:00", sign="HWY 42"):
        return engine.playlist(self.config(when), sign, datetime.now(ZONE))[0]

    def test_six_screens_and_front_entrance(self):
        cfg = self.config()
        self.assertFalse(cfg["ha"]["gates_open"])
        self.assertFalse(cfg["ha"]["admitting"])
        self.assertEqual(cfg["ha"]["schedule_status"], "Scheduled closure")
        expected = [["CLOSED", "TONIGHT"], ["MERRY", "CHRISTMAS!"],
                    ["OPEN DEC 25", "5:00 PM"], ["THANK YOU!", ""],
                    ["FOOD GOAL", "80.0%"], ["7 NIGHTS LEFT", "THRU DEC 31"]]
        self.assertEqual([m["lines"] for m in self.items()], expected)
        self.assertEqual([m["lines"] for m in self.items(sign="Front Entrance")],
                         [expected[0], expected[2]])
        with patch.object(bridge, "FONT", FONT):
            for m in self.items():
                self.assertEqual(len(bridge.render(m)[1]), 16)

    def test_reporting_day_rollover_and_invalid_food_only_hide_one_screen(self):
        for when, reporting_day, valid in [
            ("2026-12-24T05:00:00", "2026-12-23", True),
            ("2026-12-24T15:29:59", "2026-12-23", True),
            ("2026-12-24T15:30:00", "2026-12-23", False),
            ("2026-12-24T15:30:00", "2026-12-24", True),
            ("2026-12-24T18:00:00", "2026-12-23", False),
            ("2026-12-24T18:00:00", "2026-12-24", True),
        ]:
            self.attrs[FOOD]["reporting_day"] = reporting_day
            with self.subTest(when=when, reporting_day=reporting_day):
                self.assertEqual(914 in [m["id"] for m in self.items(when)], valid)
        for changes in [{"season": 2025}, {"goal_percent": None}, {"goal_percent": -1}]:
            with patch.dict(self.attrs[FOOD], changes):
                self.assertEqual([m["id"] for m in self.items()], [910, 911, 912, 913, 915])
        self.state[FOOD] = "unavailable"
        self.assertEqual([m["id"] for m in self.items()], [910, 911, 912, 913, 915])
        self.state[FOOD] = "150000"
        self.attrs[FOOD]["goal_percent"] = 103.4
        self.assertIn(["FOOD GOAL", "103.4%"], [m["lines"] for m in self.items()])

    def test_automatic_countdown_and_normal_operation(self):
        self.assertNotIn(916, [m["id"] for m in self.items("2026-12-23T18:00:00")])
        for day in range(25, 32):
            when = f"2026-12-{day}T18:00:00"
            cfg = self.config(when)
            self.assertTrue(cfg["ha"]["gates_open"])
            self.assertFalse(cfg["ha"]["scheduled_closure"])
            hwy = {m["id"]: m["lines"] for m in self.items(when)}
            self.assertIn(12, hwy)  # existing counts remain
            self.assertIn(16, hwy)  # existing admission deadline remains
            self.assertEqual(hwy[916], ["FINAL NIGHT", "TONIGHT"] if day == 31 else
                             [f"{32-day} NIGHTS LEFT", "THRU DEC 31"])
            self.assertNotIn(916, [m["id"] for m in self.items(when, "Front Entrance")])
        self.assertEqual([m["lines"] for m in self.items("2026-12-31T21:30:00")],
                         [["THANK YOU", "SEE YOU NEXT YEAR"]])
        self.assertNotIn(916, [m["id"] for m in self.items("2027-01-01T18:00:00")])

    def test_windows_and_reopening(self):
        for when, active in [
            ("2026-12-24T04:59:59", False), ("2026-12-24T05:00:00", True),
            ("2026-12-24T08:00:00", True), ("2026-12-24T12:00:00", True),
            ("2026-12-24T16:00:00", True),
            ("2026-12-24T16:59:59", True), ("2026-12-24T17:00:00", True),
            ("2026-12-24T21:59:59", True), ("2026-12-24T22:00:00", False),
            ("2026-12-25T00:00:00", False), ("2026-12-25T16:45:00", False),
        ]:
            with self.subTest(when=when):
                self.assertEqual(bool(self.config(when)["ha"]["scheduled_closure"]), active)
                if when.startswith("2026-12-24") and not active:
                    self.assertEqual(self.items(when), [])
        self.assertTrue(self.config("2026-12-25T17:00:00")["ha"]["gates_open"])
        self.state["input_datetime.msb_show_start_time"] = "18:30:00"
        self.assertEqual(self.items("2026-12-24T04:59:59"), [])
        self.assertIn(["OPEN DEC 25", "6:30 PM"], [m["lines"] for m in self.items("2026-12-24T05:00:00")])
        self.assertIn(["OPEN DEC 25", "6:30 PM"], [m["lines"] for m in self.items("2026-12-24T18:30:00")])
        self.state.update({"input_number.show_end_extension_min": "90",
                           "input_text.msb_traffic_extension_date": "20261224"})
        self.assertEqual(self.items("2026-12-24T22:00:00"), [])

    def test_priority_and_missing_calendar(self):
        with patch.dict(self.state, {"input_select.msb_signs_admission_state": "Clearing queue",
                                    "input_boolean.msb_signs_special_event_enabled": "on",
                                    "input_datetime.msb_signs_special_event_date": "2026-12-24"}):
            self.assertFalse(self.config()["ha"]["admitting"])
            self.assertEqual(self.items()[0]["id"], 910)
        with patch.dict(self.state, {"input_boolean.msb_signs_weather_closed": "on"}):
            self.assertEqual([m["id"] for m in self.items()], [900])
        for key in ("input_boolean.msb_signs_enabled", "input_datetime.msb_show_down_date"):
            with patch.dict(self.state, {key: "unavailable"}):
                self.assertEqual(self.items(), [])
        with patch.dict(self.state, {"input_boolean.msb_show_force_close": "on"}):
            self.assertEqual(self.items(), [])

    def test_shifted_calendar_and_prior_overnight_extension(self):
        with patch.dict(self.state, {"input_datetime.msb_show_down_date": "2026-12-26"}):
            self.assertTrue(self.config()["ha"]["gates_open"])
            self.assertEqual(self.config()["ha"]["season_countdown"], ["7 NIGHTS LEFT", "THRU DEC 31"])
            self.assertFalse(any(m["id"] == 911 for m in self.items("2026-12-26T18:00:00")))
        with patch.dict(self.state, {"input_datetime.msb_show_end_time": "23:50:00",
                                    "input_number.show_end_extension_min": "25",
                                    "input_text.msb_traffic_extension_date": "20261223"}):
            self.assertTrue(self.config("2026-12-24T00:10:00")["ha"]["gates_open"])
            self.assertFalse(self.config("2026-12-24T00:10:00")["ha"]["scheduled_closure"])

    def test_continuous_rotation_interrupts_lor_and_releases_at_end(self):
        cfg = self.config()
        sign = bridge.Sign("HWY 42", "127.0.0.1")
        sign.phase = "lor"
        with patch.object(bridge.sacn, "sACNsender", FakeSender), patch.object(bridge, "FONT", FONT):
            for i, expected in enumerate([910, 911, 912, 913, 914, 915, 910]):
                sign.apply_snapshot(cfg, datetime.now(ZONE), i * 7)
                self.assertEqual(sign.current, expected)
                self.assertEqual(sign.phase, "overlay")
                self.assertIsNotNone(sign.sender)
            sign.apply_snapshot(self.config("2026-12-24T22:00:00"), datetime.now(ZONE), 43)
            self.assertIsNone(sign.sender)

    def test_legacy_schema3_still_valid_and_new_fields_validated(self):
        cfg = self.config()
        del cfg["ha"]["scheduled_closure"]
        del cfg["ha"]["season_countdown"]
        engine.validate(cfg)
        self.assertEqual(engine.playlist(cfg, "HWY 42", datetime.now(ZONE))[0][0]["id"], 901)
        cfg["ha"]["scheduled_closure"] = [{"id": 910, "lines": ["CLOSED"]}]
        with self.assertRaises(AssertionError):
            engine.validate(cfg)
