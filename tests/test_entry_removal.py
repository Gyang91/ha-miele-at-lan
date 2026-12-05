"""Entry removal gives up on an appliance that does not answer.

Removal used to walk all 63 `/Subscriptions/` slots even when the appliance
did not answer, waiting out a 6 s timeout per slot while Home Assistant
waited for the removal.
"""

import asyncio
from types import SimpleNamespace
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from custom_components.miele_lan.transport import (  # noqa: E402
    NetworkConnectionError,
    NetworkTimeoutError,
    ResponseError,
)

import custom_components.miele_lan as integration  # noqa: E402
from custom_components.miele_lan.const import (  # noqa: E402
    CONF_GROUP_ID,
    CONF_GROUP_KEY,
    CONF_HA_FAB,
    CONF_STATIC_IPS,
)
from custom_components.miele_lan.enrollment import (  # noqa: E402
    SUBSCRIPTION_SLOTS,
    delete_subscriptions,
)

FAB = "000123456789"
HA_FAB = "000999000001"
OURS = f"http://Miele-x.local.:18082/Devices/{HA_FAB}/State".encode()
OTHER = b"Cloud"


class _Raw:
    """Fake signed transport: slot number -> body, or an exception to raise."""

    def __init__(self, slots=None, *, put=None, get_error=None, delete_error=None):
        self.slots = slots or {}
        self.put = put
        self.get_error = get_error
        self.delete_error = delete_error
        self.calls: list[tuple[str, str]] = []

    async def request(self, method, resource, **_kwargs):
        self.calls.append((method, resource))
        if method == "PUT":
            if self.put:
                raise self.put
            return 204, b""
        n = int(resource.strip("/").rsplit("/", 1)[1])
        if method == "DELETE":
            if self.delete_error:
                raise self.delete_error
            return 204, b""
        if self.get_error and n in self.get_error:
            raise self.get_error[n]
        if n in self.slots:
            return 200, self.slots[n]
        return 404, b""


def _deletes(raw: _Raw) -> list[str]:
    return [resource for method, resource in raw.calls if method == "DELETE"]


# ------------------------------------------------------------ the slot walk
def test_walk_deletes_only_matching_slots_and_covers_every_slot() -> None:
    raw = _Raw({2: OURS, 5: OTHER, 40: OURS})

    deleted = asyncio.run(
        delete_subscriptions(raw, FAB, lambda callback: HA_FAB in callback)
    )

    assert deleted == 2
    assert _deletes(raw) == ["/Subscriptions/2/", "/Subscriptions/40/"]
    gets = [r for m, r in raw.calls if m == "GET"]
    assert len(gets) == SUBSCRIPTION_SLOTS


@pytest.mark.parametrize(
    "error", [NetworkTimeoutError("timed out"), NetworkConnectionError("refused")]
)
def test_walk_stops_at_the_first_transport_error(error) -> None:
    raw = _Raw(get_error={1: error})

    with pytest.raises(type(error)):
        asyncio.run(delete_subscriptions(raw, FAB, lambda _: True))

    assert raw.calls == [("GET", "/Subscriptions/1/")]


def test_walk_skips_a_slot_the_appliance_answers_with_an_error() -> None:
    raw = _Raw({3: OURS}, get_error={2: ResponseError(500, "boom")})

    deleted = asyncio.run(
        delete_subscriptions(raw, FAB, lambda callback: HA_FAB in callback)
    )

    assert deleted == 1
    assert _deletes(raw) == ["/Subscriptions/3/"]


def test_walk_with_max_misses_ends_after_that_many_empty_slots() -> None:
    raw = _Raw({1: OURS, 30: OURS})

    deleted = asyncio.run(
        delete_subscriptions(raw, FAB, lambda _: True, max_misses=16)
    )

    assert deleted == 1
    assert raw.calls[-1] == ("GET", "/Subscriptions/17/")


# ------------------------------------------------------------ entry removal
class _Client:
    def __init__(self, raw: _Raw) -> None:
        self.raw = raw

    async def request(self, *args, **kwargs):
        return await self.raw.request(*args, **kwargs)

    async def __aenter__(self):
        return self

    async def __aexit__(self, *_exc):
        return None


class _Entry:
    entry_id = "entry"

    def __init__(self, static_ips: dict[str, str]) -> None:
        self.data = {
            "flow_kind": "cloud",
            CONF_GROUP_ID: "00" * 8,
            CONF_GROUP_KEY: "00" * 64,
            CONF_HA_FAB: HA_FAB,
            CONF_STATIC_IPS: static_ips,
        }
        self.options = {}


def _remove(monkeypatch, raws: dict[str, _Raw]) -> None:
    monkeypatch.setattr(
        integration.MieleLanClient,
        "from_hex",
        classmethod(lambda cls, ip, *_a, **_k: _Client(raws[ip])),
    )
    monkeypatch.setattr(integration.ir, "async_delete_issue", lambda *a, **k: None)
    entry = _Entry({f"{i:012d}": ip for i, ip in enumerate(raws)})
    asyncio.run(integration.async_remove_entry(SimpleNamespace(data={}), entry))


def test_removal_gives_up_on_an_appliance_that_does_not_answer(monkeypatch) -> None:
    offline = _Raw(put=NetworkTimeoutError("timed out"))
    online = _Raw({4: OURS})

    _remove(monkeypatch, {"192.0.2.1": offline, "192.0.2.2": online})

    assert len(offline.calls) == 1
    assert _deletes(online) == ["/Subscriptions/4/"]


def test_removal_stops_walking_when_an_appliance_drops_off(monkeypatch) -> None:
    raw = _Raw({1: OURS}, get_error={2: NetworkConnectionError("reset")})

    _remove(monkeypatch, {"192.0.2.1": raw})

    assert raw.calls == [
        ("PUT", f"/Devices/000000000000/SuperVision/{HA_FAB}"),
        ("GET", "/Subscriptions/"),
        ("GET", "/Subscriptions/1/"),
        ("DELETE", "/Subscriptions/1/"),
        ("GET", "/Subscriptions/2/"),
    ]


def test_setup_cleanup_never_touches_the_miele_app_or_other_appliances(monkeypatch) -> None:
    """Runs on every start: it may only remove another Home Assistant's slots.

    The Miele app's own subscription ("Cloud") and an appliance's
    subscriptions to its peers must survive, or the app and Miele's
    appliance-to-appliance features stop getting updates.
    """
    from custom_components.miele_lan import enrollment

    cloud = b'{"Callback":"Cloud","Resource":"/State"}'
    peer = b'{"Callback":"http://Miele-0011.local.:80/Devices/000123456700/State"}'
    ours = f'{{"Callback":"http://ha.local.:18082/Devices/{HA_FAB}/SuperVision/{FAB}/State"}}'.encode()
    old_ha = b'{"Callback":"http://ha.local.:18082/Devices/000999000777/SuperVision/x/State"}'
    raw = _Raw({1: cloud, 2: peer, 3: ours, 4: old_ha})
    monkeypatch.setattr(
        enrollment.MieleLanClient, "from_hex", classmethod(lambda cls, *a, **k: _Client(raw))
    )

    deleted = asyncio.run(
        enrollment.cleanup_stale_subscriptions(
            host_ip="192.0.2.1", fab=FAB, group_id_hex="00" * 8,
            group_key_hex="00" * 64, our_ha_fab=HA_FAB,
        )
    )

    assert deleted == 1
    assert _deletes(raw) == ["/Subscriptions/4/"]
