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


# GAL 2026-12-18 | Reviewed HA audit profiles grouped by device or confirmed
# camera host. Keys are for matching only. Never substitute a tablet stream
# into an existing Overview card or silently merge separate cameras by name.
PROFILE_KEYS = {
    "camera.cam_stars_balanced": "camera.stars_profile001_substream",
    "camera.cam_to_ra_clear": "camera.traffic_cam_to_ra_fluent",
    "camera.candyland_media_profile1": "camera.candyland_media_profile2",
    "camera.church_media_profile1": "camera.church_media_profile2",
    "camera.fc_carcounter_media_profile1": "camera.fc_carcounter_media_profile2",
    "camera.food_collection_media_profile1": "camera.food_collection_media_profile2",
    "camera.front_gate_media_profile1": "camera.front_gate_media_profile2",
    "camera.hwy_42n_clear": "camera.cam_hwy_42n_profile001_substream",
    "camera.igloo_volunteers": "camera.igloo_colunteers_media_profile2",
    "camera.northern_lights_media_profile1": "camera.northern_lights_media_profile2",
    "camera.traffic_cam_hwy_42n_profile000_mainstream": "camera.cam_hwy_42n_profile001_substream",
    "camera.traffic_cam_hwy_42s_profile000_mainstream": "camera.cam_hwy_42s_profile001_substream",
    "camera.traffic_cam_stars_fluent": "camera.stars_profile001_substream",
    "camera.traffic_hwy_42n_fluent": "camera.cam_hwy_42n_profile001_substream",
    "camera.traffic_hwy_42s_fluent": "camera.cam_hwy_42s_profile001_substream",
    "camera.traffic_polarbear_cam_media_profile1": "camera.polarbear_cam_media_profile2",
    "camera.traffic_stars_profile000_mainstream": "camera.stars_profile001_substream",
    "camera.vt_common_profile102": "camera.vt_common_profile100",
    "camera.vt_office_profile102": "camera.vt_office_profile100",
    "camera.vt_parking_cam_media_profile1": "camera.vt_parking_cam_media_profile2",
}


def camera_key(entity):
    return PROFILE_KEYS.get(entity, entity)


def patch(before):
    # Derive missing cards from the tracked YAML. Retain live video settings.
    source = yaml.safe_load((ROOT / "ha/dashboard/overview.yaml").read_text(encoding="utf-8"))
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
        key = camera_key(entity)
        if card.get("type") != "custom:webrtc-camera" or key not in expected:
            raise ValueError(f"Unrecognized Overview camera card {entity}. No changes made.")
        if key in live:
            raise ValueError(f"Two cards for one camera: {live[key]['entity']} and {entity}. No changes made.")
        live[key] = card
    if set(expected) - set(live) - {RA, *EXTRA}:
        raise ValueError("Missing existing admin traffic feeds. Review Overview > Cameras.")
    default_cards = view(source)["sections"][0]["cards"][1]["cards"]
    if [camera_key(c["entity"]) for c in default_cards] != expected:
        raise ValueError("Admin template differs from the shared traffic roster.")
    feeds[:] = [live.get(camera_key(c["entity"]), c) for c in default_cards]
    if len(security) == 2 and security[0].get("heading") == "Volunteer Trailer - Security":
        wrapper = view(source)["sections"][1]["cards"][0]
        wrapper["card"] = security[1]
        security[:] = [wrapper]
    if len(security) != 1 or security[0].get("type") != TYPE:
        raise ValueError("Unrecognized security section.")
    grid = security[0]["card"]
    if (grid.get("type") != "grid" or len(grid["cards"]) != 3
            or {camera_key(c.get("entity")) for c in grid["cards"]} != VT
            or [camera_key(c["entity"]) for c in feeds] != expected
            or len(list(video_cards(view(after)))) != len(expected) + 3):
        raise ValueError("Unexpected camera grid. Check the three VT feeds.")
    return after


def select_admin(call):
    # GAL 2026-12-18 | The park uses Overview for administration. Never
    # infer another target from its title or copy a complete YAML dashboard.
    items = [d for d in call("lovelace/dashboards/list") if d.get("url_path") == "lovelace"]
    if len(items) != 1 or items[0].get("mode") != "storage":
        raise ValueError("Expected one stored Overview at /lovelace. No changes made.")
    route = {"url_path": "lovelace"}
    try:
        config = call("lovelace/config", force=True, **route)
    except RuntimeError as error:
        # Older HA APIs represent Overview by omitting url_path.
        if "not_found" not in str(error):
            raise
        route = {}
        config = call("lovelace/config", force=True)
    names = [v.get("path") for v in config.get("views", [])]
    print("Overview view paths", names)
    if not {"cameras", "counts", "car-count-audit"}.issubset(names) or "show-control" in names:
        raise ValueError("Unexpected Overview layout. No changes made.")
    camera_view = view(config)
    print("Overview camera entities", [c.get("entity") for c in video_cards(camera_view)])
    updated = patch(config)
    # Restoring this one view must reproduce the entire original dashboard.
    check = deepcopy(updated)
    check["views"][names.index("cameras")] = camera_view
    if check != config:
        raise RuntimeError("Unexpected edit outside Cameras. No changes made.")
    return route, config, updated


def manage(call, share):
    if not call("auth/current_user").get("is_admin"):
        raise ValueError("Use the park HA administrator account.")
    route, before, after = select_admin(call)
    def read():
        return call("lovelace/config", force=True, **route)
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
        call("lovelace/config/save", config=after, **route)
    if read() != after:
        raise RuntimeError("Admin dashboard readback failed.")
    print("Verified Overview and all other tabs. Refresh", HA + "/lovelace/cameras")


def run(token, share):
    import websocket
    with closing(websocket.create_connection(HA.replace("http:", "ws:") + "/api/websocket",
                                             timeout=30, suppress_origin=True)) as ws:
        manage(connect(ws, token), share)


if __name__ == "__main__":
    authorize(run)
