"""GAL 2026-12-18 | Deploy the camera audit via park HA ingress, no new listener."""
import json
import re
import sys
from datetime import datetime
from pathlib import Path
from urllib.request import HTTPRedirectHandler, Request, build_opener
from urllib.error import HTTPError
from install_audit_warning import HA, login, post

SOURCE = Path(__file__).resolve().parents[1] / "ha/node-red/camera-clock-audit/camera-clock-audit.json"


class NoRedirect(HTTPRedirectHandler):
    # The ingress cookie must never be sent to a redirect target.
    def redirect_request(self, *args):
        return None


def ingress(ws, token):
    def receive():
        return json.loads(ws.recv())

    def send(**msg):
        ws.send(json.dumps(msg))
        return receive()

    if receive()["type"] != "auth_required" or send(type="auth", access_token=token)["type"] != "auth_ok":
        raise RuntimeError("Park HA login failed.")

    def api(index, endpoint, method="get"):
        reply = send(id=index, type="supervisor/api", endpoint=endpoint, method=method)
        if not reply.get("success") or reply.get("id") != index:
            raise RuntimeError("HA Supervisor request failed. Check the park administrator login.")
        return reply["result"]

    apps = [a for a in api(1, "/addons")["addons"] if a["slug"].endswith("_nodered")]
    if len(apps) != 1:
        raise RuntimeError("Expected one running Node-RED app on park HA.")
    app = api(2, "/addons/" + apps[0]["slug"] + "/info")
    if app.get("state") != "started":
        raise RuntimeError("Park Node-RED is not running.")
    path = app.get("ingress_url") or ""
    if not re.fullmatch(r"/api/hassio_ingress/[A-Za-z0-9_-]+/?", path):
        raise RuntimeError("No standard Node-RED ingress URL found.")
    return HA + path.rstrip("/"), api(3, "/ingress/session", "post")["session"]


def transport(base, session):
    opener = build_opener(NoRedirect())

    def request(body=None):
        headers = {"Accept": "application/json", "Node-RED-API-Version": "v2",
                   "Cookie": "ingress_session=" + session}
        data = None
        if body is not None:
            headers.update({"Content-Type": "application/json", "Node-RED-Deployment-Type": "flows"})
            data = json.dumps(body).encode()
        try:
            with opener.open(Request(base + "/flows", data=data, headers=headers), timeout=45) as resp:
                return json.load(resp)
        except HTTPError as err:
            if err.code == 409:
                raise RuntimeError("Flow revision changed. Refresh and rerun.") from None
            raise RuntimeError(f"Node-RED ingress returned HTTP {err.code}.") from None
    return request


def install(request, preview=False, home=None):
    # Revision checking protects changes made between backup and deploy.
    snap = request()
    if not isinstance(snap, dict) or not snap.get("rev") or not isinstance(snap.get("flows"), list):
        raise RuntimeError("Expected the revisioned Node-RED v2 API.")
    live = snap["flows"]
    target = json.loads(SOURCE.read_text(encoding="utf-8"))
    tab = target[0]
    servers = [n["id"] for n in live if n["type"] == "server" and n.get("addon") is True]
    if len(servers) != 1:
        raise RuntimeError("Cannot select a unique existing HA add-on server. No changes made.")
    for node in target:
        if node["type"] == "ha-api":
            node["server"] = servers[0]
    ids = {n["id"] for n in target}
    if len(ids) != len(target) or tab["type"] != "tab":
        raise RuntimeError("Invalid audit source.")
    existing = [n for n in live if n["id"] in ids or n.get("z") == tab["id"]
                or (n["type"] == "tab" and n.get("label") == tab["label"])]
    keyed = lambda nodes: {n["id"]: n for n in nodes}
    if existing:
        if keyed(existing) == keyed(target):
            print("Already installed and verified.")
            return
        raise RuntimeError("Audit tab already exists with differences or IDs overlap. Nothing overwritten.")
    print(f"Plan: add {tab['label']} with {len(target)-1} nodes. Preserve {len(live)} existing objects.")
    if preview:
        print("Preview only. No deployment.")
        return
    # This file may contain private configuration. Keep it out of the checkout.
    folder = (home or Path.home()) / "MSB-Backups"
    folder.mkdir(exist_ok=True)
    backup = folder / datetime.now().strftime("Node-RED-before-clock-%Y%m%d-%H%M%S-%f.json")
    with backup.open("x", encoding="utf-8") as out:
        json.dump(snap, out, indent=2)
    print("Local flow backup:", backup, flush=True)
    expected = live + target
    request({"rev": snap["rev"], "flows": expected})
    if keyed(request()["flows"]) != keyed(expected):
        raise RuntimeError("Readback mismatch. Inspect live flows and backup before retrying.")
    print("Verified the audit tab and all previous flows. Refresh Node-RED and click Audit now.")


def main():
    import websocket
    creds = login()
    try:
        ws = websocket.create_connection(HA.replace("http:", "ws:").replace("https:", "wss:") +
                                         "/api/websocket", timeout=20, suppress_origin=True)
        try:
            base, session = ingress(ws, creds["access_token"])
        finally:
            ws.close()
        install(transport(base, session), preview="--preview" in sys.argv)
    finally:
        post("/auth/token", dict(action="revoke", token=creds["refresh_token"]))


if __name__ == "__main__":
    try:
        main()
    except RuntimeError as exc:
        sys.exit(str(exc))
    except Exception as exc:
        # Avoid printing auth and ingress URLs or cookies.
        sys.exit(f"{type(exc).__name__}: check park HA, browser authorization and Node-RED. Verify live status before retrying.")
