"""Switch only the two text helpers of the existing food message after installation."""
import argparse
from contextlib import closing
from datetime import datetime
import json
from pathlib import Path
from urllib.request import Request, urlopen

import websocket

from install_audit_warning import HA, login, post

LINES = {
    "input_text.msb_signs_message_17_line1": "{food_lbs} LBS",
    "input_text.msb_signs_message_17_line2": "{food_goal_pct}% OF GOAL",
}
PUBLISHER = "msb_signs_publish_v2"
TOPIC = "msb/signs/bridge/control"


class ParkHA:
    def __init__(self, token):
        self.token = token

    def request(self, path, body=None):
        # All reads and actions go to the fixed park HA address from the existing login.
        data = json.dumps(body).encode() if body is not None else None
        headers = {"Authorization": f"Bearer {self.token}", "Content-Type": "application/json"}
        with urlopen(Request(HA + path, data=data, headers=headers), timeout=20) as response:
            return response.read().decode()

    def read(self, entity):
        value = json.loads(self.request("/api/states/" + entity))["state"]
        if value in ("unknown", "unavailable"):
            raise ValueError(f"{entity} is {value}")
        return value

    def write(self, entity, value):
        self.request("/api/services/input_text/set_value", {"entity_id": entity, "value": value})

    def verify_publisher(self):
        # Ask the running automation for its loaded template. Checking the YAML on
        # the SMB share alone cannot distinguish a copied file from an active update.
        lookup = ("{{ states.automation | selectattr('attributes.id', 'defined') "
                  "| selectattr('attributes.id', 'eq', 'msb_signs_publish_v2') "
                  "| selectattr('state', 'eq', 'on') | map(attribute='entity_id') | list | to_json }}")
        publishers = json.loads(self.request("/api/template", {"template": lookup}))
        if len(publishers) != 1:
            raise ValueError("Expected one enabled Signs: Publish Live Controls automation")
        address = HA.replace("http:", "ws:", 1) + "/api/websocket"
        with closing(websocket.create_connection(address, timeout=20, suppress_origin=True)) as ws:
            if json.loads(ws.recv()).get("type") != "auth_required":
                raise RuntimeError("Unexpected HA greeting")
            ws.send(json.dumps({"type": "auth", "access_token": self.token}))
            if json.loads(ws.recv()).get("type") != "auth_ok":
                raise RuntimeError("HA authorization failed")
            ws.send(json.dumps({"id": 1, "type": "automation/config", "entity_id": publishers[0]}))
            reply = json.loads(ws.recv())
            if not reply.get("success"):
                raise ValueError("Could not read the active sign publisher")
        config = reply["result"]["config"]
        payloads = [a["data"]["payload"] for a in config.get("actions", [])
                    if a.get("action") == "mqtt.publish" and a.get("data", {}).get("topic") == TOPIC]
        if config.get("id") != PUBLISHER or len(payloads) != 1 or "{food_goal_pct}" not in payloads[0]:
            raise ValueError("The loaded sign publisher does not contain the reviewed food tokens")
        # Rendering here neither invokes the automation nor publishes MQTT. Its
        # own gates check the verified weight, percentage, reporting day and season.
        rendered = json.loads(self.request("/api/template", {"template": payloads[0]}))
        if rendered["ha"].get("food_lbs") is None:
            raise ValueError("The sign publisher has no verified current-season food snapshot yet")


def read_lines(ha):
    return {entity: ha.read(entity) for entity in LINES}


def replace_lines(ha, before, after):
    touched = []
    try:
        for entity, new in after.items():
            if ha.read(entity) != before[entity]:
                raise RuntimeError(f"{entity} changed while preparing the update")
            if before[entity] == new:
                continue
            # Include an ambiguous write in rollback if HA accepted it before timeout.
            touched.append(entity)
            ha.write(entity, new)
        if read_lines(ha) != after:
            raise RuntimeError("Slot 17 readback differs from the requested text")
    except Exception:
        for entity in reversed(touched):
            if ha.read(entity) == after[entity]:
                ha.write(entity, before[entity])
        raise


def configure(ha, backup_dir, restore=None):
    before = read_lines(ha)
    if restore is not None:
        source = json.loads(restore.read_text(encoding="utf-8"))
        desired = source["lines"]
        if (source.get("ha") != HA or set(desired) != set(LINES)
                or any(not isinstance(value, str) for value in desired.values())):
            raise ValueError("Expected a park HA slot 17 backup")
        for entity, value in before.items():
            if value not in (desired[entity], LINES[entity]):
                raise ValueError(f"{entity} was edited since cutover; review the backup first")
    else:
        ha.verify_publisher()
        desired = LINES
    if before == desired:
        print("Both slot 17 text fields already match.")
        return
    if restore is None:
        backup = backup_dir / datetime.now().strftime("MSB-food-slot17-%Y%m%d-%H%M%S-%f.json")
        with backup.open("x", encoding="utf-8") as stream:
            json.dump({"ha": HA, "lines": before}, stream, indent=2)
        print("Previous slot 17 text:", backup, flush=True)
    replace_lines(ha, before, desired)
    print("Verified both slot 17 text fields.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    action = parser.add_mutually_exclusive_group(required=True)
    action.add_argument("--apply", action="store_true")
    action.add_argument("--restore", type=Path)
    args = parser.parse_args()
    credentials = login()
    try:
        configure(ParkHA(credentials["access_token"]), Path.home(), args.restore)
    finally:
        post("/auth/token", {"action": "revoke", "token": credentials["refresh_token"]})
