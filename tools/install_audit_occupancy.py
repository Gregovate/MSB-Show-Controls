"""Add only the occupancy graph and Igloo to RA video to the live Overview."""
from contextlib import closing
from copy import deepcopy
from pathlib import Path

import yaml
from install_dashboard_module import DEFAULT_SHARE, authorize, install_module
from install_counter_timers import check_share

OVERVIEW = Path(__file__).resolve().parents[1] / "ha/dashboard/overview.yaml"
BALANCE = "sensor.msb_in_park_cars_canonical"
CAMERA = "camera.traffic_cam_to_ra_fluent"


def audit(config):
    view, = [v for v in config["views"] if v.get("path") == "car-count-audit"]
    return view["sections"]


def patch(config):
    result = deepcopy(config)
    sections = audit(result)
    source = audit(yaml.safe_load(OVERVIEW.read_text(encoding="utf-8")))
    # Use entity anchors so local card order and unrelated edits survive.
    def graph(c):
        return c.get("type") == "custom:msb-show-occupancy" or (
            c.get("type") == "history-graph" and BALANCE in str(c.get("entities")))

    def camera(c):
        return c.get("entity") == CAMERA

    for match in (graph, camera):
        card, = [c for s in source for c in s["cards"] if match(c)]
        existing = [c for s in sections for c in s["cards"] if match(c)]
        if existing:
            # Upgrade only the exact six-hour card shipped with the first installer.
            old = {"type": "history-graph", "title": "Cars in park · last 6 hours",
                   "hours_to_show": 6, "grid_options": {"columns": "full"},
                   "entities": [{"entity": BALANCE, "name": "Cars in park"}]}
            if match is graph and existing == [old]:
                existing[0].clear()
                existing[0].update(card)
                continue
            if existing != [card]:
                raise ValueError("An existing audit card differs. Review before updating.")
            continue
        if match is graph:
            cards, pos = next_anchor(sections, lambda c: "Gate sample" in c.get("content", "") and BALANCE in c["content"])
            cards.insert(pos + 1, card)
        else:
            cards, _ = next_anchor(sections, lambda c: c.get("entity") == "camera.front_gate_media_profile2")
            cards.append(card)
    return result


def next_anchor(sections, matches):
    # Ambiguous or missing anchors must stop the update before saving.
    hits = [(s["cards"], i) for s in sections for i, c in enumerate(s["cards"]) if matches(c)]
    if len(hits) != 1:
        raise ValueError("Expected one matching audit card. Check the live Overview.")
    return hits[0]


def run(token, share):
    def matches(config):
        return any(v.get("path") == "car-count-audit" for v in config.get("views", []))
    install_module(token, share, "msb-show-occupancy.js", matches, patch)


if __name__ == "__main__":
    try:
        check_share(DEFAULT_SHARE)
    except OSError as error:
        raise SystemExit(f"Check park config share access before installing. {error}") from None
    authorize(run)
