"""Publish one verified food snapshot for the park's 3:30 PM reporting day."""
import asyncio
from datetime import date, time, timedelta
import logging
from pathlib import Path

import voluptuous as vol
from homeassistant.components import persistent_notification
from homeassistant.components.sensor import PLATFORM_SCHEMA, SensorEntity
from homeassistant.const import STATE_UNAVAILABLE
from homeassistant.core import callback
from homeassistant.helpers.event import async_track_state_change_event, async_track_time_change
from homeassistant.helpers.start import async_at_start
from homeassistant.helpers.storage import Store
from homeassistant.util import dt as dt_util, slugify

from .car_sheet import BOOK
from .food import cart_milestone, read_food

LOG = logging.getLogger(__name__)
SEASON_END = "input_datetime.msb_show_end_date"
UID = "msb_season_food_total"
CART_GROUP = "Programmers@sheboyganlights.org"
CART_SUBMITTED = "Email submitted. Dismiss after updating both shows."
CART_UNCONFIRMED = "Email delivery is unconfirmed. Check Sent mail."
CART_HISTORY = ("cart_notified", "cart_mail_attempted", "cart_mail_accepted", "cart_dismissed")
PLATFORM_SCHEMA = PLATFORM_SCHEMA.extend({
    vol.Required("unique_id"): UID,
    vol.Optional("cart_email_action"): vol.Match(r"^notify\.[a-z0-9_]+$"),
    vol.Optional("workbook_id", default=BOOK): vol.Match(r"^[\w-]+$"),
})


def reporting_day(now):
    # A successful Thursday snapshot remains Thursday's figure after midnight.
    return now.date() if now.time() >= time(15, 30) else now.date() - timedelta(days=1)


async def async_setup_platform(hass, config, async_add_entities, discovery_info=None):
    async_add_entities([SeasonFood(config["workbook_id"], config.get("cart_email_action"))])


