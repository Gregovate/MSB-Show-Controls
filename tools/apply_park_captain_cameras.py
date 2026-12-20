"""Copy the live Kiosk camera view to tab 2 of Park Captain. Run from PowerShell."""
import argparse
import copy
import getpass
import itertools
import json
import os
from datetime import datetime
from pathlib import Path
from urllib.parse import urlsplit


def update_view(kiosk, captain):
    source = kiosk["views"][1]
    # GAL 2026-12-18 | Never propagate the old trailer grid or unreviewed feeds.
    from install_traffic_views import roster, templates
    if roster(kiosk) != templates() or len(source.get("sections", [])) != 1:
        raise ValueError("Run Install-TrafficViews.ps1 to check both tablet views first.")
    sections = source.get("sections", [])
    cards = [card for section in sections for card in section.get("cards", [])]
    cameras = [item for card in cards for item in card.get("cards", [])
               if item.get("type") == "custom:webrtc-camera"]
    if (source.get("title") != "Cameras" or source.get("path") != "cameras"
            or not any(c.get("heading") == "Live Traffic Cameras" for c in cards)
            or not cameras):
        raise ValueError("Kiosk tab 2 did not match the Live Traffic Cameras view.")
    result = copy.deepcopy(captain)
    views = result["views"]
    if len(views) < 2 or views[1].get("path") not in ("signs", "cameras"):
        raise ValueError("Expected Signs or Cameras on Park Captain tab 2.")
    if any(v.get("path") == "cameras" for i, v in enumerate(views) if i != 1):
        raise ValueError("Park Captain has no first tab or another tab already uses /cameras.")
    views[1:2] = [copy.deepcopy(source)]
    return result, len(cameras)


def main():
    import websocket  # pip install websocket-client
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--url", default="http://192.168.3.20:8123")
    args = parser.parse_args()
    url = urlsplit(args.url)
    if url.scheme not in ("https", "http") or not url.netloc:
        parser.error("Supply the Home Assistant HTTP or HTTPS address.")
    token = os.environ.get("HA_TOKEN") or getpass.getpass("Home Assistant long-lived access token: ")
    scheme = "wss" if url.scheme == "https" else "ws"
    ws = websocket.create_connection(f"{scheme}://{url.netloc}{url.path.rstrip('/')}/api/websocket",
                                     timeout=20, suppress_origin=True)
    ids = itertools.count(1)

    def call(command, **fields):
        index = next(ids)
        ws.send(json.dumps(dict(id=index, type=command, **fields)))
        reply = json.loads(ws.recv())
        if reply.get("id") != index or not reply.get("success"):
            raise RuntimeError(f"{command}: {reply.get('error', 'unexpected response')}")
        return reply.get("result")

    try:
        if json.loads(ws.recv()).get("type") != "auth_required":
            raise RuntimeError("Unexpected Home Assistant greeting.")
        ws.send(json.dumps(dict(type="auth", access_token=token)))
        if json.loads(ws.recv()).get("type") != "auth_ok":
            raise RuntimeError("Home Assistant rejected the token.")
        dashboards = call("lovelace/dashboards/list")
        targets = [d for d in dashboards if d.get("url_path") == "park-captain-dashboard"]
        if len(targets) != 1 or targets[0].get("mode") != "storage":
            raise ValueError("Expected one storage-mode dashboard titled Park Captain Dashboard.")
        target = targets[0]["url_path"]
        if target == "kiosk-dashboard":
            raise ValueError("Source and destination must be different.")
        kiosk = call("lovelace/config", url_path="kiosk-dashboard")
        before = call("lovelace/config", url_path=target)
        after, count = update_view(kiosk, before)
        if after == before:
            print(f"PASS: Park Captain tab 2 already matches all {count} kiosk cameras.")
            return
        backup = Path.home() / datetime.now().strftime("Park-Captain-before-cameras-%Y%m%d-%H%M%S-%f.json")
        backup.write_text(json.dumps(before, indent=2), encoding="utf-8")
        print(f"Original Park Captain dashboard saved to {backup}")
        if call("lovelace/config", url_path=target) != before:
            raise RuntimeError("Park Captain changed while preparing the update. Run again.")
        call("lovelace/config/save", url_path=target, config=after)
        if call("lovelace/config", url_path=target) != after:
            raise RuntimeError(f"Dashboard readback differs. Review backup: {backup}")
        print(f"PASS: Park Captain tab 2 matches {count} kiosk cameras; all other views verified.")
    finally:
        ws.close()


if __name__ == "__main__":
    main()
