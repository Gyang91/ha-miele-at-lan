"""Removing the integration cleans up on the appliances it was enrolled on.

A household found over mDNS has no configured address, so setup remembers
where each appliance was enrolled (addresses.py, kept across restarts) and
`async_remove_entry` uses that, then forgets it.
"""
import asyncio
import json
import logging
from types import MappingProxyType, SimpleNamespace

import pytest

import custom_components.miele_lan as miele_lan
from custom_components.miele_lan.enrollment_report import issue_ids
from .conftest import remembered_key
from custom_components.miele_lan.transport import NetworkTimeoutError

HA_FAB = "000999123456"
FAB = "000000000001"
OTHER_HA_FAB = "000999654321"


class _Raw:
    def __init__(self, slots: dict[int, str]) -> None:
        self.slots = slots
        self.calls: list[tuple[str, str]] = []

    async def request(self, method, resource, **kwargs):
        self.calls.append((method, resource))
        if method == "GET" and resource == "/Subscriptions/":
            listing = {str(n): {"href": f"{n}/"} for n in self.slots}
            return 200, json.dumps(listing).encode()
        if method == "GET":
            n = int(resource.strip("/").split("/")[-1])
            if n in self.slots:
                return 200, self.slots[n].encode()
            return 404, b""
        return 204, b""


SLOTS = {
    1: '{"Callback":"Cloud"}',
    2: f'{{"Callback":"http://ha.local.:18082/Devices/{HA_FAB}/SuperVision/{FAB}/State/"}}',
    3: f'{{"Callback":"http://x.local.:18082/Devices/{OTHER_HA_FAB}/SuperVision/{FAB}/State/"}}',
    4: '{"Callback":"http://Miele-x.local.:80/Devices/000000000002/SuperVision/1/State/"}',
    5: f'{{"Callback":"http://ha.local.:18082/Devices/{HA_FAB}/SuperVision/{FAB}/Ident/"}}',
}


@pytest.fixture
def clients(monkeypatch):
    created: list[tuple[str, str, _Raw]] = []
    slots = dict(SLOTS)

    class _Client:
        def __init__(self, raw: _Raw) -> None:
            self.raw = raw

        async def request(self, *args, **kwargs):
            return await self.raw.request(*args, **kwargs)

        async def __aenter__(self):
            return self

        async def __aexit__(self, *exc):
            return None

    def _from_hex(ip, group_id, group_key, fab, timeout):
        raw = _Raw(slots)
        created.append((ip, fab, raw))
        return _Client(raw)

    monkeypatch.setattr(miele_lan.MieleLanClient, "from_hex", staticmethod(_from_hex))
    monkeypatch.setattr(miele_lan.ir, "async_delete_issue", lambda *args: None)
    return created


def _entry(static_ips: dict[str, str] | None = None, flow_kind: str = "cloud"):
    return SimpleNamespace(
        entry_id="entry",
        data={
            "flow_kind": flow_kind,
            "group_id": "AA" * 8,
            "group_key": "BB" * 64,
            "ha_fab": HA_FAB,
        },
        options=MappingProxyType({"static_ips": static_ips} if static_ips else {}),
    )


@pytest.fixture
def remember(stored_addresses):
    """Store where setup last reached each appliance of the "entry" entry."""

    def _remember(addresses: dict[str, str]) -> None:
        stored_addresses[remembered_key("entry")] = dict(addresses)

    return _remember


def _hass():
    return SimpleNamespace(data={})


def test_mdns_household_is_cleaned_up_at_the_enrolled_address(
    clients, remember, stored_addresses
) -> None:
    remember({FAB: "192.0.2.10"})
    asyncio.run(miele_lan.async_remove_entry(_hass(), _entry()))

    assert [(ip, fab) for ip, fab, _ in clients] == [("192.0.2.10", FAB)]
    calls = clients[0][2].calls
    assert ("PUT", f"/Devices/{FAB}/SuperVision/{HA_FAB}") in calls
    assert [r for m, r in calls if m == "DELETE"] == ["/Subscriptions/2/", "/Subscriptions/5/"]
    # ...and the remembered addresses are deleted with the entry.
    assert stored_addresses == {}


def test_enrolled_address_wins_over_a_configured_one(clients, remember) -> None:
    remember({FAB: "192.0.2.10"})
    asyncio.run(miele_lan.async_remove_entry(_hass(), _entry({FAB: "192.0.2.99"})))
    assert [(ip, fab) for ip, fab, _ in clients] == [("192.0.2.10", FAB)]


def test_entry_that_never_loaded_falls_back_to_configured_addresses(clients) -> None:
    asyncio.run(miele_lan.async_remove_entry(_hass(), _entry({FAB: "192.0.2.99"})))
    assert [(ip, fab) for ip, fab, _ in clients] == [("192.0.2.99", FAB)]