class SeasonFood(SensorEntity):
    _attr_name = "MSB Season Food Total"
    _attr_unique_id = UID
    _attr_native_unit_of_measurement = "lb"
    _attr_icon = "mdi:food-apple"
    _attr_should_poll = False

    def __init__(self, book, email_action=None):
        self.book = book
        self.email_action = email_action
        self.record = {}
        self.alert_day = None
        self.cart_panel_key = None
        self.lock = asyncio.Lock()

    def season(self):
        end = self.hass.states.get(SEASON_END)
        try:
            return date.fromisoformat(end.state).year if end else None
        except ValueError:
            return None

    @property
    def available(self):
        day = reporting_day(dt_util.now())
        return (self.record.get("book") == self.book and self.record.get("day") == day.isoformat()
                and self.season() == day.year and self.record.get("season") == day.year
                and self.record.get("snapshot") is not None)

    @property
    def native_value(self):
        return self.record["snapshot"]["total_lbs"] if self.available else None

    @property
    def extra_state_attributes(self):
        if self.available:
            return {**self.record["snapshot"], "reporting_day": self.record["day"],
                    "verified_at": self.record["verified_at"],
                    "cart_mail_attempted": self.record.get("cart_mail_attempted", 0),
                    "cart_mail_accepted": self.record.get("cart_mail_accepted", 0),
                    "cart_dismissed": self.record.get("cart_dismissed", 0)}
        return {}

    async def async_added_to_hass(self):
        await super().async_added_to_hass()
        self.store = Store(self.hass, 1, "msb_show_sheet.food")
        # Carry delivery and dismissal history forward, but verify the workbook
        # at every startup, including mornings when the reporting date is yesterday.
        self.record = dict(await self.store.async_load() or {})
        self.record.pop("snapshot", None)
        self.async_on_remove(persistent_notification.async_register_callback(
            self.hass, self.cart_notification_changed))

        # Startup, helper and clock callbacks share one read per reporting day.
        # Five-minute ticks retry an unavailable snapshot.
        self.async_on_remove(async_track_time_change(
            self.hass, self.refresh, minute=range(0, 60, 5), second=0))
        self.async_on_remove(async_at_start(self.hass, self.refresh))
        self.async_on_remove(async_track_state_change_event(self.hass, SEASON_END, self.refresh))

    async def refresh(self, event):
        async with self.lock:
            now = dt_util.now()
            day = reporting_day(now)
            key = {"book": self.book, "day": day.isoformat(), "season": day.year}
            current = all(self.record.get(k) == v for k, v in key.items())
            if self.available:
                if self.hass.states.is_state(self.entity_id, STATE_UNAVAILABLE):
                    self.async_write_ha_state()
                await self.cart_alert_if_due()
                return
            # Publish unavailability at the boundary before starting network I/O.
            self.async_write_ha_state()
            # Preserve the cart reminder across daily reads and outages. A new
            # workbook or season starts its own set of milestones.
            same_season = self.record.get("book") == self.book and self.record.get("season") == day.year
            if same_season:
                for field in CART_HISTORY:
                    key[field] = self.record.get(field, 0)
            year = self.season()
            if year is not None and year != day.year:
                return  # Do not query an archived season after New Year.
            try:
                if year is None:
                    raise ValueError("HA season end is unavailable")
                snapshot = await self.hass.async_add_executor_job(self.fetch, year)
                if year != self.season() or day != reporting_day(dt_util.now()):
                    return  # A season/day change during a request invalidates that result.
                record = {**key, "snapshot": snapshot,
                          "verified_at": dt_util.utcnow().isoformat()}
                await self.store.async_save(record)
            except Exception as exc:
                # A late helper cannot establish a new season. Keep mail history
                # until the configured year is available.
                first_failure = year is not None and not (current and self.record.get("failed"))
                if first_failure:
                    self.record = {**key, "failed": True}
                self.record.pop("snapshot", None)
                if day != self.alert_day:
                    LOG.warning("Season food read for %s failed: %s", day, exc)
                    await self.alert(day)
                    self.alert_day = day
                if first_failure:
                    await self.store.async_save(self.record)
                return
            previous_failure = self.record.get("failed") or self.alert_day is not None
            self.record = record
            self.async_write_ha_state()
            if previous_failure:
                await self.hass.services.async_call("persistent_notification", "dismiss",
                    {"notification_id": UID}, blocking=True)
                self.alert_day = None

            await self.cart_alert_if_due()

    async def cart_alert_if_due(self):
        snapshot = self.record["snapshot"]
        total, goal = snapshot["total_lbs"], snapshot["goal_lbs"]
        # The LOR sequence library ends at 100%. The public food percentage can go higher.
        mark = min(100, cart_milestone(total, goal))
        panel_key = (self.record["season"], mark)
        # A corrected total or rollover can invalidate an outstanding instruction.
        if self.cart_panel_key and self.cart_panel_key != panel_key:
            previous_season, _ = self.cart_panel_key
            self.cart_panel_key = None
            persistent_notification.async_dismiss(self.hass, f"msb_goal_grocery_cart_{previous_season}")
        accepted = self.record.get("cart_mail_accepted", 0)
        if not mark or mark < accepted:
            return
        status = "past or at" if total * 100 >= mark * goal else "approaching"
        subject = f"Change Goal sign to {mark} %"
        message = (f"Before the 4:30 PM show, set the Goal Grocery Cart background animation "
                   f'in both the main show and the warmup show to "2020 GOAL Sign {mark}%.loredit". '
                   f"The {self.record['day']} food collection total is {total:,} of {goal:,} lb "
                   f"({snapshot['goal_percent']:.1f}%). Food collection is {status} the {mark}% milestone.")
        if mark == accepted:
            # Restore an outstanding instruction after restart or upgrade. The
            # Gmail action already ran, so this branch never resends the email.
            self.show_cart_panel(mark, subject, message, CART_SUBMITTED)
            return
        if mark <= self.record.get("cart_mail_attempted", 0):
            self.show_cart_panel(mark, subject, message, CART_UNCONFIRMED)
            return
        action, recipients = self.mail_route()
        if not action:
            self.show_cart_panel(mark, subject, message, "Email is waiting for a configured Google Mail sender.")
            if mark > self.record.get("cart_notified", 0):
                await self.save_cart_mark("cart_notified", mark)
            return

        # Gmail send has no idempotency key. Record the attempt before dispatch
        # so an HA restart cannot send the same instruction twice. Leave the
        # request visible in HA if the provider result is uncertain.
        self.show_cart_panel(mark, subject, message, "Email delivery is pending.", update=True)
        await self.save_cart_mark("cart_mail_attempted", mark)
        try:
            await self.hass.services.async_call("notify", action, {
                "target": recipients, "title": subject, "message": message,
            }, blocking=True)
        except Exception:
            LOG.exception("Goal Grocery Cart email action failed")
            self.show_cart_panel(mark, subject, message, CART_UNCONFIRMED, update=True)
        else:
            await self.save_cart_mark("cart_mail_accepted", mark)
            self.show_cart_panel(mark, subject, message, CART_SUBMITTED, update=True)

    def mail_route(self):
        # Gmail can suppress a sender's own Google Groups copy. Include the
        # selected park mailbox directly on the same message as the group.
        active = {
            slugify(entry.title): entry.title
            for entry in self.hass.config_entries.async_entries("google_mail")
            if entry.title.lower().endswith("@sheboyganlights.org")
            and self.hass.services.has_service("notify", slugify(entry.title))
        }
        if self.email_action:
            service = self.email_action.split(".", 1)[1]
            if not self.hass.services.has_service("notify", service):
                return None, []
        elif len(active) == 1:
            service = next(iter(active))
        else:
            return None, []
        recipients = [CART_GROUP]
        sender = active.get(service)
        if sender and sender.lower() != CART_GROUP.lower():
            recipients.append(sender)
        return service, recipients

    def show_cart_panel(self, mark, subject, message, delivery, *, update=False):
        season = self.record["season"]
        if mark <= self.record.get("cart_dismissed", 0):
            return
        if self.cart_panel_key == (season, mark) and not update:
            return
        self.cart_panel_key = (season, mark)
        persistent_notification.async_create(
            self.hass, f"{message} {delivery}", subject, f"msb_goal_grocery_cart_{season}")

    @callback
    def cart_notification_changed(self, change, changed):
        if change != persistent_notification.UpdateType.REMOVED or not self.cart_panel_key:
            return
        season, mark = self.cart_panel_key
        if f"msb_goal_grocery_cart_{season}" in changed:
            self.hass.async_create_task(self.save_cart_dismissal(season, mark))

    async def save_cart_dismissal(self, season, mark):
        # Serialize a dismissal with any in-flight email or workbook write.
        async with self.lock:
            if self.record.get("season") == season and mark > self.record.get("cart_dismissed", 0):
                await self.save_cart_mark("cart_dismissed", mark)
                if self.cart_panel_key == (season, mark):
                    self.cart_panel_key = None
                    # Mail may have finished while the operator was dismissing it.
                    persistent_notification.async_dismiss(self.hass, f"msb_goal_grocery_cart_{season}")

    async def save_cart_mark(self, field, mark):
        updated = {**self.record, field: mark}
        await self.store.async_save(updated)
        self.record = updated
        self.async_write_ha_state()

    def fetch(self, year):
        # Match the verified uploader's credential preference and legacy fallback.
        credentials = Path(self.hass.config.path("msb_show_sheet", "msb-show-sheets.json"))
        if not credentials.is_file():
            credentials = Path(self.hass.config.path("msb-show-sheets.json"))
        return read_food(credentials, self.book, year)

    async def alert(self, day):
        title = "MSB food total unavailable"
        message = (f"The food total for reporting day {day} is unavailable. The signs will skip the food "
                   "message. Show Controls will retry every 5 minutes until it receives a valid total.")
        await self.hass.services.async_call("persistent_notification", "create",
            {"title": title, "message": message, "notification_id": UID}, blocking=True)
