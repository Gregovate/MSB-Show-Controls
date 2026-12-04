"""Apply the reviewed card templates without replacing locally configured cameras."""
import argparse
import json
from contextlib import closing
from copy import deepcopy
from pathlib import Path
from urllib.request import Request, urlopen

import yaml
from install_audit_warning import HA, install, login, post

ROOT = Path(__file__).resolve().parents[1]


def walk(value):
    if isinstance(value, dict):
        yield value
        for child in value.values():
            yield from walk(child)
    elif isinstance(value, list):
        for child in value:
            yield from walk(child)


def audit_kind(card):
    body = card.get("content", "")
    if card.get("type") == "markdown":
        if "sensor.msb_gate_counter_exit_a_b_follow_ms" in body or "msb_gate_accepted_exit_timing" in body:
            return "timing"
        if ("Gate sample" in body and ("Kiosk entries" in body or "msb_in_park_cars_canonical" in body)):
            return "balance"
    return None


def patch_dashboard(config, overview=False):
    source = yaml.safe_load((ROOT / "ha/dashboard/overview.yaml").read_text(encoding="utf-8"))
    expected = {audit_kind(c): c["content"] for c in walk(source) if audit_kind(c)}
    result = deepcopy(config)
    if overview:
        view, = [v for v in result["views"] if v.get("path") == "car-count-audit"]
        # Keep the clock beside the balance without replacing the operator's camera cards.
        source_view, = [v for v in source["views"] if v.get("path") == "car-count-audit"]
        clock, = [c for c in walk(source_view) if c.get("type") == "clock"]
        section, = [s for s in view["sections"] if any(audit_kind(c) == "balance" for c in s["cards"])]
        cards = section["cards"]
        balance = next(c for c in cards if audit_kind(c) == "balance")
        source_balance = next(c for c in walk(source_view) if audit_kind(c) == "balance")
        balance.setdefault("grid_options", {}).update(source_balance["grid_options"])
        # Resize the previously installed audit clock in place.
        index = cards.index(balance)
        previous = cards[index - 1] if index else {}
        if previous.get("type") == "clock":
            previous.setdefault("grid_options", {}).update(clock["grid_options"])
        else:
            cards.insert(index, deepcopy(clock))
        for kind in ("timing", "balance"):
            card, = [c for c in walk(view) if audit_kind(c) == kind]
            card["content"] = expected[kind]
    for card in walk(result):
        if card.get("entity") == "sensor.msb_in_park_cars_canonical" and card.get("primary") == "Cars in park":
            old_label = "{{ ' · Calculated' if is_state('sensor.msb_occupancy_source','Calculated') else '' }}"
            if old_label in card.get("secondary", ""):
                card["secondary"] = card["secondary"].replace(old_label, "")
    return result


def patch_balance(config):
    # Use the operator's current dashboard and replace only the audit card text.
    source = yaml.safe_load((ROOT / "ha/dashboard/overview.yaml").read_text(encoding="utf-8"))
    result = deepcopy(config)
    def balance_card(dashboard):
        view, = [v for v in dashboard["views"] if v.get("path") == "car-count-audit"]
        card, = [c for c in walk(view) if audit_kind(c) == "balance"]
        return card
    balance_card(result)["content"] = balance_card(source)["content"]
    return result


def patch_badges(config):
    source = yaml.safe_load((ROOT / "ha/dashboard/overview.yaml").read_text(encoding="utf-8"))
    result = deepcopy(config)
    # Replace just the audit badge row so the park's camera settings survive.
    tracked_view, = (v for v in source["views"] if v.get("path") == "car-count-audit")
    live_view, = (v for v in result["views"] if v.get("path") == "car-count-audit")
    live_view["badges"] = tracked_view["badges"]
    return result


def run(templates_only=False, balance_only=False, badges_only=False):
    import websocket
    auth = login()
    try:
        token = auth["access_token"]
        if balance_only or badges_only:
            address = HA.replace("http:", "ws:") + "/api/websocket"
            with closing(websocket.create_connection(address, timeout=30, suppress_origin=True)) as ws:
                install(ws, token, patch_badges if badges_only else patch_balance)
            return
        request = Request(HA + "/api/config/core/check_config", data=b"{}",
                          headers={"Authorization": "Bearer " + token, "Content-Type": "application/json"})
        with urlopen(request, timeout=90) as reply:
            check = json.load(reply)
        if check.get("result") != "valid":
            raise RuntimeError(f"Home Assistant config check failed: {check}")
        if templates_only:
            reload_request = Request(HA + "/api/services/template/reload", data=b"{}",
                                     headers={"Authorization": "Bearer " + token, "Content-Type": "application/json"})
            with urlopen(reload_request, timeout=90) as reply:
                reply.read()
            return
        # Discover actual storage dashboard URLs so kiosk and captain tablet names can differ.
        address = HA.replace("http:", "ws:") + "/api/websocket"
        with closing(websocket.create_connection(address, timeout=30, suppress_origin=True)) as ws:
            if json.loads(ws.recv()).get("type") != "auth_required":
                raise RuntimeError("Unexpected websocket greeting")
            ws.send(json.dumps(dict(type="auth", access_token=token)))
            if json.loads(ws.recv()).get("type") != "auth_ok":
                raise RuntimeError("Login failed")
            ws.send(json.dumps(dict(id=1, type="lovelace/dashboards/list")))
            reply = json.loads(ws.recv())
            if not reply.get("success"):
                raise RuntimeError("Could not list dashboards")
            paths = [d["url_path"] for d in reply["result"] if d.get("mode") == "storage" and any(word in (d.get("url_path", "") + " " + str(d.get("title", ""))).lower() for word in ("kiosk", "captain", "volunteer")) and d.get("url_path")]
        for path in dict.fromkeys([None, *paths]):
            with closing(websocket.create_connection(address, timeout=30, suppress_origin=True)) as ws:
                install(ws, token, lambda cfg: patch_dashboard(cfg, overview=path is None), path)
    finally:
        post("/auth/token", dict(action="revoke", token=auth["refresh_token"]))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    options = parser.add_mutually_exclusive_group()
    options.add_argument("--templates-only", action="store_true")
    options.add_argument("--balance-only", action="store_true")
    options.add_argument("--badges-only", action="store_true")
    run(**vars(parser.parse_args()))
