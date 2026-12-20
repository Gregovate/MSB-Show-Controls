"""Install the tracked audit-card wording change on the live default Overview."""
import base64
import hashlib
import json
import secrets
import time
import webbrowser
from copy import deepcopy
from datetime import datetime
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlencode, urlsplit
from urllib.request import Request, urlopen


HA = "http://192.168.3.20:8123"
WARNING = "{% if fresh and net is not none and net != raw | int %} · **differs from Gate**{% endif %}"


def post(path, fields):
    data = urlencode(fields).encode()
    with urlopen(Request(HA + path, data=data), timeout=20) as response:
        return response.read()


def login(*, include_client=False):
    state = secrets.token_urlsafe(32)
    verifier = secrets.token_urlsafe(48)
    challenge = base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).decode().rstrip("=")
    code = None

    class Callback(BaseHTTPRequestHandler):
        def log_message(self, *args):
            pass  # The callback URL contains a single-use authorization code.

        def do_GET(self):
            nonlocal code
            url = urlsplit(self.path)
            args = parse_qs(url.query)
            if url.path != "/callback" or args.get("state") != [state] or not args.get("code"):
                self.send_error(400)
                return
            code = args["code"][0]
            self.send_response(200)
            self.end_headers()
            self.wfile.write(b"Authorized. Return to PowerShell for the installation result.")

    with HTTPServer(("127.0.0.1", 0), Callback) as server:
        client = f"http://127.0.0.1:{server.server_port}/"
        fields = dict(client_id=client, redirect_uri=client + "callback", state=state,
                      code_challenge=challenge, code_challenge_method="S256", response_type="code")
        print("Opening Home Assistant in your browser for authorization.", flush=True)
        webbrowser.open(HA + "/auth/authorize?" + urlencode(fields))
        server.timeout = 1
        deadline = time.monotonic() + 180
        while code is None and time.monotonic() < deadline:
            server.handle_request()
    if code is None:
        raise RuntimeError("Home Assistant browser authorization timed out.")
    credentials = json.loads(post("/auth/token", dict(grant_type="authorization_code", code=code,
                                               client_id=client, code_verifier=verifier)))
    # A session lasting several hours must refresh with the original client ID.
    if include_client:
        credentials['client_id'] = client
    return credentials


def update(config):
    result = deepcopy(config)
    views = [v for v in result["views"] if v.get("path") == "car-count-audit"]
    if len(views) != 1:
        raise ValueError("Expected one existing Car Count Audit view in Overview.")
    cards = [c for s in views[0].get("sections", []) for c in s.get("cards", [])
             if c.get("type") == "markdown" and "Kiosk entries" in c.get("content", "")
             and "Gate sample" in c["content"]]
    if len(cards) != 1:
        raise ValueError("Could not identify the existing Gate balance card.")
    card = cards[0]
    if "differs from Gate" in card["content"] and card["content"].count(WARNING) != 1:
        raise ValueError("Live warning differs from the tracked template. No update applied.")
    card["content"] = card["content"].replace(WARNING, "")
    return result


def install(ws, token, update_dashboard=update, url_path=None):
    if json.loads(ws.recv())["type"] != "auth_required":
        raise RuntimeError("Unexpected Home Assistant greeting.")
    ws.send(json.dumps(dict(type="auth", access_token=token)))
    if json.loads(ws.recv())["type"] != "auth_ok":
        raise RuntimeError("Home Assistant authentication failed.")
    sequence = 0

    def call(command, **args):
        nonlocal sequence
        sequence += 1
        ws.send(json.dumps(dict(id=sequence, type=command, **args)))
        reply = json.loads(ws.recv())
        if reply.get("id") != sequence or not reply.get("success"):
            raise RuntimeError(f"{command} failed: {reply.get('error')}")
        return reply.get("result")

    route = {"url_path": url_path} if url_path else {}
    before = call("lovelace/config", **route)
    after = update_dashboard(before)
    if after == before:
        print("Already current.")
        return
    backup = Path.home() / datetime.now().strftime(f"{url_path or 'Overview'}-before-audit-update-%Y%m%d-%H%M%S-%f.json")
    backup.write_text(json.dumps(before, indent=2), encoding="utf-8")
    print(f"Backup: {backup}")
    if call("lovelace/config", **route) != before:
        raise RuntimeError("Overview changed during installation. Run again.")
    call("lovelace/config/save", config=after, **route)
    if call("lovelace/config", **route) != after:
        raise RuntimeError("Dashboard readback differs. Review the backup.")
    print(f"Verified dashboard: {url_path or 'Overview'}")


if __name__ == "__main__":
    import websocket
    credentials = login()
    try:
        ws = websocket.create_connection(HA.replace("http:", "ws:") + "/api/websocket",
                                         timeout=20, suppress_origin=True)
        try:
            install(ws, credentials["access_token"])
        finally:
            ws.close()
    finally:
        post("/auth/token", dict(action="revoke", token=credentials["refresh_token"]))
