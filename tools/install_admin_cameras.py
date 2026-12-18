"""GAL 2026-12-18 | Add missing admin feeds and make VT security on demand."""
from copy import deepcopy
from contextlib import closing
from hashlib import sha256
from urllib.request import urlopen
import yaml
from install_dashboard_module import ROOT, HA, authorize, install_resource, publish_module
from install_camera_comparison import connect, video_cards
from install_traffic_views import VT, view, templates

MODULE = "msb-vt-cameras.js"
TYPE = "custom:msb-vt-cameras"
EXTRA = ["camera.lpr_media_profile1"]
RA = "camera.traffic_cam_to_ra_fluent"


def patch(before):
    # Derive the two new cards from the tracked YAML. Retain live video settings.
    source = yaml.safe_load((ROOT / "ha/dashboard/show-administration.yaml").read_text(encoding="utf-8"))
    expected = templates() + EXTRA
    after = deepcopy(before)
    sections = view(after)["sections"]
    if len(sections) != 2:
        raise ValueError("Unexpected admin camera sections.")
    traffic, security = [s["cards"] for s in sections]
    if (len(traffic) != 2 or traffic[0].get("heading") != "Live Traffic Cameras"
            or traffic[1].get("type") != "grid"):
        raise ValueError("Unexpected traffic layout.")
    feeds = traffic[1]["cards"]
    # GAL 2026-12-18 | Keep live cards and settings across the 11, 12 and 13 feed layouts.
    # Cam to RA is a shared traffic camera. Only the LPR is admin-only in this grid.
    live = {}
    for card in feeds:
        entity = card.get("entity")
        if card.get("type") != "custom:webrtc-camera" or entity not in expected or entity in live:
            raise ValueError("Unknown or duplicate admin camera. Review Show Administration.")
        live[entity] = card
    if set(expected) - set(live) - {RA, *EXTRA}:
        raise ValueError("Missing existing admin traffic feeds. Review Show Administration.")
    default_cards = view(source)["sections"][0]["cards"][1]["cards"]
    if [c["entity"] for c in default_cards] != expected:
        raise ValueError("Admin template differs from the shared traffic roster.")
    feeds[:] = [live.get(c["entity"], c) for c in default_cards]
    if len(security) == 2 and security[0].get("heading") == "Volunteer Trailer - Security":
        wrapper = view(source)["sections"][1]["cards"][0]
        wrapper["card"] = security[1]
        security[:] = [wrapper]
    if len(security) != 1 or security[0].get("type") != TYPE:
        raise ValueError("Unrecognized security section.")
    grid = security[0]["card"]
    if (grid.get("type") != "grid" or len(grid["cards"]) != 3
            or {c.get("entity") for c in grid["cards"]} != VT
            or [c["entity"] for c in feeds] != expected
            or len(list(video_cards(view(after)))) != len(expected) + 3):
        raise ValueError("Unexpected camera grid. Check the three VT feeds.")
    return after


def select_admin(call):
    # GAL 2026-12-18 | HA dashboard titles and URL slugs can change independently.
    # Identify the live layout before publishing resources or touching any dashboard.
    import re
    dashboards = call("lovelace/dashboards/list")
    print("HA dashboards (mode | URL path | title)")
    for item in dashboards:
        print(" ", item.get("mode"), "|", item.get("url_path"), "|", item.get("title"))
    matches = []
    for item in dashboards:
        path = item.get("url_path")
        label = (str(path) + " " + str(item.get("title") or "")).lower()
        if (item.get("mode") != "storage" or not path or path == "lovelace"
                or any(word in label for word in ("overview", "kiosk", "captain", "comparison"))):
            continue
        try:
            config = call("lovelace/config", url_path=path, force=True)
            views = config.get("views", [])
            names = [v.get("path") for v in views]
            if "cameras" not in names or "counts" not in names:
                print(" ", path, "skipped. View paths", names)
                continue
            if any(name in names for name in ("car-count-audit", "cash-entry", "show-control")):
                print(" ", path, "skipped. Overview or operator views present.")
                continue
            headings = {card.get("heading") for v in views if v.get("path") == "counts"
                        for section in v.get("sections", []) for card in section.get("cards", [])}
            if not ({"Admin / Danger Zone", "Show Time Setup", "Device Health"} & headings):
                print(" ", path, "skipped. No recognized admin heading in Counts.")
                continue
            # Verify the feed list and VT section on a deep copy.
            updated = patch(config)
            matches.append((path, config, updated, bool(re.search(r"admin", label))))
            print(" ", path, "verified admin controls and camera layout.")
        except (ValueError, RuntimeError, KeyError, TypeError, AttributeError) as error:
            print(" ", path, "skipped.", error)
    if not matches:
        raise ValueError("No compatible Show Administration dashboard. No changes made.")
    if len(matches) == 1 and matches[0][3]:
        chosen = matches[0]
    else:
        # Never guess between compatible dashboards or an unfamiliar title.
        print("Select Show Administration only. Press Enter to cancel.")
        for i, candidate in enumerate(matches, 1):
            print(i, candidate[0])
        try:
            answer = input("Dashboard number > ").strip()
        except EOFError:
            answer = ""
        if answer not in {str(i) for i in range(1, len(matches) + 1)}:
            raise ValueError("Selection canceled. No changes made.")
        chosen = matches[int(answer) - 1]
    print("Selected Show Administration", chosen[0])
    return chosen[:3]


def manage(call, share):
    if not call("auth/current_user").get("is_admin"):
        raise ValueError("Use the park HA administrator account.")
    path, before, after = select_admin(call)
    def read():
        return call("lovelace/config", url_path=path, force=True)
    if read() != before:
        raise RuntimeError("Dashboard changed during discovery. No changes made.")
    states = {s["entity_id"] for s in call("get_states")}
    missing = {c["entity"] for c in video_cards(view(after))} - states
    if missing:
        raise ValueError("Missing HA entities " + ", ".join(sorted(missing)))
    content = (ROOT / "ha/www" / MODULE).read_bytes()
    url = f"/local/{MODULE}?v={sha256(content).hexdigest()[:16]}"
    publish_module(share, content, MODULE)
    with urlopen(HA + url, timeout=20) as reply:
        if reply.read() != content:
            raise RuntimeError("Served VT module did not match the repository.")
    install_resource(call, url)
    if before != after:
        from datetime import datetime
        from pathlib import Path
        import json
        folder = Path.home() / "MSB-Backups"
        folder.mkdir(exist_ok=True)
        file = folder / datetime.now().strftime("AdminCameras-%Y%m%d-%H%M%S-%f.json")
        with file.open("x", encoding="utf-8") as stream:
            json.dump(before, stream, indent=2)
        print("Backup:", file)
        if read() != before:
            raise RuntimeError("Dashboard changed during installation. Stopped.")
        call("lovelace/config/save", url_path=path, config=after)
    if read() != after:
        raise RuntimeError("Admin dashboard readback failed.")
    print("Verified Show Administration. Refresh", HA + "/" + path + "/cameras")


def run(token, share):
    import websocket
    with closing(websocket.create_connection(HA.replace("http:", "ws:") + "/api/websocket",
                                             timeout=30, suppress_origin=True)) as ws:
        manage(connect(ws, token), share)


if __name__ == "__main__":
    authorize(run)
