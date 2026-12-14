"""Publish and verify a dashboard module, then patch the existing park dashboards."""
from contextlib import closing
from hashlib import sha256
import json
from pathlib import Path
import tempfile
from urllib.request import urlopen

from install_audit_warning import HA, install, login, post
from install_counter_alarms import DEFAULT_SHARE


ROOT = Path(__file__).resolve().parents[1]


def publish_module(share, content, module):
    # Publish the complete file atomically so an open dashboard cannot read a partial update.
    target = share / "www" / module
    if target.is_file() and target.read_bytes() == content:
        return
    with tempfile.NamedTemporaryFile(dir=target.parent, delete=False, suffix=".tmp") as stream:
        temp = Path(stream.name)
    try:
        temp.write_bytes(content)
        if temp.read_bytes() != content:
            raise OSError("Could not verify the dashboard card copy on the HA share.")
        temp.replace(target)
    finally:
        temp.unlink(missing_ok=True)


def install_resource(call, url):
    def matching():
        return [r for r in call("lovelace/resources/list") if r["url"].split("?")[0] == url.split("?")[0]]

    items = matching()
    if len(items) > 1:
        raise ValueError("Multiple Lovelace resources already use the same dashboard module.")
    if not items:
        call("lovelace/resources/create", res_type="module", url=url)
    elif items[0]["url"] != url or items[0]["type"] != "module":
        call("lovelace/resources/update", resource_id=items[0]["id"], res_type="module", url=url)
    checked = matching()
    if len(checked) != 1 or checked[0]["url"] != url or checked[0]["type"] != "module":
        raise RuntimeError("Home Assistant did not confirm the dashboard card resource.")


def install_module(token, share, module, matches, patch):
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
            if matches(dashboard):
                # Validate all layouts before publishing anything. The backup and
                # save step reads each live dashboard again and reapplies the patch.
                patch(dashboard)
                paths.append(path)
        if not paths:
            raise ValueError("No matching Show Administration or Overview dashboard found.")
        source = (ROOT / "ha/www" / module).read_bytes()
        url = f"/local/{module}?v={sha256(source).hexdigest()[:16]}"
        publish_module(share, source, module)
        with urlopen(HA + url, timeout=20) as reply:
            if reply.read() != source:
                raise RuntimeError("The card served by Home Assistant differs from the repository copy.")
        install_resource(call, url)

    for path in paths:
        with connect() as ws:
            install(ws, token, patch, path)


def authorize(run):
    try:
        auth = login()
        try:
            run(auth["access_token"], DEFAULT_SHARE)
        finally:
            post("/auth/token", {"action": "revoke", "token": auth["refresh_token"]})
    except (OSError, RuntimeError, ValueError) as error:
        raise SystemExit(f"STOP: {error}") from None
