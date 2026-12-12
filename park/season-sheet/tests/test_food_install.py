"""Check a disposable HA config, including drift and the working OAuth uploader."""
from contextlib import redirect_stdout
import io
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "tools"))
import install_season_food as installer


class InstallTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.home = Path(tmp.name)
        self.config = self.home / "config"
        # Exercise the installer with small known originals, including shallow checkouts.
        fixture_base = {}
        for rel in (installer.SIGNS, installer.CAR):
            path = self.config / rel
            path.parent.mkdir(parents=True)
            path.write_bytes(b"reviewed original\n")
            fixture_base[rel] = installer.digest(path.read_bytes())
        self.enterContext(patch.dict(installer.BASE, fixture_base))
        (self.config / installer.COMPONENT / "__init__.py").touch()
        manifest = installer.COMPONENT + "manifest.json"
        current = (installer.SOURCE / manifest).read_text()
        (self.config / manifest).write_text(current.replace("cloud_polling", "cloud_push").replace("1.1.0", "1.0.0"))
        (self.config / "msb-show-sheets.json").touch()
        (self.config / ".storage").mkdir()
        self.registry = self.config / ".storage/core.entity_registry"
        self.registry.write_text('{"data":{"entities":[]}}')
        self.enterContext(redirect_stdout(io.StringIO()))
        self.enterContext(patch.object(Path, "home", return_value=self.home))

    def test_install_repeat_and_exact_restore(self):
        changes = installer.plan(self.config)
        self.assertEqual(set(changes), set(installer.FILES))
        installer.install(self.config, changes)
        self.assertEqual(installer.plan(self.config), {})
        backup, = self.home.glob("MSB-food-before-*")
        installer.restore(self.config, backup)
        for rel, (old, _) in changes.items():
            self.assertEqual(installer.read(self.config / rel), old)

    def test_block_conflict_and_entity_collision_before_writes(self):
        self.registry.write_text(json.dumps({"data": {"entities": [{
            "entity_id": installer.ENTITY, "platform": "template", "unique_id": "other"
        }]}}))
        with self.assertRaisesRegex(ValueError, "registry entry"):
            installer.plan(self.config)
        self.registry.write_text('{"data":{"entities":[]}}')
        (self.config / installer.SIGNS).write_text("local edit")
        with self.assertRaisesRegex(ValueError, "differs from reviewed"):
            installer.plan(self.config)
        self.assertFalse((self.config / "packages/show_food.yaml").exists())

    def test_reminder_upgrade_only_backs_up_and_restores_the_existing_sensor(self):
        previous = b"reviewed release\r\n"
        path = self.config / installer.SENSOR
        path.write_bytes(previous)
        # Local changes to unrelated files are outside the reminder-only upgrade.
        signs = self.config / installer.SIGNS
        signs.write_text("park sign configuration")
        with patch.object(installer, "RELEASED_FOOD_SENSORS", {installer.digest(previous)}):
            changes = installer.plan(self.config, reminder_only=True)
            self.assertEqual(set(changes), {installer.SENSOR})
            self.assertEqual(path.read_bytes(), previous)
            installer.install(self.config, changes)
            self.assertEqual(installer.plan(self.config, reminder_only=True), {})
            backup, = self.home.glob("MSB-food-before-*")
            self.assertEqual(set(json.loads((backup / "manifest.json").read_text())), {installer.SENSOR})
            installer.restore(self.config, backup)
        self.assertEqual(path.read_bytes(), previous)
        self.assertEqual(signs.read_text(), "park sign configuration")

    def test_reminder_upgrade_refuses_missing_or_locally_edited_sensor(self):
        with self.assertRaisesRegex(ValueError, "requires the installed"):
            installer.plan(self.config, reminder_only=True)
        path = self.config / installer.SENSOR
        path.write_bytes(b"local edit")
        with self.assertRaisesRegex(ValueError, "differs from reviewed"):
            installer.plan(self.config, reminder_only=True)
        self.assertEqual(path.read_bytes(), b"local edit")

    def test_rollback_preserves_subsequent_local_edit(self):
        installer.install(self.config, installer.plan(self.config))
        backup, = self.home.glob("MSB-food-before-*")
        (self.config / installer.SIGNS).write_text("later local change")
        with self.assertRaisesRegex(ValueError, "changed since"):
            installer.restore(self.config, backup)
        self.assertTrue((self.config / "packages/show_food.yaml").exists())


    def test_keep_supported_oauth_uploader(self):
        oauth = b"working uploader with sheets_client\n"
        (self.config / installer.CAR).write_bytes(oauth)
        with patch.object(installer, "OAUTH_CAR", installer.digest(oauth)):
            installer.install(self.config, installer.plan(self.config))
        self.assertEqual((self.config / installer.CAR).read_bytes(), oauth)
