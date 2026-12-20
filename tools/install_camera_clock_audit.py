"""GAL 2026-12-18 | Deploy the camera audit via park HA ingress, no new listener."""
import hashlib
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
        if node["type"] in ("ha-api", "server-state-changed"):
            node["server"] = servers[0]
    ids = {n["id"] for n in target}
    if len(ids) != len(target) or tab["type"] != "tab":
        raise RuntimeError("Invalid audit source.")
    # GAL 2026-12-18 | A manual import may regenerate IDs or omit server links.
    # Patch only the two known registry readers. Never rewire an unrelated server.
    tabs = [n for n in live if n["type"] == "tab" and n.get("label") == tab["label"]]
    keyed = lambda nodes: {n["id"]: n for n in nodes}
    if tabs:
        if len(tabs) != 1:
            raise RuntimeError("Duplicate camera audit tabs. No changes made.")
        scoped = [n for n in live if n.get("z") == tabs[0]["id"]]
        changes = {}
        for spec in (n for n in target if n["type"] == "ha-api" and n["protocol"] == "websocket"):
            matches = [n for n in scoped if n.get("name") == spec["name"] and n["type"] == "ha-api"]
            if len(matches) != 1:
                raise RuntimeError("Cannot identify both registry readers. No changes made.")
            reader = matches[0]
            if reader.get("protocol") != "websocket" or reader.get("dataType") != "json" or (
                    json.loads(reader.get("data") or "{}") != json.loads(spec["data"])):
                raise RuntimeError("Registry request differs. No changes made.")
            binding = reader.get("server")
            if binding == servers[0]:
                print(reader["name"] + ": linked to existing HA add-on server.")
            elif not binding or binding not in keyed(live):
                print(reader["name"] + ": missing server link. Will repair.")
                changes[reader["id"]] = dict(reader, server=servers[0])
            else:
                raise RuntimeError("A different server is selected. Nothing overwritten.")
        # GAL 3.1.0 | Upgrade only the released inventory code, preserving
        # local positioning, wiring, server links and unrelated production flows.
        spec = next(n for n in target if n.get("name") == "Group camera streams")
        group = [n for n in scoped if n["type"] == "function" and n.get("name") == spec["name"]]
        if len(group) != 1:
            raise RuntimeError("Cannot uniquely identify inventory function.")
        current = group[0]
        code = current.get("func", "").replace("\r\n", "\n")
        if code != spec["func"]:
            if hashlib.sha256(code.encode()).hexdigest() != "f59c91d3b889c60eab97e2c43ff375c70e2464552c71ef2c8d125e29c8d6f3c8":
                raise RuntimeError("Local inventory edits detected. Nothing overwritten.")
            changes[current["id"]] = dict(current, func=spec["func"])
        # GAL | Validate the actual report path. The Node-RED editor can move
        # nodes, add defaults and regenerate IDs without changing the report.
        if len(keyed(live)) != len(live):
            raise RuntimeError("Duplicate live Node-RED IDs. No changes made.")
        report = next(n for n in target if n.get("name") == "Build report")
        publisher = next(n for n in target if n.get("protocol") == "http")
        publisher = dict(publisher, z=tabs[0]["id"])
        reports = [n for n in scoped if n["type"] == "function" and
                   (n["id"] == report["id"] or n.get("name") == report["name"])]
        if len(reports) != 1:
            raise RuntimeError("Cannot uniquely identify Build report on the audit tab.")
        old = reports[0]
        code = old.get("func", "").replace("\r\n", "\n")
        previous = hashlib.sha256(code.encode()).hexdigest() == "17beada4065f44a387a03ca5ecb4cd6a5bb0192e2a6211879f36b77b1364345d"
        upgrading = not previous and code != report["func"]
        if previous:
            changes[old["id"]] = dict(old, func=report["func"])
        if upgrading and hashlib.sha256(code.encode()).hexdigest() != (
                "1ce19265942240479bb9e33a68e61152110bd373b92caee969ecabda5f560232"):
            raise RuntimeError("Build report: unrecognized function code. Preserved local edits.")
        wires = old.get("wires", [])
        count = 2 if upgrading else 3
        if len(wires) != count or str(old.get("outputs")) != str(count):
            raise RuntimeError(f"Build report: expected {count} outputs for this version.")
        for index, kind in enumerate(("file", "debug")):
            if not any(keyed(scoped).get(dest, {}).get("type") == kind for dest in wires[index]):
                raise RuntimeError(f"Build report output {index+1}: expected a local {kind} node.")

        # Preserve both existing output lists, including any extra debug taps.
        additions = []
        pid = publisher["id"]
        if upgrading:
            if pid in keyed(live):
                raise RuntimeError(f"Publish clock health: ID {pid} already in use. Nothing overwritten.")
            if any(n.get("path") == publisher["path"] or n.get("name") == publisher["name"]
                   for n in scoped):
                raise RuntimeError("Publish clock health already exists beside a two-output report.")
            changes[old["id"]] = dict(old, func=report["func"], outputs=3, wires=wires + [[pid]])
            additions.append(publisher)
        else:
            if not wires[2] or wires[2][0] not in keyed(scoped):
                raise RuntimeError("Build report output 3: expected a publisher on this tab.")
            current_pub = keyed(scoped)[wires[2][0]]
            fields = ("type", "name", "protocol", "method", "server", "path", "dataType", "data")
            conflicts = [k for k in fields if current_pub.get(k) != publisher.get(k)]
            if conflicts:
                raise RuntimeError("Publish clock health differs in " + ", ".join(conflicts) +
                                   ". Preserved local configuration.")
        # GAL | Attach the helper to the existing reader and publisher, even
        # when import regenerated their IDs. Leave the manual inject in place.
        if not upgrading:
            pid = current_pub["id"]
        devices, = [n for n in scoped if n.get("name") == "HA devices" and n["type"] == "ha-api"]
        listener, guard = [dict(n, z=tabs[0]["id"]) for n in target[-2:]]
        guard["wires"] = [[devices["id"]], [pid]]
        for spec in (listener, guard):
            existing = keyed(live).get(spec["id"])
            if existing is None:
                if any(n.get("name") == spec["name"] for n in scoped):
                    raise RuntimeError(spec["name"] + " already exists with another ID.")
                additions.append(spec)
            else:
                mismatches = [k for k in spec if k not in ("x", "y", "name")
                              and existing.get(k) != spec[k]]
                if mismatches:
                    raise RuntimeError(spec["name"] + " conflict: " + ", ".join(mismatches))
        if not upgrading and wires[2] not in ([pid], [pid, guard["id"]]):
            raise RuntimeError("Unexpected connections on report output 3. Preserved local wiring.")
        if upgrading or wires[2] == [pid]:
            changes[old["id"]] = dict(changes.get(old["id"], old),
                                      wires=wires[:2] + [[pid, guard["id"]]])
        # GAL | Insert the read-only counter stage only on the camera completion wire.
        upstream = [n for n in scoped if n.get("name") == "Next HA device" and n["type"] == "function"]
        if len(upstream) != 1 or len(upstream[0].get("wires", [])) != 2:
            raise RuntimeError("Cannot identify the camera completion path.")
        source = upstream[0]
        sample, get = [dict(n, z=tabs[0]["id"]) for n in target[-5:-3]]
        sample["wires"] = [[get["id"]], [old["id"]]]
        outputs = source["wires"][1]
        if outputs == [old["id"]]:
            if any(n["id"] in keyed(live) or any(x.get("name") == n["name"] for x in scoped)
                   for n in (sample, get)):
                raise RuntimeError("Counter measurement nodes conflict with existing nodes.")
            changes[source["id"]] = dict(source, wires=[source["wires"][0], [sample["id"]]])
            additions.extend([sample, get])
        elif outputs == [sample["id"]]:
            for spec in (sample, get):
                current = keyed(scoped).get(spec["id"], {})
                if any(current.get(k) != v for k, v in spec.items() if k not in ("x", "y", "name")):
                    raise RuntimeError(spec["name"] + " differs. Preserved local edits.")
        else:
            raise RuntimeError("Unexpected camera completion wiring. Nothing overwritten.")
        if tabs[0].get("info") in [tab["info"].replace("v3.2.0", v).replace("all API", "both API")
                                   for v in ("v3.0.0", "v3.1.0")]:
            changes[tabs[0]["id"]] = dict(tabs[0], info=tab["info"])
        expected = [changes.get(n["id"], n) for n in live] + additions
        if not changes and not additions:
            print("Clock publisher and audit server links already verified.")
            return
        print(f"Plan: update {len(changes)} audit objects and add {len(additions)}.")
    else:
        if any(n["id"] in ids or n.get("z") == tab["id"] for n in live):
            raise RuntimeError("Audit IDs overlap existing flows. Nothing overwritten.")
        expected = live + target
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
    request({"rev": snap["rev"], "flows": expected})
    if keyed(request()["flows"]) != keyed(expected):
        raise RuntimeError("Readback mismatch. Inspect live flows and backup before retrying.")
    print("Verified deployed configuration and server links. Refresh Node-RED and check editor validation.")


