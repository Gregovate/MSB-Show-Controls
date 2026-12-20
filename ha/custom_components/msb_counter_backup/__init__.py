"""Retired legacy action. The Show PC imports the standalone SD reader."""
import logging


async def async_setup(hass, config):
    logging.getLogger(__name__).error(
        "The HA traffic archive writer is retired. See docs/counter-sd-backup.md."
    )
    return False
