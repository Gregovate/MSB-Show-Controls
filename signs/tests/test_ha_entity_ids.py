"""Check identities of sensors and switches shipped in park HA packages."""
from pathlib import Path
import unittest

import yaml


class PackageIdentityTests(unittest.TestCase):
    def test_sensor_and_switch_ids(self):
        packages = Path(__file__).resolve().parents[2] / "ha" / "packages"
        paths = sorted(packages.glob("*.yaml"))
        self.assertTrue(paths, "No HA packages found")
        seen = {}
        for path in paths:
            package = yaml.safe_load(path.read_text(encoding="utf-8"))
            # Retired package placeholders are intentionally comment-only.
            if package is None:
                self.assertFalse(any(line.strip() and not line.lstrip().startswith("#")
                                     for line in path.read_text(encoding="utf-8").splitlines()))
                continue
            mqtt = package.get("mqtt", {})
            blocks = [package, *package.get("template", [])]
            blocks.extend(mqtt if isinstance(mqtt, list) else [mqtt])
            for block in blocks:
                for domain in ("sensor", "binary_sensor", "switch"):
                    for entity in block.get(domain, []):
                        label = f"{path.name}: {domain} {entity.get('name', '')}"
                        uid = entity.get("unique_id")
                        with self.subTest(entity=label):
                            self.assertIsInstance(uid, str)
                            self.assertTrue(uid.strip(), "Missing unique_id")
                            self.assertNotIn(uid, seen, f"Already used by {seen.get(uid)}")
                            seen[uid] = label
