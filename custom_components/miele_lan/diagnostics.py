"""Diagnostics download: what each appliance reports, with every secret removed.

Shows what decides which entities an appliance gets (protocol version, WiFi
module, firmware, the raw /State including ExtendedState) and how the push
channel behaves, including stage 1 of the push signature check.
"""

from __future__ import annotations

from typing import Any

from homeassistant.components.diagnostics import async_redact_data
from homeassistant.core import HomeAssistant

from .const import (
    CONF_DEVICES,
    CONF_GROUP_ID,
    CONF_GROUP_KEY,
    CONF_HA_FAB,
    CONF_REFRESH_TOKEN,
    CONF_STATIC_IPS,
)
from .runtime import MieleLanConfigEntry

# Credentials, the household, and anything that holds a serial number.
TO_REDACT = {
    CONF_GROUP_KEY,
    CONF_GROUP_ID,
    CONF_REFRESH_TOKEN,
    CONF_HA_FAB,
    CONF_STATIC_IPS,
    CONF_DEVICES,
    "fab_number",
    "xkm_fab_number",
    # The raw /Ident an appliance pushes is merged into `ident`, so its own
    # spelling has to go too (DeviceIdentLabel / XKMIdentLabel).
    "FabNumber",
}


def _extended_state_length(state: dict[str, Any]) -> int | None:
    raw = state.get("ExtendedState")
    if not isinstance(raw, str):
        return None
    try:
        return len(bytes.fromhex(raw))
    except ValueError:
        return None


async def async_get_config_entry_diagnostics(
    hass: HomeAssistant, entry: MieleLanConfigEntry
) -> dict[str, Any]:
    """Return the diagnostics for one household."""
    runtime = getattr(entry, "runtime_data", None)
    appliances = []
    for fab, coordinator in (runtime.coordinators.items() if runtime else []):
        data = coordinator.data
        appliances.append(
            {
                # Where setup took its address from (addresses.py).
                "address_source": getattr(runtime, "address_sources", {}).get(fab),
                "device_type": coordinator.device_type.name
                if coordinator.device_type is not None
                else None,
                "protocol_version": coordinator.protocol_version,
                "push_mode": coordinator.push_mode,
                "ident": async_redact_data(data.ident, TO_REDACT),
                "state": data.state,
                "extended_state_length": _extended_state_length(data.state),
                "dop2_leaves": sorted(str(key) for key in data.dop2),
                "device_context_keys": sorted(str(key) for key in data.device_context),
            }
        )
    listener = runtime.listener if runtime else None
    checks = None
    if listener is not None:
        # Per appliance by its type, never by its serial number.
        names = {
            fab: (c.device_type.name if c.device_type is not None else "UNKNOWN")
            for fab, c in (runtime.coordinators.items() if runtime else [])
        }
        checks = {
            **{k: v for k, v in listener.signature_checks.items() if k != "by_appliance"},
            "by_appliance": [
                {
                    "appliance": names.get(fab, "NOT_SET_UP"),
                    **counts,
                    # Stage 2 (push_trust.py): checked yet, exempt, rejected.
                    **listener.trust.state(fab),
                }
                for fab, counts in listener.signature_checks.get("by_appliance", {}).items()
            ],
        }
    return {
        "entry": {
            "data": async_redact_data(dict(entry.data), TO_REDACT),
            "options": async_redact_data(dict(entry.options), TO_REDACT),
        },
        "appliances": appliances,
        "push_signature_checks": checks,
    }
