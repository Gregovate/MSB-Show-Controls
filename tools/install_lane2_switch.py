"""GAL 2026-12-19: migrate live Lane 2 references without replacing dashboards.

Run on the park PC with access to the HA configuration share.
Preserve existing dashboard confirmation actions and local customizations.
"""
import json
from contextlib import closing
from datetime import datetime
from pathlib import Path
from urllib.request import Request, urlopen

import yaml
import websocket
from install_audit_warning import HA, login, post

OLD = "input_boolean.lane_2_open"
NEW = "switch.lane_2_switch"
SHARE = Path(r"\\192.168.3.20\config")
PACKAGES = ("traffic_analytics.yaml", "sign2_queue_wait.yaml")


def patch(value):
    """Replace references, retaining existing controls and confirmation dialogs."""
    if isinstance(value, str):
        return value.replace(OLD, NEW)
    if isinstance(value, list):
        return [patch(item) for item in value]
    if not isinstance(value, dict):
        return value
    # Convert only service calls whose target is the old Lane 2 helper.
    related = OLD in json.dumps(value.get("target", {})) or OLD in json.dumps(value.get("data", {})) or value.get("entity_id") == OLD
    result = {k: patch(v) for k, v in value.items()}
    if related:
        for key in ("service", "action", "perform_action"):
            if result.get(key) in ("input_boolean.turn_on", "input_boolean.turn_off", "input_boolean.toggle"):
                result[key] = result[key].replace("input_boolean.", "switch.")
    return result


def package_patch(name, raw):
    """Keep live YAML formatting and guard compliance against lost connectivity."""
    result = raw.replace(OLD, NEW)
    if name == "traffic_analytics.yaml":
        marker = "unique_id: msb_lane_2_compliance"
        if result.count(marker) != 1:
            raise RuntimeError("Expected exactly one compliance sensor.")
        start = result.index(marker)
        original = """availability: "{{ is_state('binary_sensor.msb_show_open', 'off') or states('sensor.msb_in_park_cars_canonical') | float(-1) >= 0 }}" """
        # Match the exact reviewed availability expression, independent of trailing whitespace.
        original = original.rstrip()
        replacement = """availability: "{{ (is_state('binary_sensor.msb_show_open', 'off') or states('sensor.msb_in_park_cars_canonical') | float(-1) >= 0) and states('switch.lane_2_switch') in ['on','off'] }}\""""
        before, tail = result[:start], result[start:]
        if original in tail:
            tail = tail.replace(original, replacement, 1)
        elif replacement not in tail:
            raise RuntimeError("Live compliance availability differs from reviewed expression.")
        result = before + tail
    yaml.safe_load(result)
    return result


