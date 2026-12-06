from copy import deepcopy
from pathlib import Path
import sys
import unittest

import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
from install_counter_recovery import CARD, health_group, install_resource, patch


class RecoveryInstallTest(unittest.TestCase):
    def test_only_changes_the_admin_health_card(self):
        for name in ("overview", "show-administration"):
            tracked = yaml.safe_load((ROOT / f"ha/dashboard/{name}.yaml").read_text(encoding="utf-8"))
            before = deepcopy(tracked)
            cards = health_group(before)
            cards.remove(CARD)
            self.assertEqual(patch(before), tracked)
            self.assertEqual(patch(tracked), tracked)
            cards.append({"type": "markdown", "content": "existing park note"})
            self.assertEqual(health_group(patch(before))[-1], cards[-1])
        with self.assertRaises(ValueError):
            patch({"views": [{"path": "car-count-audit", "sections": []}]})

    def test_resource_create_repeat_and_upgrade(self):
        items = [{"id": "old", "url": "/local/signs.js", "type": "module"}]
        writes = []

        def call(command, **fields):
            if command.endswith("/list"):
                return items
            self.assertEqual(fields["res_type"], "module")
            if command.endswith("/create"):
                items.append({"id": "new", "url": fields["url"], "type": "module"})
            else:
                self.assertEqual(fields["resource_id"], "new")
                items[1]["url"] = fields["url"]
            writes.append(command)

        install_resource(call, "/local/msb-counter-recovery.js?v=1")
        install_resource(call, "/local/msb-counter-recovery.js?v=1")
        install_resource(call, "/local/msb-counter-recovery.js?v=2")
        self.assertEqual(writes, ["lovelace/resources/create", "lovelace/resources/update"])
        self.assertEqual(items[0]["url"], "/local/signs.js")
