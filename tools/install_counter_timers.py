"""Protect the four counter timer helpers on the existing Counts dashboards."""
from copy import deepcopy

from install_dashboard_module import authorize, install_module


MODULE = "msb-counter-timers.js"
CARD = "custom:msb-counter-timers"
TIMERS = {
    "car": {"input_number.enter_cardetectms", "input_number.enter_stuck_timeout_s"},
    "gate": {"input_number.exit_cardetectms", "input_number.gate_stuck_timeout_s"},
}
ALL = set.union(*TIMERS.values())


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
    authorize(run)
