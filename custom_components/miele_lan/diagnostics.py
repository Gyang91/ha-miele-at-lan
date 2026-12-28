"""Diagnostics download: what each appliance reports, with every secret removed.

Shows what decides which entities an appliance gets (protocol version, Wi-Fi
module, firmware, the raw /State including ExtendedState) and how the push
channel behaves, including stage 1 of the push signature check.
"""

from __future__ import annotations

import dataclasses
import enum
from typing import Any

from homeassistant.components.diagnostics import async_redact_data
from homeassistant.core import HomeAssistant

from .const import (
    CONF_ADVERTISE_ADDRESS,
    CONF_DEVICES,
    CONF_GROUP_ID,
    CONF_GROUP_KEY,
    CONF_HA_FAB,
    CONF_REFRESH_TOKEN,
    CONF_STATIC_IPS,
    STATIC_IPS_TEXT_FIELD,
)
from .runtime import MieleLanConfigEntry

# Credentials, the household, addresses, and anything that holds a serial
# number. The static IPs (also as the options' text box) are keyed by
# serial number, so they go whole.
TO_REDACT = {
    CONF_GROUP_KEY,
    CONF_GROUP_ID,
    CONF_REFRESH_TOKEN,
    CONF_HA_FAB,
    CONF_STATIC_IPS,
    STATIC_IPS_TEXT_FIELD,
    CONF_ADVERTISE_ADDRESS,
    CONF_DEVICES,
    "fab_number",
    "xkm_fab_number",
    # The name the user gave the appliance in the Miele app.
    "device_name",
    # A guard only: `ident` holds the normalised fields of
    # MieleLanCoordinator._fetch_full_ident, never a raw /Ident with its
    # DeviceIdentLabel / XKMIdentLabel, but it must stay out if one ever lands.
    "FabNumber",
}


def _json_safe(value: Any) -> Any:
    """What the parsed DOP2 values look like, in a form JSON can hold."""
    if isinstance(value, enum.Enum):
        return value.name
    if dataclasses.is_dataclass(value) and not isinstance(value, type):
        return _json_safe(dataclasses.asdict(value))
    if isinstance(value, dict):
        return {str(k): _json_safe(v) for k, v in value.items()}
    if isinstance(value, (list, tuple, set, frozenset)):
        items = [_json_safe(v) for v in value]
        return sorted(items, key=repr) if isinstance(value, (set, frozenset)) else items
    if isinstance(value, (bytes, bytearray)):
        return value.hex()
    if value is None or isinstance(value, (bool, int, float, str)):
        return value
    return repr(value)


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
    coordinators = runtime.coordinators if runtime else {}
    appliances = []
    for fab, coordinator in coordinators.items():
        data = coordinator.data
        appliances.append(
            {
                # Where setup took its address from (addresses.py).
                "address_source": getattr(runtime, "address_sources", {}).get(fab),
                "device_type": coordinator.device_type.name,
                "protocol_version": coordinator.protocol_version,
                "push_mode": coordinator.push_mode,
                "ident": async_redact_data(data.ident, TO_REDACT),
                "state": data.state,
                "extended_state_length": _extended_state_length(data.state),
                "dop2_leaves": coordinator.leaf_status(),
                "device_context": _json_safe(data.device_context),
            }
        )
    # A stable order that names no appliance: by type, then model.
    appliances.sort(key=lambda a: (a["device_type"], str(a["ident"].get("tech_type", ""))))
    # Signature checks are listed per appliance by its type, never by its
    # serial number.
    names = {fab: c.device_type.name for fab, c in coordinators.items()}
    listener = runtime.listener if runtime else None
    checks = None
    if listener is not None:
        checks = {
            **{k: v for k, v in listener.signature_checks.items() if k != "by_appliance"},
            "by_appliance": sorted([
                {
                    "appliance": names.get(fab, "NOT_SET_UP"),
                    **counts,
                    # Stage 2 (push_trust.py): checked yet, exempt, rejected.
                    **listener.trust.state(fab),
                }
                for fab, counts in listener.signature_checks.get("by_appliance", {}).items()
            ], key=lambda a: a["appliance"]),
        }
    guard = getattr(runtime, "answer_guard", None)
    answer_checks = None
    if guard is not None:
        answer_checks = sorted(
            (
                {"appliance": names.get(fab, "NOT_SET_UP"), "by_kind": by_kind}
                for fab, by_kind in guard.checks.items()
            ),
            key=lambda a: a["appliance"],
        )
    return {
        "entry": {
            "data": async_redact_data(dict(entry.data), TO_REDACT),
            "options": async_redact_data(dict(entry.options), TO_REDACT),
        },
        "appliances": appliances,
        "push_signature_checks": checks,
        # Per appliance and kind of answer (State, Ident, DOP2, ...): how many
        # matched each signature form, "mismatched" or "unsigned". Only
        # counted; no answer is refused (answer_check.py).
        "answer_signature_checks": answer_checks,
    }
