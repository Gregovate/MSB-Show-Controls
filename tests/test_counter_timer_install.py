"""Offline upgrade of both dashboard layouts and a simulated HA storage install."""
from copy import deepcopy
import io
import json
from pathlib import Path
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import install_counter_timers as timers
import install_counter_recovery as recovery


def old_cards():
    return [
        {"type": "entities", "title": "Entrance", "show_header_toggle": False,
         "entities": [{"entity": "input_number.enter_stuck_timeout_s", "name": "Alarm"},
                      {"entity": "input_number.enter_cardetectms", "name": "Car Detect ms"}]},
        {"type": "entities", "title": "Exit",
         "entities": ["input_number.exit_cardetectms", "input_number.gate_stuck_timeout_s"]},
    ]


def dashboard():
    return {"views": [{"path": "counts", "sections": [{"type": "grid", "cards": old_cards()}]}]}


class TimerInstallTest(unittest.TestCase):
    def test_exact_upgrade_on_both_tracked_layouts_and_repeat(self):
        for name in ("overview", "show-administration"):
            current = yaml.safe_load((ROOT / f"ha/dashboard/{name}.yaml").read_text(encoding="utf-8"))
            old = deepcopy(current)
            cards = {role: card for card, role in timers.timer_cards(old)}
            self.assertEqual(set(cards), {"car", "gate"})
            for role, original in zip(("car", "gate"), old_cards()):
                cards[role].clear()
                cards[role].update(original)
            self.assertTrue(timers.matches(old))
            before = deepcopy(old)
            self.assertEqual(timers.patch(old), current)
            self.assertEqual(old, before)
            self.assertEqual(timers.patch(current), current)
            self.assertIn(recovery.CARD, recovery.health_group(current))

    def test_keep_other_views_and_card_position_visibility_and_layout(self):
        original = dashboard()
        cards = original["views"][0]["sections"][0]["cards"]
        cards[0].update(visibility=[{"condition": "user", "users": ["operator"]}], grid_options={"rows": 4})
        cards.insert(1, {"type": "entities", "entities": ["input_number.update_enter_daily_total"]})
        original["views"].append({"path": "demo", "cards": old_cards()})
        result = timers.patch(original)
        updated = result["views"][0]["sections"][0]["cards"]
        self.assertEqual(updated[0], dict(type=timers.CARD, counter="car", visibility=cards[0]["visibility"],
                                        grid_options={"rows": 4}))
        self.assertEqual(updated[1], cards[1])
        self.assertEqual(result["views"][1], original["views"][1])

    def test_refuse_missing_duplicate_mixed_or_extra_controls(self):
        for change in (lambda c: c.pop(), lambda c: c.append(c[0]), lambda c: c[0]["entities"].pop(),
                       lambda c: c[1]["entities"].append("input_number.update_exit_daily_total"),
                       lambda c: c.append({"type": "tile", "entity": "input_number.enter_cardetectms"})):
            original = dashboard()
            change(original["views"][0]["sections"][0]["cards"])
            self.assertTrue(timers.matches(original))
            with self.assertRaises(ValueError):
                timers.patch(original)
        self.assertFalse(timers.matches({"views": [{"path": "counts", "sections": []}]}))

    def test_install_and_repeat_without_helper_or_automation_writes(self):
        # Exercise registration, dashboard backup, save and readback on both routes.
        stored = {None: dashboard(), "show-admin": dashboard()}
        resources, writes = [], []
        class FakeSocket:
            reply = {"type": "auth_required"}

            def recv(self):
                return json.dumps(self.reply)

            def send(self, raw):
                msg = json.loads(raw)
                cmd, route = msg["type"], msg.get("url_path")
                if cmd == "auth":
                    self.reply = {"type": "auth_ok"}
                    return
                result = None
                if cmd == "auth/current_user":
                    result = {"is_admin": True}
                elif cmd == "lovelace/dashboards/list":
                    result = [{"mode": "storage", "url_path": "show-admin"}]
                elif cmd == "lovelace/config":
                    result = stored[route]
                elif cmd == "lovelace/resources/list":
                    result = resources
                elif cmd == "lovelace/resources/create":
                    resources.append({"url": msg["url"], "type": msg["res_type"], "id": "1"})
                elif cmd == "lovelace/config/save":
                    writes.append(route)
                    stored[route] = msg["config"]
                else:
                    raise AssertionError(cmd)
                self.reply = {"id": msg["id"], "success": True, "result": result}

            def close(self):
                pass

        with tempfile.TemporaryDirectory() as tmp:
            share = Path(tmp)
            (share / "www").mkdir()
            target = share / "www" / timers.MODULE
            ws = SimpleNamespace(create_connection=lambda *a, **kw: FakeSocket())
            with patch.dict(sys.modules, {"websocket": ws}), patch.object(Path, "home", return_value=share), \
                    patch("install_dashboard_module.urlopen", side_effect=lambda *a, **kw: io.BytesIO(target.read_bytes())):
                stored[None]["views"][0]["sections"][0]["cards"].pop()
                with self.assertRaises(ValueError):
                    timers.run("stub", share)
                self.assertFalse(target.exists())
                self.assertFalse(writes or resources)
                stored[None] = dashboard()
                timers.run("stub", share)
                timers.run("stub", share)
            self.assertEqual(writes, ["show-admin", None])
            self.assertEqual(len(resources), 1)
            self.assertTrue(resources[0]["url"].startswith("/local/msb-counter-timers.js?v="))
            self.assertEqual(target.read_bytes(), (ROOT / "ha/www" / timers.MODULE).read_bytes())
            backups = list(share.glob("*.json"))
            self.assertEqual(len(backups), 2)
            for backup in backups:
                self.assertEqual(json.loads(backup.read_text()), dashboard())
            for saved in stored.values():
                self.assertEqual(saved, timers.patch(dashboard()))
