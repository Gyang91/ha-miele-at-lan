"""Bring back an appliance that could not be set up, once it is reachable.

An appliance that is off or whose WiFi sleeps during setup does not answer
the mDNS browse, so it gets no coordinator and no entities until the entry is
reloaded by hand. Setup now starts a watcher whenever an appliance is
missing: it browses for it every few minutes and, when it shows up, reloads
the entry. That is the same setup path as a manual reload; there is no
second way of adding an appliance.

Nothing runs while every appliance is set up. If an appliance is visible but
setup still fails for it (wrong key, refused subscription), each further
reload waits twice as long, up to RETRY_MAX, so a broken appliance cannot
make the entry reload every few minutes.
"""

from __future__ import annotations

import asyncio
import logging
from collections.abc import Awaitable, Callable

from homeassistant.core import HomeAssistant

from .const import DOMAIN

_LOGGER = logging.getLogger(__name__)

RETRY_FIRST = 5 * 60
RETRY_MAX = 6 * 60 * 60
# Reloads the watcher has started per entry, for the backoff. Lives outside
# the entry because a reload replaces the entry's runtime data.
DATA_RETRY_RELOADS = f"{DOMAIN}_retry_reloads"


def retry_delay(reloads: int) -> float:
    """Seconds to wait before looking again, after `reloads` watcher reloads."""
    return float(min(RETRY_FIRST * 2**reloads, RETRY_MAX))


def setup_finished(hass: HomeAssistant, entry_id: str, missing: set[str]) -> float | None:
    """Record a setup's outcome; return the watcher's first delay, or None.

    None means every appliance is set up: nothing to watch, and the backoff
    starts over.
    """
    reloads = hass.data.setdefault(DATA_RETRY_RELOADS, {})
    if not missing:
        reloads.pop(entry_id, None)
        return None
    return retry_delay(reloads.get(entry_id, 0))


async def async_watch_for_missing(
    hass: HomeAssistant,
    entry_id: str,
    missing: set[str],
    discover: Callable[[], Awaitable[set[str]]],
    first_delay: float,
    sleep: Callable[[float], Awaitable[None]] = asyncio.sleep,
) -> None:
    """Reload the entry once any missing appliance is found on the LAN.

    Runs as the entry's background task, so unloading or reloading the entry
    cancels it. `discover` returns the fab numbers currently found.
    """
    while True:
        await sleep(first_delay)
        try:
            found = await discover() & missing
        except asyncio.CancelledError:
            raise
        except Exception as err:  # noqa: BLE001 - try again next round
            _LOGGER.debug("looking for missing appliances failed: %s", err)
            continue
        if not found:
            continue
        reloads = hass.data.setdefault(DATA_RETRY_RELOADS, {})
        reloads[entry_id] = reloads.get(entry_id, 0) + 1
        _LOGGER.info(
            "%d missing appliance(s) are reachable again; reloading Miele@LAN to set them up",
            len(found),
        )
        hass.config_entries.async_schedule_reload(entry_id)
        return
