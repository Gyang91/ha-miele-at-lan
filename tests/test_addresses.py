"""Where each appliance is reached: one place, kept across restarts."""

import asyncio
from types import MappingProxyType, SimpleNamespace

from custom_components.miele_lan.enrollment_report import issue_id
from custom_components.miele_lan.addresses import (
    RememberedAddresses,
    address_source,
    addresses_for_removal,
    addresses_for_setup,
    configured_addresses,
)

from .conftest import remembered_key
from .setup_harness import DRYER, ENTRY, WASHER, run_setup

OLD = "192.0.2.20"
NEW = "192.0.2.30"
PINNED = "192.0.2.40"
DRYER_IP = "192.0.2.21"


# ------------------------------------------------------------ the rules
def test_what_the_appliance_announces_now_wins() -> None:
    assert addresses_for_setup(
        discovered={WASHER: NEW}, configured={WASHER: PINNED}, remembered={WASHER: OLD}
    ) == {WASHER: NEW}


def test_a_pinned_address_beats_a_remembered_one() -> None:
    """Changing a pin must always take effect, even when mDNS misses."""
    assert addresses_for_setup(
        discovered={}, configured={WASHER: PINNED}, remembered={WASHER: OLD}
    ) == {WASHER: PINNED}


def test_the_remembered_address_fills_in_what_mdns_missed() -> None:
    assert addresses_for_setup(
        discovered={DRYER: DRYER_IP}, configured={}, remembered={WASHER: OLD}
    ) == {WASHER: OLD, DRYER: DRYER_IP}


def test_removal_prefers_the_address_last_reached() -> None:
    assert addresses_for_removal(
        configured={WASHER: PINNED}, remembered={WASHER: OLD}
    ) == {WASHER: OLD}


def test_the_source_is_named() -> None:
    assert address_source(WASHER, discovered={WASHER: NEW}, configured={}) == "discovered"
    assert address_source(WASHER, discovered={}, configured={WASHER: PINNED}) == "configured"
    assert address_source(WASHER, discovered={}, configured={}) == "remembered"


def test_configured_addresses_layer_options_over_setup_data() -> None:
    entry = SimpleNamespace(
        data={"static_ips": {WASHER: OLD, DRYER: DRYER_IP}},
        options=MappingProxyType({"static_ips": {WASHER: PINNED}}),
    )
    assert configured_addresses(entry) == {WASHER: PINNED, DRYER: DRYER_IP}


# ------------------------------------------------------------ the store
def test_remembered_addresses_survive_a_restart(stored_addresses) -> None:
    async def run():
        first = RememberedAddresses(None, ENTRY)
        assert await first.async_load() == {}
        await first.async_remember({WASHER: OLD})
        # A restart: a new instance reads what the old one stored.
        second = RememberedAddresses(None, ENTRY)
        return await second.async_load()

    assert asyncio.run(run()) == {WASHER: OLD}


def test_remembering_merges_and_writes_only_on_a_change(stored_addresses) -> None:
    writes = []

    async def run():
        book = RememberedAddresses(None, ENTRY)
        await book.async_load()
        original = book._store.async_save

        async def counting_save(data):
            writes.append(dict(data))
            await original(data)

        book._store.async_save = counting_save
        await book.async_remember({WASHER: OLD})
        await book.async_remember({WASHER: OLD})  # unchanged: no write
        await book.async_remember({DRYER: DRYER_IP})  # the washer is kept

    asyncio.run(run())
    assert writes == [{WASHER: OLD}, {WASHER: OLD, DRYER: DRYER_IP}]


# --------------------------------------------- real setup, end to end
def test_an_appliance_mdns_misses_is_set_up_at_its_remembered_address(
    monkeypatch, stored_addresses
) -> None:
    """The case seen on a running EK057 washer after a restart."""
    stored_addresses[remembered_key(ENTRY)] = {WASHER: OLD, DRYER: DRYER_IP}

    result = run_setup(monkeypatch, announced={DRYER: DRYER_IP})

    assert result.tried[WASHER] == OLD
    assert set(result.entry.runtime_data.coordinators) == {WASHER, DRYER}
    assert result.entry.runtime_data.address_sources == {
        WASHER: "remembered",
        DRYER: "discovered",
    }
    assert result.entry.issues == {}
    assert result.entry.background_tasks == ["miele_lan_stale_subscription_cleanup"]


def test_an_appliance_that_moved_is_set_up_where_it_is_now(
    monkeypatch, stored_addresses
) -> None:
    stored_addresses[remembered_key(ENTRY)] = {WASHER: OLD, DRYER: DRYER_IP}

    result = run_setup(monkeypatch, announced={WASHER: NEW, DRYER: DRYER_IP})

    assert result.tried[WASHER] == NEW
    # ...and the new address replaces the old one for the next restart.
    assert stored_addresses[remembered_key(ENTRY)] == {WASHER: NEW, DRYER: DRYER_IP}


def test_a_first_setup_remembers_every_address_it_reached(
    monkeypatch, stored_addresses
) -> None:
    run_setup(monkeypatch, announced={WASHER: OLD, DRYER: DRYER_IP})

    assert stored_addresses[remembered_key(ENTRY)] == {WASHER: OLD, DRYER: DRYER_IP}


def test_a_pinned_address_is_used_over_a_remembered_one(
    monkeypatch, stored_addresses
) -> None:
    stored_addresses[remembered_key(ENTRY)] = {WASHER: OLD}

    result = run_setup(
        monkeypatch, announced={DRYER: DRYER_IP}, configured={WASHER: PINNED}
    )

    assert result.tried[WASHER] == PINNED
    assert result.entry.runtime_data.address_sources[WASHER] == "configured"


def test_without_any_address_the_appliance_is_still_reported_missing(
    monkeypatch, stored_addresses
) -> None:
    """Unchanged: the repair and the recovery watcher still cover this case."""
    result = run_setup(monkeypatch, announced={DRYER: DRYER_IP})

    assert result.tried[WASHER] is None
    assert issue_id("entry", WASHER) in result.entry.issues
    assert result.watched == {WASHER: None}

