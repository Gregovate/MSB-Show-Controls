"""Exercise one-batch food reads without credentials, device calls or writes."""
from pathlib import Path
import sys
import types
import unittest
from unittest.mock import Mock, patch

# Load the integration's pure sheet modules without requiring an installed HA core.
pkg = types.ModuleType("food_test_component")
pkg.__path__ = [str(Path(__file__).resolve().parents[3] / "ha/custom_components/msb_show_sheet")]
sys.modules[pkg.__name__] = pkg
from food_test_component.food import cart_milestone, food_snapshot, read_food


def values(park=12928, extra=891, total=13819, goal=145000, *, year=2026, count=6):
    return [{"values": data} for data in (
        [["Season", "Open / planned", "Food goal", "Food incl. non-park"],
         [year - 1, 32, 127000, 132979], [year, 34, goal, total]],
        [["Park food", "Food reports"], [120000, 32], [park, count]],
        [["Non-Park Food", "", extra]], [[year]],
    )]


class FoodTests(unittest.TestCase):
    def test_same_read_for_corrections_and_separate_sources(self):
        client = Mock()
        client.http_client.values_batch_get.side_effect = [
            {"valueRanges": values()}, {"valueRanges": values(12500, 550, 13050)}]
        with patch("food_test_component.car_sheet.sheets_client", return_value=client):
            a, b = [read_food("existing-key", "existing-book", 2026) for _ in range(2)]
        self.assertEqual((a["park_lbs"], a["additional_lbs"], a["total_lbs"], a["goal_lbs"],
                          a["goal_percent"]), (12928, 891, 13819, 145000, 9.5))
        self.assertEqual((b["total_lbs"], b["goal_percent"]), (13050, 9.0))
        self.assertEqual(client.http_client.values_batch_get.call_count, 2)
        self.assertTrue(all(c[0] == "values_batch_get" for c in client.http_client.method_calls))

    def test_season_rollover_and_missing_tab(self):
        self.assertEqual(food_snapshot(values(1, 2, 3, 100, year=2027), 2027)["total_lbs"], 3)
        with self.assertRaises(ValueError):
            food_snapshot(values(), 2027)
        with self.assertRaises(ValueError):
            food_snapshot(values()[:-1], 2026)

    def test_no_reports_differs_from_reported_zero(self):
        self.assertIsNone(food_snapshot(values("", 6, 6, count=0), 2026)["park_lbs"])
        self.assertEqual(food_snapshot(values(0, 0, 0, count=1), 2026)["goal_percent"], 0.0)
        with self.assertRaises(ValueError):
            food_snapshot(values("", 0, "", count=0), 2026)

    def test_reject_inconsistency_errors_and_ambiguous_year(self):
        dup = values()
        dup[0]["values"].append(dup[0]["values"][-1])
        for blocks in [dup, values(total=111), values(goal=0), values(park="#REF!"),
                       values(park=-1), values(park=True), values(extra=1.5), values(goal=float("inf"))]:
            with self.assertRaises(ValueError):
                food_snapshot(blocks, 2026)


    def test_cart_exact_thresholds_and_skipped_marks(self):
        for hundredths, expected in [(0, 0), (949, 0), (950, 10), (1000, 10), (1949, 10),
                                    (1950, 20), (4500, 40), (9950, 100), (11000, 110)]:
            self.assertEqual(cart_milestone(hundredths, 10000), expected)
