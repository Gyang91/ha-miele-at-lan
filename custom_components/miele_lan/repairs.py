"""Fix flows for Miele@LAN's repair issues."""

from __future__ import annotations

from typing import Any

from homeassistant.components.repairs import ConfirmRepairFlow, RepairsFlow
from homeassistant.core import HomeAssistant

from .push_trust import RememberedTrust

PUSH_REJECTED_PREFIX = "push_rejected_"


class ForgetPushTrustFlow(ConfirmRepairFlow):
    """Confirm, then forget which appliances' signatures are checked.

    For an appliance whose firmware now signs differently: every push of it
    is rejected (it is polled instead), or every answer (it shows as
    unavailable). Forgetting lets it earn trust again, or be exempted by its
    first message that does not verify.
    """

    def __init__(self, entry_id: str) -> None:
        self._entry_id = entry_id

    async def async_step_confirm(self, user_input: dict[str, str] | None = None):
        if user_input is not None:
            entry = self.hass.config_entries.async_get_entry(self._entry_id)
            runtime = getattr(entry, "runtime_data", None) if entry is not None else None
            # Pushes and poll answers alike; each on_change stores the now
            # empty set. What is not loaded is forgotten in its store.
            listener = getattr(runtime, "listener", None)
            if listener is not None:
                listener.trust.forget()
            else:
                await RememberedTrust(self.hass, self._entry_id).async_remove()
            guard = getattr(runtime, "answer_guard", None)
            if guard is not None:
                guard.trust.forget()
            else:
                await RememberedTrust(self.hass, self._entry_id, "answer_trust").async_remove()
        return await super().async_step_confirm(user_input)


async def async_create_fix_flow(
    hass: HomeAssistant, issue_id: str, data: dict[str, Any] | None
) -> RepairsFlow:
    """The fix flow of a fixable issue; only push_rejected has one."""
    entry_id = (data or {}).get("entry_id") or issue_id.removeprefix(PUSH_REJECTED_PREFIX)
    return ForgetPushTrustFlow(str(entry_id))
