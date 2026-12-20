"""GAL 2026-12-18 | Tablet parity and live update safety."""
from install_traffic_views import FILES, VT, manage, roster, templates, view, deepcopy, Path, yaml
import tempfile
import unittest


class TrafficTests(unittest.TestCase):
    def setUp(self):
        self.data = {k: yaml.safe_load((Path(__file__).resolve().parents[1] /
                     f"ha/dashboard/{v}.yaml").read_text(encoding="utf-8")) for k,v in FILES.items()}
        self.saved = []
        self.section = {"type":"grid", "cards":[{"type":"heading","heading":"Volunteer Trailer - Security"},
                       {"type":"grid","cards":[{"type":"custom:webrtc-camera","entity":e} for e in VT]}]}

    def call(self, command, url_path=None, **kw):
        if command == "lovelace/dashboards/list":
            return [dict(mode="storage", url_path=p) for p in self.data]
        if command == "lovelace/config":
            return deepcopy(self.data[url_path])
        self.assertEqual(command, "lovelace/config/save")
        self.saved.append(url_path)
        self.data[url_path] = kw["config"]

    def test_both(self):
        self.assertEqual(len(templates()), 12)
        original = deepcopy(self.data)
        for d in self.data.values():
            view(d)["sections"].append(deepcopy(self.section))
        with tempfile.TemporaryDirectory() as tmp:
            manage(self.call, True, Path(tmp))
            self.assertFalse(self.saved)
            manage(self.call, home=Path(tmp))
            self.assertEqual(self.data, original)
            manage(self.call, home=Path(tmp))
            self.assertEqual(self.saved, list(FILES))
            self.assertEqual(len(list(Path(tmp).rglob("*.json"))), 1)

    def test_unexpected(self):
        v = view(self.data["kiosk-dashboard"])
        v["sections"].append(self.section)
        self.section["cards"].append({"type":"button"})
        with self.assertRaises(RuntimeError):
            manage(self.call)
        v["sections"].pop()
        v["title"] = "Other"
        with self.assertRaises(RuntimeError):
            manage(self.call)
        self.assertFalse(self.saved)

    def test_repair(self):
        from install_traffic_views import grid
        expected = deepcopy(self.data)
        cards = grid(self.data["kiosk-dashboard"])
        cards.reverse()
        cards.pop()
        cards.append(deepcopy(cards[0]))
        cards.append(dict(type="custom:webrtc-camera",entity="camera.lpr_media_profile1"))
        def call(command, **kw):
            if command == "get_states":
                return [dict(entity_id=e) for e in templates()]
            return self.call(command, **kw)
        with tempfile.TemporaryDirectory() as tmp:
            manage(call, home=Path(tmp))
            self.assertEqual(self.data,expected)
            self.assertEqual(self.saved,["kiosk-dashboard"])

    def test_url_and_unknown(self):
        from install_traffic_views import grid
        for dashboard in self.data.values():
            card = grid(dashboard)[0]
            card.pop("entity")
            card.update(url="camera.traffic_hwy_42n_fluent", muted=True)
        manage(self.call, preview=True)
        card["url"] = "camera.unexpected"
        with self.assertRaisesRegex(RuntimeError,"camera.unexpected"):
            manage(self.call)
        self.assertFalse(self.saved)

    def test_live_traffic_order_no_write(self):
        self.assertEqual(templates()[-2:], ["camera.traffic_cam_to_ra_fluent",
                                           "camera.igloo_colunteers_media_profile2"])
        manage(self.call)
        self.assertFalse(self.saved)
