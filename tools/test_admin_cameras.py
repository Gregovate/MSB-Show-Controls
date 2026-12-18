"""GAL 2026-12-18 | Admin-only feeds, exact VT grouping and repeat installs."""
import unittest
from copy import deepcopy
import yaml
from install_admin_cameras import ROOT, EXTRA, VT, patch, view, video_cards
from install_traffic_views import FILES


def load(name):
    return yaml.safe_load((ROOT / f"ha/dashboard/{name}.yaml").read_text(encoding="utf-8"))


class AdminTests(unittest.TestCase):
    def test_privacy(self):
        for name in FILES.values():
            ids = {c["entity"] for c in video_cards(load(name))}
            self.assertFalse(ids & VT)
            self.assertFalse(any("lpr" in entity for entity in ids))
        admin = load("show-administration")
        ids = [c["entity"] for c in video_cards(view(admin))]
        self.assertEqual(len(ids), 16)
        self.assertEqual(len(set(ids)), 16)
        self.assertEqual(ids[11:13], EXTRA)
        self.assertEqual(set(ids[13:]), VT)

    def test_upgrade(self):
        admin = load("show-administration")
        old = deepcopy(admin)
        traffic, security = view(old)["sections"]
        del traffic["cards"][1]["cards"][-2:]
        wrapper = security["cards"][0]
        security["cards"] = [dict(type="heading", heading=wrapper["title"]), wrapper["card"]]
        self.assertEqual(patch(old), admin)
        self.assertEqual(patch(admin), admin)
        security["cards"][1]["cards"].pop()
        with self.assertRaises(ValueError):
            patch(old)
