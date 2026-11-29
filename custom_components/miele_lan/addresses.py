"""Where each appliance can be reached: the one place that decides it.

An appliance's LAN address comes from three sources:

* discovered: the mDNS browse at setup; what the appliance announces now.
* configured: an address the user pinned in the options (or the direct-keys
  setup stored), a deliberate choice.
* remembered: where setup last reached it with signed requests, kept across
  restarts. Only an address an appliance actually answered on is remembered,
  so a stale one at worst fails the way an unknown address does.

An appliance whose WiFi answers the short setup browse late or not at all
(seen on a washer with an EK057 module while it was running) used to be
missing after every restart, although its address had not changed. The
remembered address sets it up anyway.

Setup and removal combine the sources here and nowhere else.
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from homeassistant.core import HomeAssistant
from homeassistant.helpers.storage import Store

from .const import CONF_STATIC_IPS, DOMAIN

STORAGE_VERSION = 1


def configured_addresses(entry: Any) -> dict[str, str]:
    """Addresses pinned for this entry: the setup's, overridden by the options'."""
    return {
        **(entry.data.get(CONF_STATIC_IPS) or {}),
        **(entry.options.get(CONF_STATIC_IPS) or {}),
    }


def addresses_for_setup(
    *,
    discovered: Mapping[str, str],
    configured: Mapping[str, str],
    remembered: Mapping[str, str],
) -> dict[str, str]:
    """What setup tries per appliance.

    What the appliance announces now wins; a pinned address beats a
    remembered one, so changing a pin always takes effect; the remembered
    address is the fallback when the browse misses an appliance.
    """
    return {**remembered, **configured, **discovered}


def address_source(
    fab: str,
    *,
    discovered: Mapping[str, str],
    configured: Mapping[str, str],
) -> str:
    """Which source addresses_for_setup took the appliance's address from."""
    if fab in discovered:
        return "discovered"
    if fab in configured:
        return "configured"
    return "remembered"


def addresses_for_removal(
    *, configured: Mapping[str, str], remembered: Mapping[str, str]
) -> dict[str, str]:
    """Where removal cleans up: the address last reached wins over a pinned one."""
    return {**configured, **remembered}


class RememberedAddresses:
    """Where setup last reached each appliance of one entry, across restarts."""

    def __init__(self, hass: HomeAssistant, entry_id: str) -> None:
        self._store: Store[dict[str, str]] = Store(
            hass, STORAGE_VERSION, f"{DOMAIN}.{entry_id}.addresses"
        )
        self._addresses: dict[str, str] = {}

    async def async_load(self) -> dict[str, str]:
        """Read the remembered addresses; empty when nothing was stored yet."""
        stored = await self._store.async_load()
        self._addresses = dict(stored) if isinstance(stored, dict) else {}
        return dict(self._addresses)

    async def async_remember(self, reached: Mapping[str, str]) -> None:
        """Record where appliances were just reached. Writes only on a change."""
        updated = {**self._addresses, **reached}
        if updated != self._addresses:
            self._addresses = updated
            await self._store.async_save(dict(updated))

    async def async_remove(self) -> None:
        """Forget every address of this entry (the entry is being removed)."""
        self._addresses = {}
        await self._store.async_remove()
