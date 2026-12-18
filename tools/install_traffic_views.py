"""GAL 2026-12-18 | Keep the two traffic views identical without replacing tablet controls."""
import argparse
from copy import deepcopy
from datetime import datetime
import json
from pathlib import Path
import sys
import yaml
from install_audit_warning import HA, login, post
from install_camera_comparison import connect, video_cards

FILES = {"kiosk-dashboard": "volunteer-trailer-office", "park-captain-dashboard": "park-captain-kiosk"}
VT = {"camera.vt_parking_cam_media_profile2", "camera.vt_office_profile100", "camera.vt_common_profile100"}


def view(config):
    matches = [v for v in config["views"] if v.get("path") == "cameras"]
    if len(matches) != 1:
        raise RuntimeError("Expected one Cameras view.")
    return matches[0]


def roster(config):
    return [c["entity"] for c in video_cards(view(config))]


def restricted(card):
    # GAL 2026-12-18 | Keep trailer security and plate recognition off both tablets.
    return card["entity"] in VT or "lpr" in card["entity"].lower()


def templates():
    folder = Path(__file__).resolve().parents[1] / "ha/dashboard"
    a, b = [yaml.safe_load((folder / (name + ".yaml")).read_text(encoding="utf-8"))
            for name in FILES.values()]
    ids = roster(a)
    if (view(a) != view(b) or not ids or len(ids) != len(set(ids))
            or any(restricted(c) for d in (a, b) for c in video_cards(d))):
        raise RuntimeError("Repository traffic views differ or contain duplicate or trailer feeds.")
    return ids


def clean(config):
    # Only remove the known standalone section. Preserve live media flags and alert cards.
    result = deepcopy(config)
    sections = view(result)["sections"]
    for section in list(sections):
        cards = section.get("cards", [])
        if not any(c.get("heading") == "Volunteer Trailer - Security" for c in cards):
            continue
        grid = cards[1].get("cards", []) if len(cards) == 2 else []
        if (len(sections) != 2 or cards[0].get("type") != "heading"
                or cards[0].get("heading") != "Volunteer Trailer - Security"
                or cards[1].get("type") != "grid" or len(grid) != 3
                or any(c.get("type") != "custom:webrtc-camera" for c in grid)
                or {c.get("entity") for c in grid} != VT):
            raise RuntimeError("Unexpected security section. No changes made.")
        sections.remove(section)
    return result


def manage(call, preview=False, home=None):
    ids = templates()
    dashboards = call("lovelace/dashboards/list")
    def read(path):
        return call("lovelace/config", url_path=path, force=True)

    before, after = {}, {}
    for path in FILES:
        if [d.get("mode") for d in dashboards if d.get("url_path") == path] != ["storage"]:
            raise RuntimeError("Missing or ambiguous storage dashboard " + path)
        before[path] = read(path)
        after[path] = clean(before[path])
        if roster(after[path]) != ids or any(restricted(c) for c in video_cards(after[path])):
            raise RuntimeError("Unexpected camera roster on " + path + ". No changes made.")
    a, b = after.values()
    if view(a) != view(b):
        raise RuntimeError("Other live Cameras differences detected. No changes made.")
    changed = [p for p in FILES if before[p] != after[p]]
    print(len(ids), "matching traffic feeds. Remove trailer section from", changed or "neither dashboard")
    if preview or not changed:
        return
    folder = (home or Path.home()) / "MSB-Backups"
    folder.mkdir(exist_ok=True)
    file = folder / datetime.now().strftime("TrafficViews-%Y%m%d-%H%M%S-%f.json")
    with file.open("x", encoding="utf-8") as stream:
        json.dump(before, stream, indent=2)
    print("Original dashboards saved to", file)
    for path in changed:
        if read(path) != before[path]:
            raise RuntimeError("Concurrent edit detected. Stopped before writing " + path)
        call("lovelace/config/save", url_path=path, config=after[path])
    if any(read(p) != after[p] for p in FILES):
        raise RuntimeError("Readback mismatch. Inspect both dashboards and backup.")
    print("Both Cameras views match. Other tabs verified unchanged.")


def main():
    import websocket
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--preview", action="store_true")
    args = parser.parse_args()
    credentials = login()
    try:
        ws = websocket.create_connection(HA.replace("https:", "wss:").replace("http:", "ws:") +
                                         "/api/websocket", timeout=30, suppress_origin=True)
        try:
            manage(connect(ws, credentials["access_token"]), args.preview)
        finally:
            ws.close()
    finally:
        post("/auth/token", dict(action="revoke", token=credentials["refresh_token"]))


if __name__ == "__main__":
    try:
        main()
    except RuntimeError as error:
        sys.exit(str(error))
    except Exception as error:
        sys.exit(f"{type(error).__name__}: check browser login, HA availability and dashboards before retrying.")
