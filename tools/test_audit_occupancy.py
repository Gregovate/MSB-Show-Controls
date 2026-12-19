import unittest
import yaml
from install_audit_occupancy import audit, patch, OVERVIEW, CAMERA


class AuditTest(unittest.TestCase):
    def test_install_and_repeat(self):
        expected = yaml.safe_load(OVERVIEW.read_text(encoding="utf-8"))
        expected["views"].append({"path": "local"})
        gate, traffic = audit(expected)[1:]
        self.assertEqual(gate["cards"][-1]["entity"], CAMERA)
        self.assertEqual(gate["cards"][-1]["media"], "video")
        self.assertTrue(gate["cards"][-1]["muted"])
        self.assertEqual(traffic["cards"][3]["type"], "custom:msb-show-occupancy")
        fixed = traffic["cards"][3]
        traffic["cards"][3] = {"type": "history-graph", "title": "Cars in park · last 6 hours",
                                "hours_to_show": 6, "grid_options": {"columns": "full"},
                                "entities": [{"entity": fixed["entity"], "name": "Cars in park"}]}
        upgraded = patch(expected)
        traffic["cards"][3] = fixed
        self.assertEqual(upgraded, expected)
        for section, index in [(gate, -1), (traffic, 3)]:
            card = section["cards"].pop(index)
            updated = patch(expected)
            section["cards"].insert(len(section["cards"]) if index == -1 else index, card)
            self.assertEqual(updated, expected)
            self.assertEqual(patch(updated), updated)
        gate["cards"][-1]["muted"] = False
        with self.assertRaises(ValueError):
            patch(expected)
