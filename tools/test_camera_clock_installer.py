"""Offline installer tests. No connection to HA or the park."""
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from install_camera_clock_audit import install


class InstallerTests(unittest.TestCase):
    def test_view(self):
        from install_camera_clock_audit import overview
        live = {"views": [{"title": "Existing"}], "other": True}
        writes = []
        def call(command, **args):
            if command == "lovelace/config/save":
                writes.append(command)
                live.update(args["config"])
            return dict(live)
        with TemporaryDirectory() as directory:
            home = Path(directory)
            overview(call, True, home)
            self.assertFalse(writes)
            overview(call, False, home)
            overview(call, False, home)
            self.assertEqual(len(writes), 1)
            self.assertEqual(live["views"][0], {"title": "Existing"})
            # Reproduce the released camera-only view and check an in-place upgrade.
            cards = live["views"][1]["cards"]
            cards.remove(next(c for c in cards if c["title"] == "Counter clocks"))
            live["views"].append({"title": "Later tab"})
            overview(call, False, home)
            self.assertEqual(len(writes), 2)
            self.assertEqual(live["views"][2]["title"], "Later tab")
            self.assertEqual(len(live["views"][1]["cards"]), 4)
            live["views"][1]["cards"] = []
            with self.assertRaises(RuntimeError):
                overview(call, False, home)

    def test_install(self):
        original = [{"id":"server1", "type":"server", "addon":True},
                    {"id":"existing", "type":"tab", "label":"Production"}]
        live = {"rev":"original","flows":original}
        writes = []

        def request(body=None):
            if body is not None:
                self.assertEqual(body["rev"], live["rev"])
                writes.append(body)
                live.update(rev="updated", flows=body["flows"])
            return live

        with TemporaryDirectory() as directory:
            home = Path(directory)
            install(request, True, home)
            self.assertFalse(writes)
            install(request, False, home)
            backup = next(home.rglob("*.json"))
            self.assertEqual(json.loads(backup.read_text())["flows"], original)
            self.assertEqual(live["flows"][:2], original)
            self.assertEqual([n["server"] for n in live["flows"]
                              if n["type"] == "ha-api"], ["server1"]*3)
            install(request, False, home)
            # A blank link and a dangling link reproduce the editor issue.
            readers = [n for n in live["flows"] if n["type"] == "ha-api"]
            readers[0]["server"] = ""
            readers[1]["server"] = "missing"
            install(request, True, home)
            self.assertEqual(len(writes), 1)
            install(request, False, home)
            self.assertEqual([n["server"] for n in live["flows"]
                              if n["type"] == "ha-api"], ["server1"]*3)
            install(request, False, home)
            live["flows"][-1]["name"] = "local edits"
            with self.assertRaises(RuntimeError):
                install(request, False, home)
            self.assertEqual(len(writes), 2)


if __name__ == "__main__":
    unittest.main()
