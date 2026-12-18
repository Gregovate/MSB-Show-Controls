"""Offline installer tests. No connection to HA or the park."""
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from install_camera_clock_audit import SOURCE, install


class InstallerTests(unittest.TestCase):
    def test_helper(self):
        from install_camera_clock_audit import ensure_button
        helpers = []
        def call(command, **args):
            if command == "get_states":
                return []
            if command == "input_button/list":
                return helpers
            self.assertEqual(command, "input_button/create")
            helpers.append(dict(id=args["name"].lower().replace(" ", "_")))
            return helpers[-1]
        ensure_button(call, True)
        self.assertFalse(helpers)
        ensure_button(call, False)
        ensure_button(call, False)
        self.assertEqual(len(helpers), 1)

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
            # Reproduce the released layout and check an in-place upgrade.
            cards = live["views"][1]["cards"]
            summary = cards.pop(1)
            self.assertIn("Car Counter", summary["content"])
            self.assertIn("Gate Counter", summary["content"])
            cards[-1]["title"] = "Counter clocks"
            cards.append({'type': 'markdown', 'title': 'Camera minus HA', 'content': "{% set rows = state_attr('sensor.msb_camera_clock_health', 'cameras') %}\n{% if rows and has_value('sensor.msb_camera_clock_health') %}\nNegative means behind HA. Borderline intervals cross the one-second limit. A dash means no usable interval.\n\n| Camera | Seconds | Samples |\n| :--- | ---: | ---: |\n{% for r in rows -%}\n| {{ r.name }}<br>{{ r.host }} | {{ r.interval }}<br>{{ r.result }} | {{ r.samples }}/5 |\n{% endfor %}\n{% else %}\nNo camera measurements available.\n{% endif %}"})
            live["views"].append({"title": "Later tab"})
            overview(call, False, home)
            self.assertEqual(len(writes), 2)
            self.assertEqual(live["views"][2]["title"], "Later tab")
            self.assertEqual(len(live["views"][1]["cards"]), 4)
            live["views"][1]["cards"] = []
            with self.assertRaises(RuntimeError):
                overview(call, False, home)

    def test_editor_upgrade(self):
        # GAL | Released 3.1.0 function with local layout, defaults and a debug tap.
        nodes = json.loads(SOURCE.read_text(encoding="utf-8"))
        guard = nodes.pop()
        nodes.pop()
        publisher = nodes.pop()
        for n in nodes:
            if n["type"] == "ha-api":
                n["server"] = "ha"
        nodes[0]["env"] = []
        nodes[1]["x"] += 40
        report = next(n for n in nodes if n.get("name") == "Build report")
        report.update(outputs=2, wires=report["wires"][:2], func=r"""// GAL | Keep a local CSV per run. Debug displays only the compact result.
const fields=["Device","Entities","Host","Result","MinSecondsVsHA","MaxSecondsVsHA","Samples","LastAttemptUTC","DeviceOrEntityID"];
const csv=v=>typeof v==="number"?String(v):'"'+String(v).replace(/^\s*(?=[=+@-])/,"'").replace(/"/g,'""')+'"';
const filename="/share/msb-clock-audit/MSB-HA-"+msg.started.replace(/[:.]/g,"-")+".csv";
return [{filename,payload:[fields,...msg.payload].map(r=>r.map(csv).join(",")).join("\r\n")+"\r\n"},
    {payload:msg.payload.map(r=>r[0]+" | "+r[3]+(r[4]===""?"":" | "+r[4]+" to "+r[5]+" s"))}];
""")
        nodes.append(dict(id="tap", type="debug", z=nodes[0]["id"]))
        report["wires"][1].append("tap")
        nodes.append(dict(id="ha", type="server", addon=True))
        live = dict(rev="original", flows=nodes)
        writes = []

        def request(body=None):
            if body:
                writes.append(body)
                live.update(body)
            return live

        with TemporaryDirectory() as directory:
            home = Path(directory)
            nodes.append(dict(id=publisher["id"], type="tab"))
            with self.assertRaisesRegex(RuntimeError, "already in use"):
                install(request, False, home)
            nodes.pop()
            code = report["func"]
            report["func"] += "// edited"
            with self.assertRaisesRegex(RuntimeError, "unrecognized function"):
                install(request, False, home)
            report["func"] = code
            install(request, True, home)
            self.assertFalse(writes)
            before = json.loads(json.dumps(nodes))
            install(request, False, home)
            install(request, False, home)
            self.assertEqual(len(writes), 1)
            self.assertEqual(nodes, before)
            for previous, actual in zip(before, live["flows"]):
                if previous["id"] == report["id"]:
                    self.assertEqual(actual["wires"][:2], previous["wires"])
                    self.assertEqual(actual["wires"][2], [publisher["id"], guard["id"]])
                else:
                    self.assertEqual(previous, actual)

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
            live["flows"][-3]["name"] = "local edits"
            with self.assertRaises(RuntimeError):
                install(request, False, home)
            self.assertEqual(len(writes), 2)


if __name__ == "__main__":
    unittest.main()
