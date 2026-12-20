"""GAL 2026-12-18 | Admin-only feeds, exact VT grouping and repeat installs."""
import unittest
from copy import deepcopy
import yaml
from install_admin_cameras import ROOT, EXTRA, RA, VT, camera_key, PROFILE_KEYS, patch, view, video_cards
from install_traffic_views import FILES, templates


def load(name):
    return yaml.safe_load((ROOT / f"ha/dashboard/{name}.yaml").read_text(encoding="utf-8"))


class AdminTests(unittest.TestCase):
    def test_privacy(self):
        for name in FILES.values():
            ids = {c["entity"] for c in video_cards(load(name))}
            self.assertFalse(ids & VT)
            self.assertFalse(any("lpr" in entity for entity in ids))
        admin = load("overview")
        ids = [c["entity"] for c in video_cards(view(admin))]
        self.assertEqual(len(ids), 16)
        self.assertEqual(len(set(ids)), 16)
        self.assertEqual(list(map(camera_key, ids[:12])), templates())
        self.assertEqual(ids[10], "camera.cam_to_ra_clear")
        self.assertEqual(ids[12:13], EXTRA)
        self.assertEqual(set(ids[13:]), VT)

    def test_upgrade(self):
        admin = load("overview")
        old = deepcopy(admin)
        traffic, security = view(old)["sections"]
        feeds = traffic["cards"][1]["cards"]
        feeds[:] = [c for c in feeds if camera_key(c["entity"]) not in {RA, *EXTRA}]
        wrapper = security["cards"][0]
        security["cards"] = [dict(type="heading", heading=wrapper["title"]), wrapper["card"]]
        self.assertEqual(patch(old), admin)
        self.assertEqual(patch(admin), admin)
        security["cards"][1]["cards"].pop()
        with self.assertRaises(ValueError):
            patch(old)

    def test_existing_ra_preserved(self):
        for layout in ("tablet", "previous_admin"):
            old = load("overview")
            cards = view(old)["sections"][0]["cards"][1]["cards"]
            cards[10]["entity"] = RA  # preserve a preexisting Fluent card too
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

    def test_admin_install_and_repeat(self):
        # GAL 2026-12-18 | Exercise storage, resource registration and backup
        # against an isolated share. Any attempt to write another dashboard fails.
        from pathlib import Path
        from tempfile import TemporaryDirectory
        from unittest.mock import patch as mock
        import json
        from install_admin_cameras import manage, MODULE

        target = "lovelace"
        expected = load("overview")
        original = deepcopy(expected)
        traffic, security = view(original)["sections"]
        traffic["cards"][1]["cards"].pop()  # 12 live traffic feeds already present
        wrapper = security["cards"][0]
        security["cards"] = [dict(type="heading", heading=wrapper["title"]), wrapper["card"]]
        current = deepcopy(original)
        resources, writes = [], []

        def call(command, **params):
            nonlocal current
            if command == "auth/current_user":
                return {"is_admin": True}
            if command == "lovelace/dashboards/list":
                return [dict(mode="storage", url_path=p) for p in [*FILES, target, "map", "dashboard-signs"]]
            if command == "get_states":
                return [dict(entity_id=c["entity"]) for c in video_cards(view(expected))]
            if command == "lovelace/resources/list":
                return resources
            if command == "lovelace/resources/create":
                resources.append(dict(type=params["res_type"], url=params["url"]))
                return
            self.assertEqual(params["url_path"], target)
            if command == "lovelace/config":
                return deepcopy(current)
            self.assertEqual(command, "lovelace/config/save")
            writes.append(target)
            current = deepcopy(params["config"])

        with TemporaryDirectory() as tmp:
            home = Path(tmp)
            (home / "www").mkdir()
            def served(url, timeout):
                self.assertIn("/local/" + MODULE + "?v=", url)
                return (home / "www" / MODULE).open("rb")
            with mock.object(Path, "home", return_value=home), mock("install_admin_cameras.urlopen", served):
                manage(call, home)
                manage(call, home)
            self.assertEqual(current, expected)
            self.assertEqual(writes, [target])
            self.assertEqual(len(resources), 1)
            backups = list((home / "MSB-Backups").glob("AdminCameras-*.json"))
            self.assertEqual(len(backups), 1)
            self.assertEqual(json.loads(backups[0].read_text(encoding="utf-8")), original)

    def test_dashboard_discovery(self):
        from install_admin_cameras import select_admin
        config = load("overview")
        dashboards = [dict(mode="storage", url_path=p) for p in
                      ["map", "kiosk-dashboard", "lovelace", "dashboard-signs", "park-captain-dashboard"]]
        def call(command, **params):
            if command == "lovelace/dashboards/list":
                return dashboards
            self.assertEqual(command, "lovelace/config")
            self.assertEqual(params["url_path"], "lovelace")
            return config
        self.assertEqual(select_admin(call)[0], {"url_path": "lovelace"})
        config = load("park-captain-kiosk")
        with self.assertRaisesRegex(ValueError, "Unexpected Overview"):
            select_admin(call)
        dashboards.pop(2)
        with self.assertRaisesRegex(ValueError, "stored Overview"):
            select_admin(call)

    def test_legacy_overview_route(self):
        from install_admin_cameras import select_admin
        def call(command, **params):
            if command == "lovelace/dashboards/list":
                return [dict(mode="storage", url_path="lovelace")]
            if "url_path" in params:
                raise RuntimeError("lovelace/config failed (not_found).")
            return load("overview")
        self.assertEqual(select_admin(call)[0], {})

    def test_preserve_admin_profiles(self):
        original = load("overview")
        for profile, key in PROFILE_KEYS.items():
            config = deepcopy(original)
            card, = [c for c in video_cards(view(config)) if camera_key(c["entity"]) == key]
            card.update(entity=profile, muted=True, mode="webrtc")
            self.assertEqual(patch(config), config, profile)

    def test_duplicate_profiles_blocked(self):
        original = load("overview")
        view(original)["sections"][0]["cards"][1]["cards"].append(
            dict(type="custom:webrtc-camera", entity=RA))
        with self.assertRaisesRegex(ValueError, "Two cards for one camera"):
            patch(original)
