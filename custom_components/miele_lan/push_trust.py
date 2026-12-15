"""Whether to act on a push: stage 2 of checking push signatures.

A push is decrypted with the household key, but its MieleH256 signature was
never checked, so a captured push could be replayed, or its first block
altered, by someone on the LAN. Stage 1 recorded how real appliances sign
(over 400 pushes from a washer and a dryer, all in the form the integration
signs its own requests with). This module acts on it, in a way that cannot
cost a real push:

* Each appliance first earns trust: its pushes are only checked once
  TRUST_AFTER of them in a row were verified. Until then, one push that
  does not verify keeps that appliance unchecked for the rest of the run,
  so an appliance that signs differently (another model) is never
  rejected.
* Trust, once earned, is remembered across restarts (`trusted`, and
  `on_change` to store it). Otherwise every restart reopened the window:
  pushes were acted on unchecked until TRUST_AFTER had verified, and one
  forged push sent then switched checking off until the next restart.
  An appliance whose firmware starts signing differently is then rejected
  instead, falls back to polling, and the repair lets the user `forget`
  the remembered trust.
* A trusted appliance's push is rejected when its signature does not verify,
  or when it repeats a recent push exactly.

Both are reported to `on_reject`, which polls the appliance at once. A push
whose signature does not verify also raises a repair. A repeat is not
necessarily a replay: the signed Date has one-second resolution, so an
appliance that goes A -> B -> A within a second sends the first push again,
byte for byte. Dropping it alone would leave B showing; the poll puts the
real state back, and costs at most one debounced request.

What this does not do (from the upstream review): a push captured before
the last restart, or more than RECENT_SIGNATURES pushes ago, still verifies,
since the Date is signed but not checked for freshness (module clocks are
not reliable enough yet; the listener records how far they are off). An
appliance that has never earned trust (newly added, or forgotten) is still
exempted for the run by one push that does not verify.
"""

from __future__ import annotations

import logging
from collections import deque
from collections.abc import Callable, Iterable
from dataclasses import dataclass, field

from homeassistant.core import HomeAssistant
from homeassistant.helpers.storage import Store

from .const import DOMAIN

_LOGGER = logging.getLogger(__name__)

TRUST_AFTER = 20
# Recent signatures kept per appliance to spot an exact repeat.
RECENT_SIGNATURES = 256

STORAGE_VERSION = 1

REJECTED_SIGNATURE = "signature"
REJECTED_REPLAY = "replay"


@dataclass
class _Appliance:
    verified_in_a_row: int = 0
    trusted: bool = False
    # A push that did not verify was seen: never enforce in this run.
    exempt: bool = False
    recent: deque[str] = field(default_factory=lambda: deque(maxlen=RECENT_SIGNATURES))
    rejected: dict[str, int] = field(default_factory=dict)


class PushTrust:
    """Decides per appliance whether a decrypted push is acted on."""

    def __init__(
        self,
        on_reject: Callable[[str, str], None] | None = None,
        *,
        trusted: Iterable[str] = (),
        on_change: Callable[[frozenset[str]], None] | None = None,
        drop_repeats: bool = True,
        what: str = "push",
    ) -> None:
        # What is checked, for the log: "push" or "poll answer".
        self._what = what
        # Whether an exact repeat of a recent signature is rejected. Right
        # for pushes; not for poll answers (answer_check.py), where two
        # polls in the same second can get the same answer, signature too.
        self._drop_repeats = drop_repeats
        # Appliances that earned trust in an earlier run are checked at once.
        self._appliances: dict[str, _Appliance] = {
            fab: _Appliance(trusted=True) for fab in trusted
        }
        self._on_reject = on_reject
        self._on_change = on_change

    @property
    def trusted(self) -> frozenset[str]:
        """The appliances whose pushes are checked, to remember across restarts."""
        return frozenset(fab for fab, a in self._appliances.items() if a.trusted)

    def forget(self) -> None:
        """Start over: every appliance earns trust again (the repair's fix).

        For an appliance whose firmware now signs differently: it stops
        being rejected, and is exempted again by its first push that does
        not verify.
        """
        self._appliances.clear()
        self._changed()

    def _changed(self) -> None:
        if self._on_change is None:
            return
        try:
            self._on_change(self.trusted)
        except Exception:  # noqa: BLE001 - storing must never break push handling
            _LOGGER.exception("remembering which appliances are trusted failed")

    def check(self, fab: str, *, verified: bool, signature: str) -> str | None:
        """Return why the push is rejected, or None to act on it."""
        appliance = self._appliances.setdefault(fab, _Appliance())
        if not appliance.trusted:
            self._learn(fab, appliance, verified=verified)
            if verified:
                appliance.recent.append(signature)
            return None
        if not verified:
            return self._reject(fab, appliance, REJECTED_SIGNATURE)
        if not self._drop_repeats:
            return None
        if signature in appliance.recent:
            return self._reject(fab, appliance, REJECTED_REPLAY)
        appliance.recent.append(signature)
        return None

    def _learn(self, fab: str, appliance: _Appliance, *, verified: bool) -> None:
        if not verified:
            if not appliance.exempt:
                _LOGGER.info(
                    "[%s] a %s did not match a known signature form; this "
                    "appliance's %ss are not checked until the next start",
                    fab, self._what, self._what,
                )
            appliance.exempt = True
            appliance.verified_in_a_row = 0
            return
        appliance.verified_in_a_row += 1
        if not appliance.exempt and appliance.verified_in_a_row >= TRUST_AFTER:
            appliance.trusted = True
            _LOGGER.info(
                "[%s] %ss verified; rejecting those whose signature does not", fab, self._what
            )
            self._changed()

    def _reject(self, fab: str, appliance: _Appliance, reason: str) -> str:
        appliance.rejected[reason] = appliance.rejected.get(reason, 0) + 1
        if reason == REJECTED_REPLAY:
            _LOGGER.debug("[%s] dropped an exact repeat of a recent push; polling instead", fab)
        else:
            _LOGGER.warning("[%s] %s rejected: its signature does not verify", fab, self._what)
        if self._on_reject is not None:
            try:
                self._on_reject(fab, reason)
            except Exception:  # noqa: BLE001 - a report must never break push handling
                _LOGGER.exception("reporting a rejected push failed")
        return reason

    def state(self, fab: str) -> dict[str, object]:
        """For the diagnostics: whether pushes are checked, and what was rejected."""
        appliance = self._appliances.get(fab, _Appliance())
        return {
            "enforced": appliance.trusted,
            "exempt": appliance.exempt,
            "rejected": dict(appliance.rejected),
        }


class RememberedTrust:
    """Which appliances of one entry have earned trust, across restarts."""

    def __init__(self, hass: HomeAssistant, entry_id: str, kind: str = "push_trust") -> None:
        # `kind`: "push_trust" for pushes, "answer_trust" for poll answers.
        self._store: Store[list[str]] = Store(
            hass, STORAGE_VERSION, f"{DOMAIN}.{entry_id}.{kind}"
        )

    async def async_load(self) -> frozenset[str]:
        """The remembered appliances; empty when nothing was stored yet."""
        stored = await self._store.async_load()
        if not isinstance(stored, list):
            return frozenset()
        return frozenset(fab for fab in stored if isinstance(fab, str))

    async def async_save(self, trusted: frozenset[str]) -> None:
        await self._store.async_save(sorted(trusted))

    async def async_remove(self) -> None:
        """Forget them all (the entry is being removed)."""
        await self._store.async_remove()
