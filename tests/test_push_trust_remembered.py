"""Trust in an appliance's push signatures is remembered across restarts.

Without that, every restart reopened a window: pushes were acted on
unchecked until TRUST_AFTER had verified, and one forged push sent then
switched checking off for that appliance until the next restart.
"""

import asyncio
from types import SimpleNamespace

import pytest

import custom_components.miele_lan as miele_lan
from custom_components.miele_lan import repairs
from custom_components.miele_lan.push_trust import (
    REJECTED_SIGNATURE,
    TRUST_AFTER,
    PushTrust,
)
from tests.setup_harness import DRYER, WASHER, _Listener, run_setup

TRUST_KEY = "miele_lan.entry.push_trust"


def _earn(trust, fab=WASHER):
    for n in range(TRUST_AFTER):
        assert trust.check(fab, verified=True, signature=f"sig{n}") is None


# ------------------------------------------------------------ PushTrust
def test_a_remembered_appliance_is_checked_from_its_first_push() -> None:
    """The gap: a forged push right after a restart is rejected, and does not
    switch checking off for the rest of the run."""
    reports = []
    trust = PushTrust(lambda fab, reason: reports.append((fab, reason)), trusted={WASHER})

    assert trust.check(WASHER, verified=False, signature="forged") == REJECTED_SIGNATURE
    assert trust.check(WASHER, verified=True, signature="real") is None
    assert trust.check(WASHER, verified=False, signature="forged2") == REJECTED_SIGNATURE
    assert reports == [(WASHER, REJECTED_SIGNATURE)] * 2
    assert trust.state(WASHER) == {
        "enforced": True, "exempt": False, "rejected": {REJECTED_SIGNATURE: 2},
    }


def test_an_appliance_never_trusted_still_earns_it() -> None:
    """A newly added one is not rejected for signing differently."""
    trust = PushTrust(trusted={WASHER})
    assert trust.check(DRYER, verified=False, signature="x") is None
    assert trust.state(DRYER)["exempt"] is True


def test_earned_trust_is_handed_on_to_be_stored() -> None:
    changes = []
    trust = PushTrust(trusted={DRYER}, on_change=changes.append)

    _earn(trust)

    assert changes == [frozenset({WASHER, DRYER})]
    assert trust.trusted == {WASHER, DRYER}


def test_forgetting_starts_over_and_is_stored() -> None:
    """The repair's fix, for an appliance whose firmware signs differently now."""
    changes = []
    trust = PushTrust(trusted={WASHER}, on_change=changes.append)

    trust.forget()

    assert changes == [frozenset()]
    # Its next push that does not verify exempts it instead of being rejected.
    assert trust.check(WASHER, verified=False, signature="new-firmware") is None


def test_a_failing_store_never_breaks_push_handling() -> None:
    def broken(trusted):
        raise OSError("disk full")

    trust = PushTrust(on_change=broken)
    _earn(trust)
    assert trust.state(WASHER)["enforced"] is True


# ------------------------------------------------------------ setup and removal
def test_setup_hands_the_remembered_trust_to_the_listener(monkeypatch, stored_addresses) -> None:
    stored_addresses[TRUST_KEY] = [WASHER]

    run_setup(monkeypatch, announced={WASHER: "192.0.2.41", DRYER: "192.0.2.42"})

    assert _Listener.last_kwargs["trusted"] == {WASHER}


def test_trust_earned_in_this_run_is_stored(monkeypatch, stored_addresses) -> None:
    result = run_setup(monkeypatch, announced={WASHER: "192.0.2.41"})
    writes = []
    result.hass.async_create_task = writes.append

    _Listener.last_kwargs["on_trust_change"](frozenset({DRYER, WASHER}))
    asyncio.run(writes.pop())

    assert stored_addresses[TRUST_KEY] == sorted([WASHER, DRYER])


