"""GAL 2026-12-18 | Isolated dashboard lifecycle tests with no live HA connection."""
from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from install_camera_comparison import PATH, load_dashboard, manage, video_cards


class ComparisonTests(unittest.TestCase):
    def setUp(self):
        self.production = {"url_path": "overview", "id": "keep"}
        self.boards = [deepcopy(self.production)]
        self.states = [{"entity_id": c["entity"], "state": "idle"}
                       for c in video_cards(load_dashboard())]
        self.edits = []

    def call(self, command, **args):
        if command == "lovelace/dashboards/list":
            return self.boards
        if command == "get_states":
            return self.states
        if command == "lovelace/config":
            self.assertEqual(args["url_path"], PATH)
            return self.saved
        self.edits.append(command)
        if command == "lovelace/dashboards/create":
            self.assertTrue(args["require_admin"])
            self.assertFalse(args["show_in_sidebar"])
            self.assertEqual(args["url_path"], PATH)
            self.boards.append(dict(args, id="trial"))
            return self.boards[-1]
        if command == "lovelace/config/save":
            self.assertEqual(args["url_path"], PATH)
            self.saved = args["config"]
        elif command == "lovelace/dashboards/delete":
            self.assertEqual(args["dashboard_id"], "trial")
            self.boards.pop()
        else:
            self.fail(command)

    def test_lifecycle(self):
        manage(self.call, preview=True)
        self.assertFalse(self.edits)
        manage(self.call)
        manage(self.call)
        self.assertEqual(len(self.edits), 2)
        with TemporaryDirectory() as tmp:
            manage(self.call, remove=True, home=Path(tmp))
            self.assertEqual(len(list(Path(tmp).rglob("*.json"))), 1)
        self.assertEqual(self.boards, [self.production])

    def test_preserve_user_edits(self):
        manage(self.call)
        self.saved["title"] = "Manually changed"
        for remove in (True, False):
            with self.assertRaises(RuntimeError):
                manage(self.call, remove=remove)
        self.assertEqual(len(self.edits), 2)

    def test_block_missing_and_conflict(self):
        self.states[0]["state"] = "unavailable"
        with self.assertRaises(RuntimeError):
            manage(self.call)
        self.states[0]["state"] = "idle"
        self.boards.append(dict(url_path=PATH, id="foreign"))
        with self.assertRaises(RuntimeError):
            manage(self.call)
        self.assertFalse(self.edits)

    def test_pairing(self):
        views = load_dashboard()["views"]
        self.assertEqual([v["path"] for v in views], ["north","south","stars"])
        for view in views:
            left, right = list(video_cards(view))
            self.assertTrue(left["entity"].endswith("_substream"))
            self.assertTrue(right["entity"].endswith("_fluent"))


if __name__ == "__main__":
    unittest.main()
