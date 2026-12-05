"""Exercise slot 17 cutover, rollback and loaded-publisher checks without park access."""
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import MagicMock, patch

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "tools"))
import update_food_slot as slot


class Helpers:
    def __init__(self):
        self.lines = dict(zip(slot.LINES, ["4,505 LBS", "3.1% OF GOAL"]))
        self.ready = True
        self.writes = []

    def verify_publisher(self):
        if not self.ready:
            raise ValueError("unavailable")

    def read(self, entity):
        return self.lines[entity]

    def write(self, entity, value):
        self.writes.append(entity)
        self.lines[entity] = value


class SlotInstallTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.folder = Path(folder.name)
        self.ha = Helpers()
        self.original = self.ha.lines.copy()

    def test_only_two_fields_and_backup_roundtrip(self):
        slot.configure(self.ha, self.folder)
        self.assertEqual(self.ha.lines, slot.LINES)
        backup, = self.folder.iterdir()
        self.assertEqual(json.loads(backup.read_text())["lines"], self.original)
        slot.configure(self.ha, self.folder)
        self.assertEqual(self.ha.writes, list(slot.LINES))
        slot.configure(self.ha, self.folder, backup)
        self.assertEqual(self.ha.lines, self.original)

    def test_wait_for_valid_data(self):
        self.ha.ready = False
        with self.assertRaises(ValueError):
            slot.configure(self.ha, self.folder)
        self.assertFalse(self.ha.writes)
        self.assertFalse(list(self.folder.iterdir()))

    def test_ambiguous_second_write_is_rolled_back(self):
        write = self.ha.write
        def fail_once(entity, value):
            write(entity, value)
            if len(self.ha.writes) == 2:
                raise TimeoutError("reply lost")
        self.ha.write = fail_once
        with self.assertRaises(TimeoutError):
            slot.configure(self.ha, self.folder)
        self.assertEqual(self.ha.lines, self.original)

    def test_restore_preserves_new_operator_text(self):
        slot.configure(self.ha, self.folder)
        backup, = self.folder.iterdir()
        self.ha.lines[next(iter(slot.LINES))] = "NEW MESSAGE"
        with self.assertRaisesRegex(ValueError, "edited"):
            slot.configure(self.ha, self.folder, backup)
        self.assertEqual(len(self.ha.writes), 2)

    def test_loaded_publisher_and_current_snapshot_required(self):
        api = slot.ParkHA("fixture")
        for token, weight, allowed in [("legacy payload", "0", False), ("{food_goal_pct}", None, False),
                                       ("{food_goal_pct}", "0", True)]:
            with self.subTest(token=token, weight=weight):
                cfg = {"id": slot.PUBLISHER, "actions": [{"action": "mqtt.publish",
                       "data": {"topic": slot.TOPIC, "payload": token}}]}
                ws = MagicMock()
                ws.recv.side_effect = [json.dumps(m) for m in [
                    {"type": "auth_required"}, {"type": "auth_ok"},
                    {"success": True, "result": {"config": cfg}}]]
                with patch.object(slot.websocket, "create_connection", return_value=ws), patch.object(
                    api, "request", side_effect=['["automation.test"]', json.dumps({"ha": {"food_lbs": weight}})]
                ) as request:
                    if allowed:
                        api.verify_publisher()
                    else:
                        with self.assertRaises(ValueError):
                            api.verify_publisher()
                    self.assertTrue(all(c.args[0] == "/api/template" for c in request.call_args_list))
                    ws.close.assert_called_once()
