"""GAL 2026-12-18 | Isolate the video comparison from every production dashboard."""
import argparse
from datetime import datetime
import json
from pathlib import Path
import sys
import webbrowser

import yaml
from install_audit_warning import HA, login, post

SOURCE = Path(__file__).resolve().parents[1] / "ha/dashboard/camera-comparison.yaml"
PATH = "msb-camera-comparison"
META = dict(url_path=PATH, mode="storage", title="MSB Camera Comparison",
            require_admin=True, show_in_sidebar=False)
URL = f"{HA}/{PATH}/north"


def video_cards(node):
    if isinstance(node, list):
        for child in node:
            yield from video_cards(child)
    elif isinstance(node, dict):
        if node.get("type") == "custom:webrtc-camera":
            yield node
        for child in node.values():
            yield from video_cards(child)


def load_dashboard():
    config = yaml.safe_load(SOURCE.read_text(encoding="utf-8"))
    cards = list(video_cards(config))
    if (len(cards) != 6 or len({c["entity"] for c in cards}) != 6 or
            any(c.get("media") != "video" or c.get("mode") != "webrtc" or
                c.get("muted") is not True for c in cards)):
        raise RuntimeError("Expected six distinct muted, video-only WebRTC cards.")
    return config


def connect(ws, token):
    if json.loads(ws.recv()).get("type") != "auth_required":
        raise RuntimeError("Unexpected Home Assistant greeting.")
    ws.send(json.dumps(dict(type="auth", access_token=token)))
    if json.loads(ws.recv()).get("type") != "auth_ok":
        raise RuntimeError("Home Assistant authorization failed.")
    seq = 0

    def call(command, **params):
        nonlocal seq
        seq += 1
        ws.send(json.dumps(dict(type=command, id=seq, **params)))
        response = json.loads(ws.recv())
        if response.get("id") != seq or not response.get("success"):
            code = response.get("error", {}).get("code", "unexpected_reply")
            raise RuntimeError(f"{command} failed ({code}).")
        return response.get("result")
    return call


def manage(call, preview=False, remove=False, home=None):
    config = load_dashboard()

    def current():
        items = [d for d in call("lovelace/dashboards/list") if d.get("url_path") == PATH]
        if not items:
            return None
        if len(items) != 1 or not items[0].get("id") or any(
                items[0].get(k) != v for k, v in META.items()):
            raise RuntimeError("The comparison URL is already in use. Left unchanged.")
        return items[0]["id"]

    def read():
        return call("lovelace/config", url_path=PATH, force=True)

    existing = current()
    if existing and read() != config:
        raise RuntimeError("The existing comparison differs. No overwrite or removal.")
    if remove:
        if not existing:
            print("Comparison already absent.")
            return
        if preview:
            print("Would remove only the unchanged comparison dashboard.")
            return
        folder = (home or Path.home()) / "MSB-Backups"
        folder.mkdir(exist_ok=True)
        file = folder / datetime.now().strftime("CameraComparison-%Y%m%d-%H%M%S-%f.json")
        with file.open("x", encoding="utf-8") as stream:
            json.dump(dict(metadata=META, config=config), stream, indent=2)
        print("Comparison backup:", file)
        if current() != existing or read() != config:
            raise RuntimeError("Comparison changed. Removal canceled.")
        call("lovelace/dashboards/delete", dashboard_id=existing)
        if current() is not None:
            raise RuntimeError("Could not verify removal.")
        print("Removed and verified the temporary comparison dashboard.")
        return

    # Report missing sources without requesting any camera streams or saving states.
    states = {s["entity_id"]: s["state"] for s in call("get_states")}
    unavailable = [c["entity"] for c in video_cards(config)
                   if states.get(c["entity"]) in (None, "unavailable")]
    if unavailable:
        raise RuntimeError("Missing or unavailable camera entities: " + ", ".join(unavailable))
    if existing:
        print("Existing comparison verified.")
    elif preview:
        print("Six entities found. Would create the hidden admin comparison dashboard.")
    else:
        # Never save to the default dashboard. Only a newly created path may be written.
        item = call("lovelace/dashboards/create", **META)
        if not item.get("id") or current() != item["id"]:
            raise RuntimeError("Could not verify the new dashboard identity. Check HA dashboards.")
        call("lovelace/config/save", url_path=PATH, config=config)
        if current() != item["id"] or read() != config:
            raise RuntimeError("Comparison readback failed. Inspect the temporary dashboard.")
        print("Comparison created and verified.")
    print(URL)


def main():
    import websocket
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--preview", action="store_true")
    parser.add_argument("--remove", action="store_true")
    args = parser.parse_args()
    credentials = login()
    try:
        ws = websocket.create_connection(HA.replace("https:", "wss:").replace("http:", "ws:") +
                                         "/api/websocket", timeout=30, suppress_origin=True)
        try:
            manage(connect(ws, credentials["access_token"]), args.preview, args.remove)
        finally:
            ws.close()
    finally:
        post("/auth/token", dict(action="revoke", token=credentials["refresh_token"]))
    if not args.preview and not args.remove:
        webbrowser.open(URL)


if __name__ == "__main__":
    try:
        main()
    except RuntimeError as error:
        sys.exit(str(error))
    except Exception as error:
        sys.exit(f"{type(error).__name__}: check browser login, HA availability and dashboards before retrying.")
