"""Read the workbook's published season figures in one Sheets request."""
from decimal import Decimal, ROUND_HALF_UP


def whole(value, label):
    # The unformatted Sheets API returns numbers, even for cells displaying commas.
    # Reject blanks, formula errors, booleans and negatives instead of treating them as 0.
    if type(value) not in (int, float) or value < 0 or not float(value).is_integer():
        raise ValueError(f"Missing or invalid {label}")
    return int(value)


def food_snapshot(blocks, season):
    history, reports, additional, calendar = [block.get("values", []) for block in blocks]
    if (not history or history[0] != ["Season", "Open / planned", "Food goal", "Food incl. non-park"]
            or not reports or reports[0] != ["Park food", "Food reports"]
            or not additional or additional[0][0:1] != ["Non-Park Food"]
            or calendar != [[season]]):
        raise ValueError("Food workbook headers or season do not match")

    matches = [i for i, row in enumerate(history[1:], 1) if row and row[0] == season]
    if len(matches) != 1:
        raise ValueError("Expected one current season in Season History")
    index = matches[0]
    if (len(history[index]) != 4 or index >= len(reports) or len(reports[index]) != 2
            or len(additional[0]) != 3):
        raise ValueError("Incomplete season food records")
    goal = whole(history[index][2], "food goal")
    combined = whole(history[index][3], "combined food weight")
    extra = whole(additional[0][2], "non-park food weight")
    count = whole(reports[index][1], "food report count")
    raw_park = reports[index][0]
    park = None if count == 0 and raw_park in ("", None) else whole(raw_park, "park food weight")
    if goal == 0 or (count == 0 and park not in (None, 0)) or combined != (park or 0) + extra:
        raise ValueError("Season food figures do not reconcile")
    percent = (Decimal(combined) * 100 / goal).quantize(Decimal("0.1"), rounding=ROUND_HALF_UP)
    return {"season": season, "park_lbs": park, "additional_lbs": extra, "total_lbs": combined,
            "goal_lbs": goal, "goal_percent": float(percent), "park_reports": count}


def cart_milestone(total_lbs, goal_lbs):
    """Highest ten-percent mark reached or within half a percentage point."""
    # Count in half-percentage-points. An alert at 9.5% is distinct from a
    # value just below 9.5% that happens to round up on the public sign.
    half_points = (200 * total_lbs) // goal_lbs
    return ((half_points + 1) // 20) * 10


def read_food(credentials, book, season):
    from .car_sheet import sheets_client

    client = sheets_client(credentials)
    client.set_timeout((5, 15))
    tab = f"'Park Data {season}'"
    ranges = ["'Season History'!A1:D", "'Season History'!K1:L",
              f"{tab}!R53:T53", f"{tab}!T57"]
    response = client.http_client.values_batch_get(
        book, ranges, params={"valueRenderOption": "UNFORMATTED_VALUE"}
    )
    return food_snapshot(response["valueRanges"], season)
