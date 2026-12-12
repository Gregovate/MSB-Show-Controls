"""Offline HA Core acceptance. Run with homeassistant==2026.11.3 and gspread==6.2.1."""
import asyncio
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo
from shutil import copytree
import sys
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest.mock import patch

import yaml
from homeassistant import bootstrap, loader
from homeassistant.core import HomeAssistant, callback
from homeassistant.components.persistent_notification.helpers import async_register_callback
from homeassistant.helpers.storage import Store
from homeassistant.helpers.template import Template

ROOT = Path(__file__).resolve().parents[3]


async def check(*, saved=None, late_helper=False, startup_hour=8):
    with TemporaryDirectory() as tmp:
        copytree(ROOT / "ha/custom_components", Path(tmp, "custom_components"))
        sys.path.insert(0, tmp)
        from custom_components.msb_show_sheet import sensor

        def fake_read(path, book, season):
            assert book == sensor.BOOK
            return {"season": season, "park_lbs": 9500, "additional_lbs": 30, "total_lbs": 9530,
                    "goal_percent": 9.5, "goal_lbs": 100000, "park_reports": 2}

        hass = HomeAssistant(tmp)
        loader.async_setup(hass)
        hass.config.skip_pip = True
        eid = "sensor.msb_season_food_total"
        cfg = {"homeassistant": {"time_zone": "America/Chicago", "latitude": 43.75,
                                 "longitude": -87.72, "elevation": 190, "unit_system": "us_customary"},
               "msb_show_sheet": {}, **yaml.safe_load((ROOT / "ha/packages/show_food.yaml").read_text())}
        clock = datetime(2026, 12, 3, startup_hour, 30, tzinfo=ZoneInfo("America/Chicago"))
        if saved:
            # Simulate a restart after the old release emailed the group. A
            # corrected workbook now contains a different total for the same mark.
            day = sensor.reporting_day(clock).isoformat()
            record = {"book": sensor.BOOK, "day": day, "season": 2026,
                      "verified_at": "2026-12-02T21:30:00+00:00",
                      "snapshot": {**fake_read(None, sensor.BOOK, 2026), "park_lbs": 9490, "total_lbs": 9520},
                      **saved}
            await Store(hass, 1, "msb_show_sheet.food").async_save(record)
        with (patch.object(sensor, "read_food", side_effect=fake_read) as request,
              patch("ifaddr.get_adapters", return_value=[]),
              patch.object(sensor.dt_util, "now", side_effect=lambda *args: clock),
              patch.object(sensor, "async_track_time_change", wraps=sensor.async_track_time_change) as timer):
            if not late_helper:
                hass.states.async_set(sensor.SEASON_END, "2026-12-31")
            notices = []

            @callback
            def on_notice(change, changed):
                notices.extend((change.value, key, note["message"]) for key, note in changed.items())

            remove_listener = async_register_callback(hass, on_notice)
            await bootstrap.async_from_config_dict(cfg, hass)
            await hass.async_start()
            try:
                await hass.async_block_till_done()
                _, tick = timer.call_args.args
                entity = tick.__self__
                if late_helper:
                    assert not request.called and hass.states.get(eid).state == "unavailable"
                    request.side_effect = ConnectionError("startup offline")
                    hass.states.async_set(sensor.SEASON_END, "2026-12-31")
                    await hass.async_block_till_done()
                    assert request.call_count == 1 and hass.states.get(eid).state == "unavailable"
                    request.side_effect = fake_read
                    clock = clock.replace(minute=35)
                    await asyncio.gather(tick(clock), tick(clock))
                assert request.call_count == (2 if late_helper else 1)
                assert hass.states.get(eid).state == "9530"
                if saved:
                    await tick(clock)
                    assert hass.states.get(eid).attributes["reporting_day"] == day
                    assert hass.states.get(eid).attributes["verified_at"] != record["verified_at"]
                    assert (await entity.store.async_load())["cart_mail_accepted"] == 10
                    panel = [msg for _, key, msg in notices if key == "msb_goal_grocery_cart_2026"]
                    if saved.get("cart_dismissed"):
                        assert not panel, panel
                    else:
                        assert len(panel) == 1 and "Email submitted" in panel[0], notices
                    assert request.call_count == (2 if late_helper else 1)
                    print(f"Passed startup at {clock:%H:%M}, late_helper={late_helper}, history={saved}.")
                    return
                request.reset_mock()
                clock = clock.replace(hour=15, minute=30)
                await asyncio.gather(tick(clock), tick(clock))
                state = hass.states.get(eid)
                assert request.call_count == 1 and state.attributes["reporting_day"] == "2026-12-03"
                assert state.state == "9530" and state.attributes["goal_percent"] == 9.5
                assert hass.services.has_service("msb_show_sheet", "sync")
                assert not hass.states.get(eid + "_2")

                package = yaml.safe_load((ROOT / "ha/packages/signs.yaml").read_text())
                source = package["automation"][0]["actions"][0]["data"]["payload"]
                macro = source[source.index("{# Resolve both tokens"):source.index("{# A queue-wait")]
                expr = ("{% set stamp = now() %}{% set season_end = states('input_datetime.msb_show_end_date') %}"
                        + macro + "{{ food_line('{food_lbs} LBS') }} / {{ food_line('{food_goal_pct}% OF GOAL') }}")
                assert Template(expr, hass).async_render(parse_result=False) == "9,530 LBS / 9.5% OF GOAL"

                clock = clock.replace(hour=22)
                await tick(clock)
                assert request.call_count == 1 and hass.states.get(eid).state == "9530"
                stored = await entity.store.async_load()
                assert stored["cart_notified"] == 10

                clock = clock.replace(day=4, hour=1)
                await tick(clock)
                assert request.call_count == 1 and hass.states.get(eid).state == "9530"
                clock = clock.replace(hour=15, minute=30)
                request.side_effect = ConnectionError("simulated offline")
                with patch.object(sensor.SeasonFood, "alert", autospec=True, side_effect=sensor.SeasonFood.alert) as alert:
                    await tick(clock)
                    assert hass.states.get(eid).state == "unavailable"
                    assert alert.await_count == 1
                    clock = clock.replace(minute=35)
                    await tick(clock)
                    assert request.call_count == 3 and alert.await_count == 1
                    request.side_effect = fake_read
                    clock = clock.replace(minute=40)
                    await tick(clock)
                    await tick(clock)
                    assert request.call_count == 4 and hass.states.get(eid).state == "9530"
                clock = clock.replace(year=2027)
                hass.states.async_set(sensor.SEASON_END, "2027-12-31")
                await hass.async_block_till_done()
                assert hass.states.get(eid).attributes["season"] == 2027
                await hass.async_block_till_done()
                old_cart = [msg for change, key, msg in notices if key == "msb_goal_grocery_cart_2026"]
                assert old_cart and all("approaching the 10% milestone" in msg for msg in old_cart), notices
                instruction = 'in both the main show and the warmup show to "2020 GOAL Sign 10%.loredit"'
                assert all(instruction in msg for msg in old_cart)
                failed = [change for change, key, _ in notices if key == sensor.UID]
                assert failed == ["added", "removed"], notices
                assert any(key == "msb_goal_grocery_cart_2027" for _, key, _ in notices)
                # Capture the HA notify payload in process. No mail provider is contacted.
                captured = []
                async def capture(call):
                    captured.append(dict(call.data))
                hass.services.async_register("notify", "fixture_mail", capture)
                entity.email_action = "notify.fixture_mail"
                await tick(clock)
                await tick(clock)
                assert len(captured) == 1, captured
                assert captured[0]["target"] == ["Programmers@sheboyganlights.org"]
                assert captured[0]["title"] == "Change Goal sign to 10 %"
                assert instruction in captured[0]["message"] and "4:30 PM" in captured[0]["message"]
                # Reproduce the 20% incident. A single message addresses both
                # recipients and the panel remains until the operator dismisses it.
                sender = "operator@sheboyganlights.org"
                service = sensor.slugify(sender)
                hass.services.async_register("notify", service, capture)
                entity.email_action = None
                clock = clock.replace(day=5)
                request.side_effect = lambda *args: {
                    **fake_read(*args), "park_lbs": 19805, "total_lbs": 19835, "goal_percent": 19.8}
                panel_id = "msb_goal_grocery_cart_2027"
                with patch.object(type(hass.config_entries), "async_entries",
                                  return_value=[SimpleNamespace(title=sender)]):
                    await tick(clock)
                    await tick(clock)
                    assert len(captured) == 2
                    assert captured[-1]["target"] == [sensor.CART_GROUP, sender]
                    assert captured[-1]["title"] == "Change Goal sign to 20 %"
                    assert '"2020 GOAL Sign 20%.loredit"' in captured[-1]["message"]
                    attrs = hass.states.get(eid).attributes
                    assert attrs["cart_mail_attempted"] == attrs["cart_mail_accepted"] == 20
                    assert attrs["cart_dismissed"] == 0
                    panel = [(change, msg) for change, key, msg in notices if key == panel_id]
                    assert panel[-1][0] == "updated" and "Email submitted" in panel[-1][1], panel
                    assert "2020 GOAL Sign 20%.loredit" in panel[-1][1]
                    await hass.services.async_call("persistent_notification", "dismiss",
                                                   {"notification_id": panel_id}, blocking=True)
                    await hass.async_block_till_done()
                    assert (await entity.store.async_load())["cart_dismissed"] == 20
                    assert hass.states.get(eid).attributes["cart_dismissed"] == 20
                    await tick(clock)
                    assert len(captured) == 2 and notices[-1][0] == "removed"

                # Even a single large daily jump can only request a sequence that exists.
                clock = clock.replace(day=6)
                entity.email_action = "notify.fixture_mail"
                request.side_effect = lambda *args: {
                    **fake_read(*args), "park_lbs": 114970, "total_lbs": 115000, "goal_percent": 115.0}
                await tick(clock)
                await tick(clock)
                assert [m["title"] for m in captured] == [
                    "Change Goal sign to 10 %", "Change Goal sign to 20 %", "Change Goal sign to 100 %"]
                assert '"2020 GOAL Sign 100%.loredit"' in captured[-1]["message"]
                assert "2020 GOAL Sign 100%.loredit" in notices[-1][2]
                assert hass.states.get(eid).attributes["goal_percent"] == 115.0
                print("Passed startup, 3:30 PM read, overnight cache, retry, signs, mail, panel dismissal and rollover.")
            finally:
                remove_listener()
                await hass.async_stop()


if __name__ == "__main__":
    asyncio.run(check())
    asyncio.run(check(saved={"cart_mail_accepted": 10}, late_helper=True))
    asyncio.run(check(saved={"cart_mail_accepted": 10, "cart_dismissed": 10}))
    asyncio.run(check(saved={"cart_mail_accepted": 10}, startup_hour=15))