def test_nothing_is_contacted_without_any_known_address(clients) -> None:
    asyncio.run(miele_lan.async_remove_entry(_hass(), _entry()))
    assert clients == []


def test_manual_entry_contacts_nothing(clients, remember, stored_addresses) -> None:
    remember({FAB: "192.0.2.10"})
    asyncio.run(miele_lan.async_remove_entry(_hass(), _entry(flow_kind="manual")))
    assert clients == []
    assert stored_addresses == {}


def test_removing_the_entry_deletes_every_appliance_issue(
    clients, remember, stored_addresses, monkeypatch
) -> None:
    deleted: list[str] = []
    monkeypatch.setattr(
        miele_lan.ir, "async_delete_issue", lambda hass, domain, issue_id: deleted.append(issue_id),
    )
    remember({FAB: "192.0.2.10"})
    entry = _entry(static_ips={"000000000003": "192.0.2.30"})
    entry.data["devices"] = [{"fabNr": "000000000002"}]

    asyncio.run(miele_lan.async_remove_entry(_hass(), entry))

    assert sorted(deleted) == sorted([
        "unenrolled_devices_entry",
        "push_rejected_entry",
        *issue_ids("entry", FAB),
        *issue_ids("entry", "000000000002"),
        *issue_ids("entry", "000000000003"),
    ])


def test_removal_reads_the_listing_and_only_the_listed_slots(clients, remember) -> None:
    remember({FAB: "192.0.2.10"})
    asyncio.run(miele_lan.async_remove_entry(_hass(), _entry()))

    calls = clients[0][2].calls
    assert calls == [
        ("PUT", f"/Devices/{FAB}/SuperVision/{HA_FAB}"),
        ("GET", "/Subscriptions/"),
        ("GET", "/Subscriptions/1/"),
        ("GET", "/Subscriptions/2/"),
        ("DELETE", "/Subscriptions/2/"),
        ("GET", "/Subscriptions/3/"),
        ("GET", "/Subscriptions/4/"),
        ("GET", "/Subscriptions/5/"),
        ("DELETE", "/Subscriptions/5/"),
    ]


def test_removal_leaves_other_installs_and_peers_alone(clients, remember) -> None:
    remember({FAB: "192.0.2.10"})
    asyncio.run(miele_lan.async_remove_entry(_hass(), _entry()))

    deleted = {r for m, r in clients[0][2].calls if m == "DELETE"}
    assert deleted == {"/Subscriptions/2/", "/Subscriptions/5/"}


def test_removal_deletes_our_slots_when_the_withdrawal_is_refused(clients, remember, monkeypatch) -> None:
    answer = _Raw.request

    async def _refusing(self, method, resource, **kwargs):
        if method == "PUT":
            self.calls.append((method, resource))
            raise RuntimeError("HTTP 500")
        return await answer(self, method, resource, **kwargs)

    monkeypatch.setattr(_Raw, "request", _refusing)
    remember({FAB: "192.0.2.10"})
    asyncio.run(miele_lan.async_remove_entry(_hass(), _entry()))

    deleted = [r for m, r in clients[0][2].calls if m == "DELETE"]
    assert deleted == ["/Subscriptions/2/", "/Subscriptions/5/"]


def test_removal_gives_up_on_an_appliance_that_times_out(clients, remember, monkeypatch, caplog) -> None:
    async def _silent(self, method, resource, **kwargs):
        self.calls.append((method, resource))
        raise NetworkTimeoutError("")

    monkeypatch.setattr(_Raw, "request", _silent)
    caplog.set_level(logging.DEBUG)
    remember({FAB: "192.0.2.10"})
    asyncio.run(miele_lan.async_remove_entry(_hass(), _entry()))

    assert clients[0][2].calls == [("PUT", f"/Devices/{FAB}/SuperVision/{HA_FAB}")]
    # Nothing retries a removal, so the fork says what was left behind.
    warnings = [r.getMessage() for r in caplog.records if r.levelno >= logging.WARNING]
    assert len(warnings) == 1 and "left in place" in warnings[0]


def test_removal_cleans_up_appliances_concurrently(clients, remember, monkeypatch) -> None:
    in_flight = 0
    peak = 0

    async def _slow(self, method, resource, **kwargs):
        nonlocal in_flight, peak
        self.calls.append((method, resource))
        in_flight += 1
        peak = max(peak, in_flight)
        await asyncio.sleep(0.01)
        in_flight -= 1
        raise NetworkTimeoutError("")

    monkeypatch.setattr(_Raw, "request", _slow)
    hosts = {FAB: "192.0.2.10", "000000000002": "192.0.2.20"}
    remember(hosts)
    asyncio.run(miele_lan.async_remove_entry(_hass(), _entry()))

    assert sorted(fab for _, fab, _ in clients) == sorted(hosts)
    assert peak == 2
