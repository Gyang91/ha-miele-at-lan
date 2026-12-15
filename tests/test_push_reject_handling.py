"""What setup's on_reject handler does with a push that was not acted on."""

import pytest

from custom_components.miele_lan.push_trust import REJECTED_REPLAY, REJECTED_SIGNATURE
from tests.setup_harness import DRYER, WASHER, _Listener, run_setup

ANNOUNCED = {WASHER: "192.0.2.41", DRYER: "192.0.2.42"}


def _setup(monkeypatch):
    result = run_setup(monkeypatch, announced=ANNOUNCED)
    return result, _Listener.last_kwargs["on_reject"]


def _coordinator(result, fab):
    return result.entry.runtime_data.coordinators[fab]


def test_a_push_that_does_not_verify_polls_and_raises_a_repair(monkeypatch) -> None:
    result, on_reject = _setup(monkeypatch)

    on_reject(WASHER, REJECTED_SIGNATURE)

    assert _coordinator(result, WASHER).calls == ["push_rejected"]
    issue = result.entry.issues["push_rejected_entry"]
    assert issue["translation_placeholders"] == {"appliance": "Washing machine"}


def test_a_repeated_push_only_polls(monkeypatch) -> None:
    """A repeat verified and may be real (A -> B -> A within one second): no
    repair, and pushes stay trusted, but the state is read again."""
    result, on_reject = _setup(monkeypatch)

    on_reject(WASHER, REJECTED_REPLAY)

    assert _coordinator(result, WASHER).calls == ["repeated_push_dropped"]
    assert _coordinator(result, DRYER).calls == []
    assert "push_rejected_entry" not in result.entry.issues


@pytest.mark.asyncio
async def test_a_dropped_repeat_asks_for_a_refresh_and_keeps_pushes_trusted(
    new_coordinator,
) -> None:
    coordinator = new_coordinator(None, WASHER, state={"Status": 5})
    refreshes = []

    async def refresh() -> None:
        refreshes.append(True)

    coordinator.async_request_refresh = refresh
    coordinator._last_push_at = 1.0

    coordinator.repeated_push_dropped()
    await coordinator.hass.async_block_till_done()

    assert refreshes == [True]
    # Unlike a push that did not verify, it does not stop counting on pushes.
    assert coordinator._last_push_at == 1.0
