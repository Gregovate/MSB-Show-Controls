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
    return [source(c) for c in video_cards(view(config))]


def restricted(card):
    # GAL 2026-12-18 | Keep trailer security and plate recognition off both tablets.
    return source(card) in PRIVATE or "lpr" in source(card)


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


# GAL 2026-12-18 | Compare physical feeds without changing the live stream selection.
ALIASES = {
    "camera.traffic_hwy_42n_fluent": "camera.cam_hwy_42n_profile001_substream",
    "camera.traffic_hwy_42s_fluent": "camera.cam_hwy_42s_profile001_substream",
    "camera.traffic_cam_stars_fluent": "camera.stars_profile001_substream",
}
PRIVATE = VT | {"camera.vt_office_profile102", "camera.vt_common_profile102",
                "camera.vt_parking_cam_media_profile1", "camera.lpr_media_profile1"}


def source(card):
    # Never print arbitrary URLs or tokens from a live WebRTC card.
    import re
    value = card.get("entity") or card.get("url")
    return value if isinstance(value, str) and re.fullmatch(r"camera\.[a-z0-9_]+", value) else "<unidentified>"


def grid(config):
    matches = []
    for section in view(config).get("sections", []):
        cards = section.get("cards", [])
        if any(c.get("heading") == "Live Traffic Cameras" for c in cards):
            matches.extend(c for c in cards if c.get("type") == "grid")
    if len(matches) != 1:
        raise RuntimeError("Cannot isolate one Live Traffic Cameras grid.")
    return matches[0]["cards"]


def describe(path, config, ids):
    feeds = [source(c) for c in video_cards(view(config))]
    print(path, "ordered WebRTC feeds", ", ".join(feeds) or "(none)")
    print("  Missing exact IDs", sorted(set(ids) - set(feeds)))
    print("  Additional IDs", sorted(set(feeds) - set(ids)))
    print("  Repeated IDs", sorted({e for e in feeds if feeds.count(e) > 1}))
    outside = [source(c) for v in config["views"] if v.get("path") != "cameras"
               for c in video_cards(v) if restricted(c)]
    if outside:
        print("  Restricted feeds outside Cameras", outside)
        raise RuntimeError("Other tabs need separate review.")


def differences(a, b, key="cameras"):
    # Only log field paths. Values can include private connection details.
    if isinstance(a, dict) and isinstance(b, dict):
        for k in sorted(set(a) | set(b)):
            if k not in a or k not in b:
                yield key + "." + k
            else:
                yield from differences(a[k], b[k], key + "." + k)
    elif isinstance(a, list) and isinstance(b, list) and len(a) == len(b):
        for i, (x, y) in enumerate(zip(a, b)):
            yield from differences(x, y, f"{key}[{i}]")
    elif a != b:
        yield key


def reconcile(before, ids, call):
    # Validate both layouts before making any changes to HA.
    errors, after, banks = [], {}, {}
    for path, config in before.items():
        try:
            describe(path, config, ids)
            after[path] = clean(config)
            cards = grid(after[path])
            if not cards or len(list(video_cards(view(after[path])))) != len(cards):
                raise RuntimeError("Unexpected camera layout or feeds outside the traffic grid.")
            bank = banks[path] = {}
            for card in cards:
                entity = source(card)
                if card.get("type") != "custom:webrtc-camera" or (card.get("url") and card.get("entity")):
                    raise RuntimeError("Unrecognized or mixed-source card in traffic grid.")
                if entity in PRIVATE:
                    print("  Remove private feed", entity)
                    continue
                key = ALIASES.get(entity, entity)
                if key not in ids:
                    raise RuntimeError("Unrecognized traffic feed " + entity)
                if key in bank and bank[key] != card:
                    raise RuntimeError("Conflicting cards for " + key)
                bank[key] = card
        except (KeyError, RuntimeError, TypeError, AttributeError) as exc:
            errors.append(f"{path} - {exc}")
    if errors:
        raise RuntimeError("\n".join(errors) + "\nNo changes made.")
    # Use the matching live card on the other tablet for missing slots. If both
    # lack a feed, verify it in HA before adding a muted video-only default.
    defaults = {source(c): c for c in video_cards(view(yaml.safe_load(
        (Path(__file__).resolve().parents[1] / "ha/dashboard/park-captain-kiosk.yaml").read_text(encoding="utf-8"))))}
    available = None
    for path, config in after.items():
        planned = []
        for key in ids:
            card = banks[path].get(key)
            if card is None:
                card = next((bank[key] for bank in banks.values() if key in bank), None)
                if card is None:
                    card = dict(defaults[key], muted=True, media="video", mode="webrtc")
                if available is None:
                    available = {s["entity_id"] for s in call("get_states")}
                if source(card) not in available:
                    raise RuntimeError("Missing HA entity " + source(card) + ". No changes made.")
                print(path, "restore", source(card))
            planned.append(deepcopy(card))
        grid(config)[:] = planned
        if [ALIASES.get(e, e) for e in roster(config)] != ids:
            raise RuntimeError("Traffic roster validation failed. No changes made.")
    a, b = after.values()
    if view(a) != view(b):
        fields = list(differences(view(a), view(b)))
        raise RuntimeError("Other differences at " + ", ".join(fields[:20]) + ". No changes made.")
    return after


def manage(call, preview=False, home=None):
    ids = templates()
    dashboards = call("lovelace/dashboards/list")
    def read(path):
        return call("lovelace/config", url_path=path, force=True)

    before = {}
    for path in FILES:
        if [d.get("mode") for d in dashboards if d.get("url_path") == path] != ["storage"]:
            raise RuntimeError("Missing or ambiguous storage dashboard " + path)
        before[path] = read(path)
    after = reconcile(before, ids, call)
    changed = [p for p in FILES if before[p] != after[p]]
    print(len(ids), "matching traffic feeds. Dashboards requiring updates", changed or "neither dashboard")
    if preview or not changed:
        return
    folder = (home or Path.home()) / "MSB-Backups"
    folder.mkdir(exist_ok=True)
    file = folder / datetime.now().strftime("TrafficViews-%Y%m%d-%H%M%S-%f.json")
    with file.open("x", encoding="utf-8") as stream:
        json.dump(before, stream, indent=2)
    print("Original dashboards saved to", file)
    if any(read(p) != before[p] for p in FILES):
        raise RuntimeError("Concurrent edit detected. No dashboard changes made.")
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
