"""Install the entrance correction and camera cards on the existing admin views."""
import json
from contextlib import closing
from copy import deepcopy

import yaml

from install_audit_warning import HA, install, login, post
from install_nightly_traffic import ROOT, walk


def reset_cards(config, title):
    groups = [node["cards"] for node in walk(config) if isinstance(node.get("cards"), list)
              and any(card.get("title") == title for card in node["cards"])]
    if len(groups) != 1:
        raise ValueError(f"Expected one group containing {title}, found {len(groups)}.")
    return groups[0]


def patch(config):
    source = yaml.safe_load((ROOT / "ha/dashboard/overview.yaml").read_text(encoding="utf-8"))
    result = deepcopy(config)
    for title, role in (("Daily Car Reset", "car"), ("Daily Gate Reset", "gate")):
        cards = reset_cards(result, title)
        tracked = reset_cards(source, title)
        additions = tracked[:next(i for i, card in enumerate(tracked) if card.get("title") == title)]
        index = next(i for i, card in enumerate(cards) if card.get("title") == title)
        if role == "car":
            # Keep the replacement warning on its own inputs, beside the edit.
            labels = {item["entity"]: item["name"] for item in tracked[len(additions)]["entities"]}
            for item in cards[index].get("entities", []):
                if isinstance(item, dict) and item.get("entity") in labels:
                    item["name"] = labels[item["entity"]]
        if cards[:index][-len(additions):] == additions:
            continue
        if role == "car":
            action = additions[-1]["cards"][-1]["tap_action"]
            matches = [card for card in walk(cards[:index]) if card.get("tap_action") == action]
            if matches:
                # Preserve installed cameras and counters while upgrading either prior layout.
                last = cards[index - 1]
                if len(matches) == 1 and last.get("type") in ("grid", "horizontal-stack") and matches[0] in last["cards"]:
                    cards[index - 1] = additions[-1]
                    continue
                if len(matches) == 1 and last == matches[0] and index >= 2 and cards[index-2].get("type") == "markdown":
                    cards[index-2:index] = [additions[-1]]
                    continue
                raise ValueError("Could not identify the installed entrance correction row.")
        if any(c.get("name") in ("Add 1 live entry", "+1 entry") for c in walk(cards)):
            raise ValueError("Existing correction button differs from the repository.")
        old_intro = f"Allows resetting of {role} counter counts and firmware timer variables for fine tuning."
        start = index - 1 if index and cards[index-1].get("content", "").strip() == old_intro else index
        cards[start:index] = additions
    # Copy only the visual properties so the installed stop action stays intact.
    def stop_card(config):
        matches = [card for card in walk(config) if card.get("type") == "custom:button-card"
                   and card.get("entity") == "input_boolean.msb_show_force_close"
                   and card.get("name") == "Show Stop"]
        if len(matches) != 1:
            raise ValueError("Expected one Show Stop button on the admin dashboard.")
        return matches[0]

    live = stop_card(result)
    design = stop_card(source)
    live.pop("icon", None)
    for key in ("show_icon", "custom_fields", "styles"):
        live[key] = deepcopy(design[key])
    update_production(result, source)
    arrange_counts(result, source)
    return result


def update_production(config, source):
    def locate(dashboard):
        found = [(view["sections"], section, i)
                 for view in dashboard["views"] for section in view.get("sections", [])
                 for i, card in enumerate(section.get("cards", []))
                 if card.get("heading") == "Production Elements"]
        if len(found) != 1:
            raise ValueError("Expected one Production Elements heading.")
        return found[0]

    _, design, _ = locate(source)
    sections, section, index = locate(config)
    if section == design:
        return
    cards = section["cards"]
    # Move only the heading, description and five schedule buttons out of Show Control.
    old = cards[index:index + 3]
    expected = [row["entity"] for card in design["cards"][1:] for row in card["entities"]]
    if (len(old) != 3 or old[1].get("type") != "markdown" or old[2].get("type") != "grid"
            or [c.get("entity") for c in old[2].get("cards", [])] != expected):
        raise ValueError("Production Elements differs from the expected five schedule buttons.")
    position = sections.index(section)
    del cards[index:index + 3]
    if cards:
        sections.insert(position + 1, deepcopy(design))
    else:
        sections[position] = deepcopy(design)


def arrange_counts(config, source):
    view, = [v for v in config["views"] if v.get("path") == "counts"]
    design, = [v for v in source["views"] if v.get("path") == "counts"]
    view["max_columns"] = design["max_columns"]
    header = view.get("header", {}).get("card", {})
    if header.get("content", "").startswith("# Hello {{ user }}"):
        header["content"] = design["header"]["card"]["content"]
    sections = view["sections"]
    for section in sections:
        cards = section["cards"]
        headings = [card.get("heading") for card in cards]
        if "Car Counter Reset Section" in headings and "Gate Counter Reset Section" in headings:
            split = headings.index("Gate Counter Reset Section")
            sections.insert(sections.index(section) + 1, dict(type="grid", cards=cards[split:]))
            del cards[split:]
            break

    # Reorder existing sections, retaining local camera and control settings.
    ordered = []
    for layout in design["sections"]:
        heading = layout["cards"][0]["heading"]
        section, = [s for s in sections if any(c.get("heading") == heading for c in s["cards"])]
        if "column_span" in layout:
            section["column_span"] = layout["column_span"]
        if heading in ("Car Counter Reset Section", "Gate Counter Reset Section"):
            section["background"] = deepcopy(layout["background"])
            grid, = [c for c in section["cards"] if c.get("type") == "grid"
                     and any(child.get("type") == "custom:webrtc-camera" for child in c["cards"])]
            grid["columns"] = 1
            grid.setdefault("grid_options", {})["columns"] = "full"
        ordered.append(section)
    view["sections"] = ordered + [s for s in sections if s not in ordered]


def run():
    import websocket
    auth = login()
    address = HA.replace("http:", "ws:") + "/api/websocket"

    def connect():
        return closing(websocket.create_connection(address, timeout=30, suppress_origin=True))

    try:
        token = auth["access_token"]
        with connect() as ws:
            if json.loads(ws.recv()).get("type") != "auth_required":
                raise RuntimeError("Unexpected Home Assistant greeting.")
            ws.send(json.dumps(dict(type="auth", access_token=token)))
            if json.loads(ws.recv()).get("type") != "auth_ok":
                raise RuntimeError("Home Assistant authentication failed.")
            ws.send(json.dumps(dict(id=1, type="lovelace/dashboards/list")))
            reply = json.loads(ws.recv())
            if not reply.get("success"):
                raise RuntimeError("Could not list dashboards.")
            paths = [d["url_path"] for d in reply["result"] if d.get("mode") == "storage"
                     and "admin" in (str(d.get("title", "")) + str(d.get("url_path", ""))).lower()]
        for path in dict.fromkeys([None, *paths]):
            with connect() as ws:
                install(ws, token, patch, path)
    finally:
        post("/auth/token", dict(action="revoke", token=auth["refresh_token"]))


if __name__ == "__main__":
    run()
