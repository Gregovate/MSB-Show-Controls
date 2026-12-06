"""Check package rollback and selection of the actual operator's phone."""
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
import install_counter_alarms as installer


class AlarmInstall(unittest.TestCase):
    def test_phone_selection_and_invalid_choice(self):
        services = [{"domain": "notify", "services": {"mobile_app_tablet": {}, "mobile_app_test_phone": {}, "notify": {}}}]
        with patch("builtins.input", return_value="2"):
            self.assertEqual(installer.choose_phone(services, None), "notify.mobile_app_test_phone")
        with self.assertRaises(ValueError):
            installer.choose_phone(services, "notify.some_other_service")

    def test_reload_and_test_push(self):
        phone = "notify.mobile_app_test_phone"
        calls = []
        def server(token, path, data=None):
            calls.append((path, data))
            if path.endswith("check_config"):
                return {"result": "valid"}
            if path.endswith("/input_text.msb_counter_alarm_phone"):
                return {"state": phone}
            if path.endswith("/states"):
                return [{"entity_id": "automation.operator_warning", "state": "on",
                         "attributes": {"id": "msb_counter_reporting_warning"}},
                        {"entity_id": "sensor.msb_gate_reset_watch", "state": "Waiting"}]
            return []
        with tempfile.TemporaryDirectory() as tmp, patch.object(installer, "api", side_effect=server):
            share = Path(tmp)
            (share / "packages").mkdir()
            target = share / "packages" / installer.PACKAGE.name
            target.write_bytes(installer.PACKAGE.read_bytes())
            installer.install("test", share, phone)
            self.assertEqual(calls[-1][0], "/api/services/notify/mobile_app_test_phone")
            self.assertIn(("/api/services/automation/reload", {}), calls)
            self.assertFalse(any("restart" in path for path, _ in calls))

    def test_stops_on_local_change(self):
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp) / "kiosk_alerts.yaml"
            target.write_bytes(b"locally changed")
            with self.assertRaises(RuntimeError):
                installer.replace_file(target, b"previous", b"candidate")
            self.assertEqual(target.read_bytes(), b"locally changed")