def overview(call, preview=False, home=None):
    """GAL | Append one view to live Overview. Never upload the tracked dashboard wholesale."""
    import yaml
    source = SOURCE.parents[2] / "dashboard/overview.yaml"
    view, = [v for v in yaml.safe_load(source.read_text(encoding="utf-8"))["views"]
             if v.get("path") == "clock-health"]
    def read():
        return call("lovelace/config", force=True)
    before = read()
    matches = [v for v in before["views"] if v.get("path") == view["path"]
               or v.get("title") == view["title"]]
    if matches == [view]:
        print("Overview Clock Health already verified.")
        return
    # GAL | Only upgrade the known released views. Preserve operator edits.
    if matches and (len(matches) != 1 or hashlib.sha256(
            json.dumps(matches[0], sort_keys=True).encode()).hexdigest() not in {
            "b59c4ac90c537012b33751ba4167f7b73ad1ffb75495bfc44dbb38d96d9846de",
            "ddd08b98a13b74a94f45c564b81d1776bcf04fe1eb0506a2ad811a6e59eed9b4",
            "e862accb29612418329bbf48132d223c37a057e836a899b2ff5abeee535e0bf5",
            "6fd058e6b457ca56e90942199e93edd213a5d902d11f448a43488ab0e3ee8a4a",
            "a9db2ee5eab97822aa22aed0faf02806c835a7a9e72a522f9bbad5434c68360b",
            "0f8093d9287bc043f93bd842336a9d943d335e3a4b4c24e524ace4214e7b598e"}):
        raise RuntimeError("Existing Clock Health view differs. Preserved local changes.")
    print("Plan: upgrade Clock Health." if matches else "Plan: append Clock Health to Overview.")
    if preview:
        return
    folder = (home or Path.home()) / "MSB-Backups"
    folder.mkdir(exist_ok=True)
    backup = folder / datetime.now().strftime("Overview-before-clock-%Y%m%d-%H%M%S-%f.json")
    with backup.open("x", encoding="utf-8") as out:
        json.dump(before, out, indent=2)
    print("Overview backup:", backup)
    views = list(before["views"])
    if matches:
        views[views.index(matches[0])] = view
    else:
        views.append(view)
    after = dict(before, views=views)
    if read() != before:
        raise RuntimeError("Overview changed during installation. Stopped before saving.")
    call("lovelace/config/save", config=after)
    if read() != after:
        raise RuntimeError("Overview readback mismatch. Inspect backup.")
    print("Verified Clock Health and all existing Overview views.")