def test_a_repair_raised_during_setup_is_kept(monkeypatch) -> None:
    """With remembered trust a push can be rejected as soon as the appliances
    are enrolled, before setup has finished: setup must not delete that."""
    summary_line = miele_lan.summary_line

    def reject_then_summarise(*args, **kwargs):
        # Runs after enrollment, before the repair of the last run is cleared.
        _Listener.last_kwargs["on_reject"](WASHER, REJECTED_SIGNATURE)
        return summary_line(*args, **kwargs)

    monkeypatch.setattr(miele_lan, "summary_line", reject_then_summarise)
    result = run_setup(monkeypatch, announced={WASHER: "192.0.2.41", DRYER: "192.0.2.42"})

    assert "push_rejected_entry" in result.entry.issues
    assert result.entry.issues["push_rejected_entry"]["is_fixable"] is True
    assert result.entry.issues["push_rejected_entry"]["data"] == {"entry_id": "entry"}


def test_a_repair_from_an_earlier_run_is_deleted(monkeypatch) -> None:
    result = run_setup(monkeypatch, announced={WASHER: "192.0.2.41"})
    assert "push_rejected_entry" not in result.entry.issues


def test_removing_the_entry_forgets_the_trust(monkeypatch, stored_addresses) -> None:
    stored_addresses[TRUST_KEY] = [WASHER]
    monkeypatch.setattr(miele_lan.ir, "async_delete_issue", lambda *args: None)
    entry = SimpleNamespace(
        entry_id="entry", data={"flow_kind": "local"}, options={},
    )

    asyncio.run(miele_lan.async_remove_entry(SimpleNamespace(data={}), entry))

    assert TRUST_KEY not in stored_addresses


# ------------------------------------------------------------ the repair's fix
@pytest.fixture
def confirmed(monkeypatch):
    """Home Assistant's own confirm step, which needs a running HA, stubbed."""
    async def confirm(self, user_input=None):
        return {"type": "create_entry"}

    monkeypatch.setattr(repairs.ConfirmRepairFlow, "async_step_confirm", confirm)


@pytest.mark.asyncio
async def test_the_fix_forgets_the_trust_of_a_loaded_entry(confirmed) -> None:
    changes = []
    trust = PushTrust(trusted={WASHER}, on_change=changes.append)
    entry = SimpleNamespace(runtime_data=SimpleNamespace(listener=SimpleNamespace(trust=trust)))
    flow = await repairs.async_create_fix_flow(None, "push_rejected_entry", {"entry_id": "entry"})
    flow.hass = SimpleNamespace(
        config_entries=SimpleNamespace(async_get_entry={"entry": entry}.get)
    )

    result = await flow.async_step_confirm({})

    assert result["type"] == "create_entry"
    assert changes == [frozenset()]
    assert trust.trusted == frozenset()


@pytest.mark.asyncio
async def test_the_fix_forgets_the_stored_trust_of_an_entry_not_loaded(
    confirmed, stored_addresses,
) -> None:
    stored_addresses[TRUST_KEY] = [WASHER]
    # Without data, the entry id comes from the issue id.
    flow = await repairs.async_create_fix_flow(None, "push_rejected_entry", None)
    flow.hass = SimpleNamespace(config_entries=SimpleNamespace(async_get_entry=lambda _: None))

    await flow.async_step_confirm({})

    assert TRUST_KEY not in stored_addresses


@pytest.mark.asyncio
async def test_opening_the_fix_changes_nothing(confirmed) -> None:
    changes = []
    trust = PushTrust(trusted={WASHER}, on_change=changes.append)
    entry = SimpleNamespace(runtime_data=SimpleNamespace(listener=SimpleNamespace(trust=trust)))
    flow = await repairs.async_create_fix_flow(None, "push_rejected_entry", {"entry_id": "entry"})
    flow.hass = SimpleNamespace(
        config_entries=SimpleNamespace(async_get_entry={"entry": entry}.get)
    )

    await flow.async_step_confirm(None)

    assert changes == []
