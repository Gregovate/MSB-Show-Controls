"""Protect the four counter timer helpers on the existing Counts dashboards."""
from copy import deepcopy
import ctypes
import os

from install_dashboard_module import DEFAULT_SHARE, authorize, install_module


MODULE = "msb-counter-timers.js"
CARD = "custom:msb-counter-timers"
TIMERS = {
    "car": {"input_number.enter_cardetectms", "input_number.enter_stuck_timeout_s"},
    "gate": {"input_number.exit_cardetectms", "input_number.gate_stuck_timeout_s"},
}
ALL = set.union(*TIMERS.values())


def prompt_for_share(share):
    """Let Windows handle the Samba login without passing any secrets to Python."""
    class NetResource(ctypes.Structure):
        _fields_ = [
            ("scope", ctypes.c_uint32), ("type", ctypes.c_uint32),
            ("display_type", ctypes.c_uint32), ("usage", ctypes.c_uint32),
            ("local", ctypes.c_wchar_p), ("remote", ctypes.c_wchar_p),
            ("comment", ctypes.c_wchar_p), ("provider", ctypes.c_wchar_p),
        ]

    # A temporary connection to the share root. No drive letter, password
    # arguments, credential saving or disconnection of existing park shares.
    disk = 1
    temporary, interactive, prompt = 0x04, 0x08, 0x10
    resource = NetResource(type=disk, remote=str(share))
    connect = ctypes.WinDLL("mpr.dll", winmode=0x800).WNetAddConnection2W  # System32
    connect.argtypes = [ctypes.POINTER(NetResource), ctypes.c_wchar_p, ctypes.c_wchar_p, ctypes.c_uint32]
    connect.restype = ctypes.c_uint32
    error = connect(ctypes.byref(resource), None, None, temporary | interactive | prompt)
    if error:
        raise ctypes.WinError(error)


def check_share(share):
    # A browser sign-in cannot grant the Windows account access to /config/www.
    # stat() preserves WinError 1326 even on Python versions where exists() hides it.
    folder = share / "www"
    try:
        folder.stat()
    except OSError as error:
        if getattr(error, "winerror", None) not in (5, 86, 1326):
            raise
        print(f"Windows needs access to {share}. Use the park Samba share username and password "
              "in the Windows prompt. Home Assistant browser sign-in follows.", flush=True)
        prompt_for_share(share)
        folder.stat()


def main():
    if os.name == "nt":
        try:
            check_share(DEFAULT_SHARE)
        except OSError as error:
            code = getattr(error, "winerror", None)
            if code == 1223:
                raise SystemExit("STOP: Windows share sign-in cancelled. No dashboard changes.") from None
            if code == 1219:
                raise SystemExit("STOP: Windows is using a different account for the HA server. "
                                 "Use a PC already connected to the config share. No connections removed.") from None
            raise SystemExit(f"STOP: {error}. Open {DEFAULT_SHARE / 'www'} in File Explorer and "
                             "check access with the park Samba account before retrying.") from None
    authorize(run)


def timer_cards(node):
    """Find only direct helper controls and previously installed timer cards."""
    if isinstance(node, list):
        for child in node:
            yield from timer_cards(child)
    elif isinstance(node, dict):
        if node.get("type") == CARD:
            yield node, node.get("counter")
            return
        if node.get("type") == "entities":
            rows = node.get("entities", [])
            ids = [row.get("entity") if isinstance(row, dict) else row for row in rows]
            if any(isinstance(entity, str) and entity in ALL for entity in ids):
                # Do not discard another control or merge rows across counters.
                role = next((role_id for role_id, pair in TIMERS.items()
                             if len(ids) == len(pair) and all(entity in ids for entity in pair)), None)
                yield node, role
                return
        if isinstance(node.get("entity"), str) and node["entity"] in ALL:
            yield node, None
        for child in node.values():
            yield from timer_cards(child)


def matches(dashboard):
    return any(view.get("path") == "counts" and any(timer_cards(view))
               for view in dashboard.get("views", []))


def patch(dashboard):
    result = deepcopy(dashboard)
    views = [v for v in result.get("views", []) if v.get("path") == "counts"]
    if len(views) != 1:
        raise ValueError("Expected one Counts view.")
    targets = list(timer_cards(views[0]))
    if len(targets) != 2 or {role for _, role in targets} != set(TIMERS):
        raise ValueError("Expected one separate pair of Car timers and one pair of Gate timers on Counts.")
    for card, role in targets:
        if card["type"] == CARD:
            continue
        # Retain layout, visibility and styling. Replace only the editable rows.
        for key in ("title", "entities", "show_header_toggle"):
            card.pop(key, None)
        card.update(type=CARD, counter=role)
    return result


def run(token, share):
    install_module(token, share, MODULE, matches, patch)
    print("Refresh Show Administration > Counts. Check both locked timer cards.")


if __name__ == "__main__":
    main()
