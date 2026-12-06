"""Exercise the alarm installer without connecting to park HA or a handset."""
import hashlib
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch
from urllib.error import HTTPError

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
import install_counter_alarms as installer


class AlarmInstall(unittest.TestCase):
    phone = "notify.mobile_app_test_phone"

    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.share = Path(directory.name)
        (self.share / "packages").mkdir()
        self.target = self.share / "packages" / installer.PACKAGE.name
        prior_text = "# unique_id: msb_kiosk_counter_alert\n"
        self.original = b"\xef\xbb\xbf" + prior_text.replace("\n", "\r\n").encode()
        self.target.write_bytes(self.original)
        known = patch.object(installer, "PREVIOUS_PACKAGES", {hashlib.sha256(prior_text.encode()).hexdigest()})
        known.start()
        self.addCleanup(known.stop)

    def test_unauthorized_preflight_stops_before_phone_backup_or_reload(self):
        for code in (401, 403):
            with self.subTest(code=code), patch.object(installer, "urlopen") as http:
                http.side_effect = HTTPError(installer.HA + installer.CONFIG_CHECK, code, "Denied", {}, None)
                with self.assertRaisesRegex(PermissionError, f"HTTP {code}.*administrator account"):
                    installer.install("test", self.share, None)
                http.assert_called_once()
                request = http.call_args.args[0]
                self.assertEqual((request.get_method(), request.full_url), ("POST", installer.HA + installer.CONFIG_CHECK))
                self.assertEqual(list(self.target.parent.iterdir()), [self.target])
                self.assertEqual(self.target.read_bytes(), self.original)

    def test_candidate_validation_restores_exact_original_without_reloading(self):
        checked = []
        def server(token, path, data=None):
            if path == "/api/services":
                return [{"domain": "notify", "services": {"mobile_app_test_phone": {}}}]
            self.assertEqual(path, installer.CONFIG_CHECK)
            checked.append(self.target.read_bytes())
            if len(checked) == 1:
                return {"result": "valid"}
            raise PermissionError("candidate check denied")
        with patch.object(installer, "api", side_effect=server):
            with self.assertRaisesRegex(PermissionError, "candidate check denied"):
                installer.install("test", self.share, self.phone)
        self.assertEqual(checked, [self.original, installer.PACKAGE.read_text(encoding="utf-8").encode()])
        self.assertEqual(self.target.read_bytes(), self.original)
        backup, = self.target.parent.glob("*.bak")
        self.assertEqual(backup.read_bytes(), self.original)

    def test_partial_reload_preserves_install_error_if_rollback_fails(self):
        errors = [RuntimeError("candidate template reload failed"), PermissionError("rollback template reload denied")]
        def server(token, path, data=None):
            if path == "/api/services":
                return [{"domain": "notify", "services": {"mobile_app_test_phone": {}}}]
            if path == installer.CONFIG_CHECK:
                return {"result": "valid"}
            if path.endswith("/input_text.msb_counter_alarm_phone"):
                return {"state": self.phone}
            if path == "/api/services/template/reload":
                raise errors.pop(0)
            if path in ("/api/services/input_text/reload", "/api/services/input_text/set_value"):
                return []
            self.fail(f"Unexpected request: {path}")
        with patch.object(installer, "api", side_effect=server):
            with self.assertRaisesRegex(RuntimeError, "(?s)candidate template reload failed.*rollback template reload denied"):
                installer.install("test", self.share, self.phone)
        self.assertEqual(self.target.read_bytes(), self.original)
        self.assertEqual(errors, [])

    def test_denied_first_reload_restores_disk_without_retrying_ha(self):
        with patch.object(installer, "api", side_effect=[
                {"result": "valid"},
                [{"domain": "notify", "services": {"mobile_app_test_phone": {}}}],
                {"result": "valid"},
                PermissionError("reload denied"),
        ]) as api:
            with self.assertRaisesRegex(PermissionError, "reload denied"):
                installer.install("test", self.share, self.phone)
        self.assertEqual(api.call_args_list[-1].args[1], "/api/services/input_text/reload")
        self.assertEqual(self.target.read_bytes(), self.original)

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
            if path == "/api/services":
                return [{"domain": "notify", "services": {"mobile_app_test_phone": {}}}]
            if path.endswith("check_config"):
                return {"result": "valid"}
            if path.endswith("/input_text.msb_counter_alarm_phone"):
                return {"state": phone}
            if path.endswith("/states"):
                return [{"entity_id": "automation.operator_warning", "state": "on",
                         "attributes": {"id": "msb_counter_reporting_warning"}},
                        {"entity_id": "sensor.msb_gate_reset_watch", "state": "Waiting"}]
            return []
        for expected_checks in (2, 1):  # First install and a retry on the current package.
            calls.clear()
            with patch.object(installer, "api", side_effect=server):
                installer.install("test", self.share, phone)
            paths = [path for path, _ in calls]
            self.assertEqual(paths.count(installer.CONFIG_CHECK), expected_checks)
            self.assertEqual(paths[0], installer.CONFIG_CHECK)
            self.assertEqual(paths[-1], "/api/services/notify/mobile_app_test_phone")
            self.assertEqual([path for path in paths if path.endswith("/reload")], [
                "/api/services/input_text/reload", "/api/services/template/reload", "/api/services/automation/reload"])
            self.assertFalse(any("restart" in path for path in paths))

    def test_stops_on_local_change(self):
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp) / "kiosk_alerts.yaml"
            target.write_bytes(b"locally changed")
            with self.assertRaises(RuntimeError):
                installer.replace_file(target, b"previous", b"candidate")
            self.assertEqual(target.read_bytes(), b"locally changed")
