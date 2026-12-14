"""Install the Counter SD recovery card on the park's Show Administration view."""
from copy import deepcopy

from install_dashboard_module import authorize, install_module, install_resource


MODULE = "msb-counter-recovery.js"
CARD = {"type": "custom:msb-counter-recovery"}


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


def run(token, share):
    install_module(token, share, MODULE, lambda dashboard: health_group(dashboard) is not None, patch)
    print("Refresh Show Administration > Counts > Device Health. Open Counter SD recovery.")


if __name__ == "__main__":
    authorize(run)
