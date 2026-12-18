"""GAL 2026-12-18 | Admin-only feeds, exact VT grouping and repeat installs."""
import unittest
from copy import deepcopy
import yaml
from install_admin_cameras import ROOT, EXTRA, RA, VT, patch, view, video_cards
from install_traffic_views import FILES, templates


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
        self.assertEqual(ids[:12], templates())
        self.assertEqual(ids[10], RA)
        self.assertEqual(ids[12:13], EXTRA)
        self.assertEqual(set(ids[13:]), VT)

    def test_upgrade(self):
        admin = load("show-administration")
        old = deepcopy(admin)
        traffic, security = view(old)["sections"]
        feeds = traffic["cards"][1]["cards"]
        feeds[:] = [c for c in feeds if c["entity"] not in {RA, *EXTRA}]
        wrapper = security["cards"][0]
        security["cards"] = [dict(type="heading", heading=wrapper["title"]), wrapper["card"]]
        self.assertEqual(patch(old), admin)
        self.assertEqual(patch(admin), admin)
        security["cards"][1]["cards"].pop()
        with self.assertRaises(ValueError):
            patch(old)

    def test_existing_ra_preserved(self):
        for layout in ("tablet", "previous_admin"):
            old = load("show-administration")
            cards = view(old)["sections"][0]["cards"][1]["cards"]
            cards[10]["muted"] = True
            if layout == "tablet":
                cards.pop()
            else:
                cards.append(cards.pop(10))
            updated = patch(old)
            visible = view(updated)["sections"][0]["cards"][1]["cards"]
            self.assertEqual([c["entity"] for c in visible], templates() + EXTRA)
            self.assertTrue(visible[10]["muted"])
            self.assertEqual(patch(updated), updated)
