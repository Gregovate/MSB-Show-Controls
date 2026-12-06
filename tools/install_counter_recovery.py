"""Install the Counter SD recovery card on the park's Show Administration view."""
from contextlib import closing
from copy import deepcopy
from hashlib import sha256
import json
from pathlib import Path
import tempfile
from urllib.request import urlopen

from install_audit_warning import HA, install, login, post
from install_counter_alarms import DEFAULT_SHARE


MODULE = "msb-counter-recovery.js"
CARD = {"type": "custom:msb-counter-recovery"}
ROOT = Path(__file__).resolve().parents[1]


def health_group(dashboard):
    groups = [section["cards"] for view in dashboard.get("views", []) if view.get("path") == "counts"
              for section in view.get("sections", [])
              if any(card.get("heading") == "Device Health" for card in section.get("cards", []))]
    if len(groups) > 1:
        raise ValueError("More than one Device Health section on the Counts view.")
    return groups[0] if groups else None


def patch(dashboard):
    result = deepcopy(dashboard)
    cards = health_group(result)
    if cards is None:
        raise ValueError("Show Administration > Counts > Device Health was not found.")
    if not any(card.get("type") == CARD["type"] for card in cards):
        heading = next(i for i, card in enumerate(cards) if card.get("heading") == "Device Health")
        cards.insert(heading + 1, CARD.copy())
    return result


def publish_module(share, content):
    # Publish the complete file atomically so an open dashboard cannot read a partial update.
    target = share / "www" / MODULE
    if target.is_file() and target.read_bytes() == content:
        return
    with tempfile.NamedTemporaryFile(dir=target.parent, delete=False, suffix=".tmp") as stream:
        temp = Path(stream.name)
    try:
        temp.write_bytes(content)
        if temp.read_bytes() != content:
            raise OSError("Could not verify the recovery card copy on the HA share.")
        temp.replace(target)
    finally:
        temp.unlink(missing_ok=True)


def install_resource(call, url):
    def matching():
        return [r for r in call("lovelace/resources/list") if r["url"].split("?")[0] == url.split("?")[0]]

    items = matching()
    if len(items) > 1:
        raise ValueError("Multiple Lovelace resources already use the counter recovery module.")
    if not items:
        call("lovelace/resources/create", res_type="module", url=url)
    elif items[0]["url"] != url or items[0]["type"] != "module":
        call("lovelace/resources/update", resource_id=items[0]["id"], res_type="module", url=url)
    checked = matching()
    if len(checked) != 1 or checked[0]["url"] != url or checked[0]["type"] != "module":
        raise RuntimeError("Home Assistant did not confirm the recovery card resource.")


def run(token, share):
    import websocket
    def connect():
        return closing(websocket.create_connection(HA.replace("http:", "ws:") + "/api/websocket",
                                                   timeout=30, suppress_origin=True))

    with connect() as ws:
        if json.loads(ws.recv()).get("type") != "auth_required":
            raise RuntimeError("Unexpected Home Assistant greeting.")
        ws.send(json.dumps({"type": "auth", "access_token": token}))
        if json.loads(ws.recv()).get("type") != "auth_ok":
            raise RuntimeError("Home Assistant sign-in failed.")
        sequence = 0

        def call(command, **fields):
            nonlocal sequence
            sequence += 1
            ws.send(json.dumps(dict(id=sequence, type=command, **fields)))
            reply = json.loads(ws.recv())
            if reply.get("id") != sequence or not reply.get("success"):
                raise RuntimeError(f"{command} failed: {reply.get('error')}")
            return reply["result"]

        if not call("auth/current_user").get("is_admin"):
            raise ValueError("Sign in with the park Home Assistant administrator account.")
        named = [d["url_path"] for d in call("lovelace/dashboards/list") if d.get("mode") == "storage"
                 and "admin" in (d["url_path"] + str(d.get("title", ""))).lower()]
        paths = []
        for path in [*named, None]:
            route = {"url_path": path} if path else {}
            try:
                dashboard = call("lovelace/config", **route)
            except RuntimeError:
                if path is None and paths:
                    continue  # A dedicated administrator dashboard can exist without a stored Overview.
                raise
            if health_group(dashboard) is not None:
                paths.append(path)
        if not paths:
            raise ValueError("No Show Administration Counts view with Device Health found.")
        source = (ROOT / "ha/www" / MODULE).read_bytes()
        url = f"/local/{MODULE}?v={sha256(source).hexdigest()[:16]}"
        publish_module(share, source)
        with urlopen(HA + url, timeout=20) as reply:
            if reply.read() != source:
                raise RuntimeError("The card served by Home Assistant differs from the repository copy.")
        install_resource(call, url)

    for path in paths:
        with connect() as ws:
            install(ws, token, patch, path)
    print("Refresh Show Administration > Counts > Device Health. Open Counter SD recovery.")


if __name__ == "__main__":
    try:
        auth = login()
        try:
            run(auth["access_token"], DEFAULT_SHARE)
        finally:
            post("/auth/token", {"action": "revoke", "token": auth["refresh_token"]})
    except (OSError, RuntimeError, ValueError) as error:
        raise SystemExit(f"STOP: {error}") from None