def ensure_button(call, preview):
    """Create a storage helper once. Never press it during installation."""
    name = "MSB Check Camera Clocks"
    key = "msb_check_camera_clocks"
    def present():
        return any(b["id"] == key for b in call("input_button/list"))
    if present():
        return
    if any(e["entity_id"] == "input_button." + key for e in call("get_states")):
        raise RuntimeError("Button entity already exists outside the helper list.")
    print("Plan: create Check camera clocks helper.")
    if not preview:
        result = call("input_button/create", name=name, icon="mdi:clock-check-outline")
        if result.get("id") != key or not present():
            raise RuntimeError("Unexpected button ID. Check Helpers before retrying.")


def main():
    import websocket
    creds = login()
    try:
        ws = websocket.create_connection(HA.replace("http:", "ws:").replace("https:", "wss:") +
                                         "/api/websocket", timeout=20, suppress_origin=True)
        try:
            # GAL | A layout-only update needs no Node-RED access or helper changes.
            if "--view-only" in sys.argv:
                from install_camera_comparison import connect
                overview(connect(ws, creds["access_token"]), "--preview" in sys.argv)
                return
            base, session = ingress(ws, creds["access_token"])
        finally:
            ws.close()
        preview = "--preview" in sys.argv
        if "--clock-health" in sys.argv:
            from install_camera_comparison import connect
            with_dash = websocket.create_connection(HA.replace("http:", "ws:").replace("https:", "wss:") +
                                                     "/api/websocket", timeout=30, suppress_origin=True)
            try:
                call = connect(with_dash, creds["access_token"])
                overview(call, True)
                ensure_button(call, preview)
                install(transport(base, session), preview=preview)
                if not preview:
                    overview(call)
            finally:
                with_dash.close()
        else:
            install(transport(base, session), preview=preview)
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
