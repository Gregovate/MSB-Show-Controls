"""Install the counter alarms on park HA and send a test to Greg's chosen phone."""
import argparse
import hashlib
from datetime import datetime
import json
from pathlib import Path
import re
import sys
import tempfile
import time
from urllib.error import HTTPError
from urllib.request import Request, urlopen

from install_audit_warning import HA, login, post


ROOT = Path(__file__).resolve().parents[1]
PACKAGE = ROOT / "ha/packages/kiosk_alerts.yaml"
PHONE = re.compile(r"notify\.mobile_app_[a-z0-9_]+")
DEFAULT_SHARE = Path(r"\\192.168.3.20\config")
CONFIG_CHECK = "/api/config/core/check_config"
# Normalized package hashes from the two supported earlier installs.
PREVIOUS_PACKAGES = {
    "3b20dce6da6e0b087fe81bf11982bfe4200b9ffd2ee04e98efb10d91199dec64",
    "e58aa1ececb91064da385c719ac07d17d40036856d60ba87152085a36ff4ea30",
}


def api(token, path, data=None):
    headers = {"Authorization": "Bearer " + token, "Content-Type": "application/json"}
    body = None if data is None else json.dumps(data).encode()
    request = Request(HA + path, data=body, headers=headers)
    try:
        with urlopen(request, timeout=60) as reply:
            return json.load(reply)
    except HTTPError as error:
        if error.code not in (401, 403):
            raise
        error.close()
        raise PermissionError(
            f"Park Home Assistant denied {request.get_method()} {path} (HTTP {error.code}). "
            f"Sign in at {HA} in your default browser with your park Home Assistant "
            "administrator account, then run the installer again."
        ) from error


def choose_phone(services, requested):
    actions = sorted("notify." + name for group in services if group["domain"] == "notify"
                     for name in group["services"] if PHONE.fullmatch("notify." + name))
    if not actions:
        raise ValueError("No registered Companion App notification actions on this HA.")
    if requested:
        if requested not in actions:
            raise ValueError("Phone action is not registered: " + requested)
        return requested
    for number, name in enumerate(actions, 1):
        print(f"{number}. {name}")
    answer = input("Select the number for YOUR phone: ").strip()
    if not answer.isdecimal() or not 1 <= int(answer) <= len(actions):
        raise ValueError("No phone selected.")
    return actions[int(answer) - 1]


def replace_file(target, expected, content):
    with tempfile.NamedTemporaryFile(dir=target.parent, delete=False, suffix=".tmp") as stream:
        tmp = Path(stream.name)
    try:
        tmp.write_bytes(content)
        if tmp.read_bytes() != content or target.read_bytes() != expected:
            raise RuntimeError("Copy verification failed or the live package changed.")
        tmp.replace(target)
        if target.read_bytes() != content:
            raise RuntimeError("Park configuration readback failed.")
    finally:
        tmp.unlink(missing_ok=True)


def check_config(token):
    check = api(token, CONFIG_CHECK, {})
    if check.get("result") != "valid":
        raise RuntimeError(f"HA rejected the configuration: {check}")


def reload_alarms(token, phone=None):
    if phone:
        helper = "input_text.msb_counter_alarm_phone"
        api(token, "/api/services/input_text/set_value", {"entity_id": helper, "value": phone})
        if api(token, "/api/states/" + helper).get("state") != phone:
            raise RuntimeError("HA did not confirm the selected phone.")
    for domain in ("template", "automation"):
        api(token, f"/api/services/{domain}/reload", {})


def install(token, share, phone):
    # Verify the administrator session on the existing configuration before any write.
    check_config(token)
    phone = choose_phone(api(token, "/api/services"), phone)
    target = share / "packages" / PACKAGE.name
    original = target.read_bytes()
    source = PACKAGE.read_text(encoding="utf-8")
    live = original.decode("utf-8-sig").replace("\r\n", "\n")
    if "unique_id: msb_kiosk_counter_alert" not in live:
        raise ValueError("The installed package does not contain the park's counter alert.")

    if live != source and hashlib.sha256(live.encode()).hexdigest() not in PREVIOUS_PACKAGES:
        raise ValueError("Local edits found in kiosk_alerts.yaml. Compare it with the tracked package before merging.")
    changed = source != live
    content = source.encode()
    if changed:
        backup = target.with_name(f"{target.name}.{datetime.now():%Y%m%d-%H%M%S-%f}.bak")
        with backup.open("xb") as stream:
            stream.write(original)
        print("Previous package:", backup)
    reload_started = False
    try:
        if changed:
            replace_file(target, original, content)
            check_config(token)
        # A lost reply can follow a successful reload. An explicit denial cannot.
        reload_started = True
        try:
            api(token, "/api/services/input_text/reload", {})
        except PermissionError:
            reload_started = False
            raise
        reload_alarms(token, phone)
        for _ in range(25):
            states = api(token, "/api/states")
            watch = next((s for s in states if s["entity_id"] == "sensor.msb_gate_reset_watch"), {})
            enabled = any(s["entity_id"].startswith("automation.") and s["state"] == "on"
                          and s.get("attributes", {}).get("id") == "msb_counter_reporting_warning"
                          for s in states)
            if enabled and watch.get("state") in {"Waiting", "Checking", "Confirmed", "Unconfirmed", "Not scheduled", "Schedule unavailable"}:
                print("Gate reset monitor:", watch["state"])
                break
            time.sleep(1)
        else:
            raise RuntimeError("HA did not report both the active alarm automation and reset monitor.")
    except Exception as install_error:
        if changed:
            try:
                current = target.read_bytes()
                if current == content:
                    replace_file(target, content, original)
                    print("Restored and verified the previous alarm file.")
                elif current != original:
                    raise RuntimeError("The live file changed during installation. Review the backup before retrying.")
                if reload_started:
                    check_config(token)
                    api(token, "/api/services/input_text/reload", {})
                    reload_alarms(token)
            except Exception as recovery_error:
                raise RuntimeError(f"{install_error}\nRollback could not be confirmed: {recovery_error}") from install_error
        raise
    domain, name = phone.split(".", 1)
    try:
        api(token, f"/api/services/{domain}/{name}",
            {"title": "MSB counter alarm test", "message": "Greg, this is the test of your park counter alarm."})
    except (OSError, ValueError) as error:
        raise RuntimeError(f"The alarm monitor is active. The test push could not be confirmed: {error}") from error
    print("Home Assistant accepted the test push to", phone)
    print("Confirm that the test arrived on your phone.")


def main():
    options = argparse.ArgumentParser(description=__doc__)
    options.add_argument("--config", type=Path, default=DEFAULT_SHARE)
    options.add_argument("--phone", help="Exact registered notify.mobile_app_ action for Greg")
    args = options.parse_args()
    print("Use your park Home Assistant administrator account in the browser.", flush=True)
    auth = login()
    try:
        install(auth["access_token"], args.config, args.phone)
    finally:
        try:
            post("/auth/token", {"action": "revoke", "token": auth["refresh_token"]})
        except OSError as error:
            print(f"Could not confirm installer session revocation: {error}", file=sys.stderr)


if __name__ == "__main__":
    try:
        main()
    except (OSError, RuntimeError, ValueError) as error:
        raise SystemExit(f"STOP: {error}") from None