def run():
    backup = Path.home() / "MSB-Backups" / datetime.now().strftime("Lane2-%Y%m%d-%H%M%S-%f")
    backup.mkdir(parents=True)
    auth = login()
    token = auth["access_token"]
    headers = {"Authorization": "Bearer " + token, "Content-Type": "application/json"}

    def api(path, payload=None):
        request = Request(HA + "/api/" + path, headers=headers,
                          data=None if payload is None else json.dumps(payload).encode())
        with urlopen(request, timeout=90) as response:
            return json.load(response)

    try:
        state = api("states/" + NEW)["state"]
        if state not in ("on", "off"):
            raise RuntimeError("Physical Lane 2 switch is unavailable.")
        if api("config/core/check_config", {}).get("result") != "valid":
            raise RuntimeError("Existing HA configuration is invalid.")
        files = {}
        for name in PACKAGES:
            path = SHARE / "packages" / name
            raw = path.read_bytes()
            after = package_patch(name, raw.decode("utf-8"))
            files[path] = (raw, after.encode("utf-8"))
            (backup / name).write_bytes(raw)
        address = HA.replace("http:", "ws:") + "/api/websocket"
        with closing(websocket.create_connection(address, timeout=30, suppress_origin=True)) as ws:
            if json.loads(ws.recv()).get("type") != "auth_required":
                raise RuntimeError("Unexpected websocket greeting.")
            ws.send(json.dumps({"type": "auth", "access_token": token}))
            if json.loads(ws.recv()).get("type") != "auth_ok":
                raise RuntimeError("Websocket authorization failed.")
            sequence = 0

            def call(command, **args):
                nonlocal sequence
                sequence += 1
                ws.send(json.dumps(dict(id=sequence, type=command, **args)))
                while True:
                    reply = json.loads(ws.recv())
                    if reply.get("id") == sequence:
                        break
                if not reply.get("success"):
                    raise RuntimeError(f"{command}: {reply.get('error')}")
                return reply.get("result")

            dashboards = call("lovelace/dashboards/list")
            paths = [None] + [d["url_path"] for d in dashboards
                              if d.get("mode") == "storage" and d.get("url_path")]
            changes = []
            for path in dict.fromkeys(paths):
                route = {"url_path": path} if path else {}
                try:
                    before = call("lovelace/config", **route)
                except RuntimeError:
                    if path is None:
                        print("Default dashboard not editable; skipping.")
                        continue
                    raise
                after = patch(before)
                if after != before:
                    (backup / f"{path or 'overview'}.json").write_text(
                        json.dumps(before, indent=2), encoding="utf-8")
                    changes.append((route, before, after))
            # Check for references in other live YAML; don't silently leave active writers.
            for path in SHARE.glob("*.yaml"):
                if path.name in ("secrets.yaml",):
                    continue
                if OLD in path.read_text(encoding="utf-8-sig"):
                    raise RuntimeError(f"Additional live Lane 2 reference: {path.name}; review before migration.")
            for path in (SHARE / "packages").rglob("*.yaml"):
                if path not in files and OLD in path.read_text(encoding="utf-8-sig"):
                    raise RuntimeError(f"Additional live Lane 2 reference: {path}; review before migration.")
            print(f"Backup: {backup}")
            saved = []
            written = []
            try:
                for path, (before, after) in files.items():
                    if path.read_bytes() != before:
                        raise RuntimeError(f"Live file changed during preparation: {path}")
                    if before != after:
                        written.append(path)
                        path.write_bytes(after)
                if api("config/core/check_config", {}).get("result") != "valid":
                    raise RuntimeError("New HA configuration failed validation.")
                for route, _, _ in changes:
                    # Read the current dashboard immediately before patching. The default
                    # route can alias a named dashboard; prior saves may change it.
                    before = call("lovelace/config", **route)
                    after = patch(before)
                    if after == before:
                        print("Already current:", route.get("url_path", "Overview"))
                        continue
                    (backup / f"{route.get('url_path', 'overview')}-before-save.json").write_text(
                        json.dumps(before, indent=2), encoding="utf-8")
                    saved.append((route, before, after))
                    call("lovelace/config/save", config=after, **route)
                    if call("lovelace/config", **route) != after:
                        raise RuntimeError("Dashboard readback mismatch.")
                    print("Verified dashboard:", route.get("url_path", "Overview"))
                api("services/template/reload", {})
                print("Lane 2 migration applied; refresh dashboards.")
                print("Old helper retained for rollback; no relay command was sent.")
            except Exception:
                for route, before, after in reversed(saved):
                    try:
                        current = call("lovelace/config", **route)
                        if current == after:
                            call("lovelace/config/save", config=before, **route)
                        elif current != before:
                            print("Dashboard changed externally; rollback skipped:", route)
                        if call("lovelace/config", **route) == before:
                            print("Rollback verified:", route.get("url_path", "Overview"))
                    except Exception as error:
                        print("Dashboard rollback failed:", error)
                for path in written:
                    path.write_bytes(files[path][0])
                    if path.read_bytes() != files[path][0]:
                        raise RuntimeError(f"Package rollback verification failed: {path}")
                if written:
                    api("services/template/reload", {})
                raise
    finally:
        post("/auth/token", dict(action="revoke", token=auth["refresh_token"]))


if __name__ == "__main__":
    run()
