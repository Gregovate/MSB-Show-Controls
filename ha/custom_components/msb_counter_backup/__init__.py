"""Nightly current-season SD backups on the Home Assistant host."""
import asyncio
import logging
from datetime import time, timedelta
from pathlib import Path

import voluptuous as vol
from homeassistant.components import persistent_notification
from homeassistant.util import dt as dt_util

from .backup import DEVICES, capture, verify_zip

DOMAIN = "msb_counter_backup"
CONFIG_SCHEMA = vol.Schema({DOMAIN: vol.Schema({})}, extra=vol.ALLOW_EXTRA)
LOGGER = logging.getLogger(__name__)


async def async_setup(hass, config):
    root = Path(hass.config.path("msb-traffic-backups", "season-files"))
    lock = asyncio.Lock()

    async def run(call):
        if lock.locked():
            return
        async with lock:
            now = dt_util.now()
            # Date the ZIP for the night that just closed, including the Dec 31 show.
            last_night = now.date() - timedelta(days=1)
            label = last_night.isoformat()
            quiet = time(0, 45) <= now.time() < time(6)
            if now.time() < time(0, 45):
                return

            def check_time():
                current = dt_util.now()
                if current.date() != now.date() or current.hour >= 6:
                    raise TimeoutError("The midnight maintenance window has ended")

            for device in DEVICES:
                notification = f"msb_sd_backup_{device.lower()}"
                try:
                    if quiet:
                        await hass.async_add_executor_job(
                            lambda d=device: capture(d, root, label, check_time=check_time)
                        )
                    else:
                        # After 6 a.m. only check HA's disk for a missed backup.
                        path = root / (device + "Counter") / f"{device}Counter-{label}.zip"
                        await hass.async_add_executor_job(verify_zip, path, device, label)
                except Exception as exc:
                    LOGGER.warning("SD backup for %s on %s: %s", device, label, exc)
                    persistent_notification.async_create(
                        hass, f"No verified {label} season backup for {device} Counter. {exc}",
                        title=f"{device} Counter SD backup incomplete", notification_id=notification,
                    )
                else:
                    persistent_notification.async_dismiss(hass, notification)

    hass.services.async_register(DOMAIN, "run", run, schema=vol.Schema({}))
    return True
