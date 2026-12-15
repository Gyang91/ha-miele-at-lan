"""Whether to act on a push: stage 2 of checking push signatures.

A push is decrypted with the household key, but its MieleH256 signature was
never checked, so a captured push could be replayed, or its first block
altered, by someone on the LAN. Stage 1 recorded how real appliances sign
(over 400 pushes from a washer and a dryer, all in the form the integration
signs its own requests with). This module acts on it, in a way that cannot
cost a real push:

* Each appliance first earns trust: after every start, its pushes are only
  checked once TRUST_AFTER of them in a row were verified. One push that
  does not verify keeps that appliance unchecked for the rest of the run,
  so an appliance that signs differently (another model, a firmware update)
  is never rejected.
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
not reliable enough yet; the listener records how far they are off). Trust
is earned anew after every start, and one push that does not verify before
that exempts the appliance for the run.
"""

from __future__ import annotations

import logging
from collections import deque
from collections.abc import Callable
from dataclasses import dataclass, field

_LOGGER = logging.getLogger(__name__)

TRUST_AFTER = 20
# Recent signatures kept per appliance to spot an exact repeat.
RECENT_SIGNATURES = 256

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

    def __init__(self, on_reject: Callable[[str, str], None] | None = None) -> None:
        self._appliances: dict[str, _Appliance] = {}
        self._on_reject = on_reject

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
        if signature in appliance.recent:
            return self._reject(fab, appliance, REJECTED_REPLAY)
        appliance.recent.append(signature)
        return None

    def _learn(self, fab: str, appliance: _Appliance, *, verified: bool) -> None:
        if not verified:
            if not appliance.exempt:
                _LOGGER.info(
                    "[%s] a push did not match a known signature form; this "
                    "appliance's pushes are not checked until the next start",
                    fab,
                )
            appliance.exempt = True
            appliance.verified_in_a_row = 0
            return
        appliance.verified_in_a_row += 1
        if not appliance.exempt and appliance.verified_in_a_row >= TRUST_AFTER:
            appliance.trusted = True
            _LOGGER.info("[%s] pushes verified; rejecting unsigned and repeated pushes", fab)

    def _reject(self, fab: str, appliance: _Appliance, reason: str) -> str:
        appliance.rejected[reason] = appliance.rejected.get(reason, 0) + 1
        if reason == REJECTED_REPLAY:
            _LOGGER.debug("[%s] dropped an exact repeat of a recent push; polling instead", fab)
        else:
            _LOGGER.warning("[%s] push rejected: its signature does not verify", fab)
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
