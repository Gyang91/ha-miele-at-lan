"""The dump services leave serial numbers out of what they return: their
result is meant to be pasted into a public issue. Ported from upstream
6634716, for the fork's allow-listed resources."""
import json
import struct
from types import SimpleNamespace

import pytest
from homeassistant.exceptions import HomeAssistantError

from custom_components.miele_lan import services
from custom_components.miele_lan.const import DOMAIN
from custom_components.miele_lan.dop2 import _walk_fields
from custom_components.miele_lan.dop2_dump import redact_serials
from custom_components.miele_lan.services import (
    ATTR_ATTRIBUTE,
    ATTR_DEVICE_ID,
    ATTR_RESOURCE,
    ATTR_UNIT,
    DUMP_DOP2_LEAF_SCHEMA,
    _async_dump_dop2_leaf,
    _async_dump_rest_resource,
    _known_serials,
)
from custom_components.miele_lan.transport import ParseError

ROUTE_FAB = "000999000001"
XKM_FAB = "000000000002"
PEER_FAB = "000999000003"
UNLOADED_FAB = "000999000004"
IDENT_BODY = (
    '{"DeviceType":1,"DeviceName":"","ProtocolVersion":4,'
    '"DeviceIdentLabel":{"FabNumber":"000999000001","FabIndex":"21",'
    '"TechType":"H7860BP","MatNumber":"11231710","SWIDs":[1,2]},'
    '"XKMIdentLabel":{"TechType":"EK057","FabNumber":"000000000002",'
    '"ReleaseVersion":"31.17"}}'
).encode()
SUPERVISION_BODY = (
    b'{"Enabled":true,"ErrorOnly":false,'
    b'"000111222333":{"href":"000111222333/"},"000444555666":{"href":"000444555666/"}}'
)
NO_SERIAL_BODIES = {
    "State": b'{"Status":1,"ProgramID":0,"RemainingTime":[0,0],"Light":2}',
    "State.ExtendedState": b'{"ExtendedState":"000102030405060708090a0b0c0d0e0f"}',
    "Ident": b"",
}
IDENTS = [
    {"fab_number": ROUTE_FAB, "xkm_fab_number": XKM_FAB},
    {"fab_number": ROUTE_FAB, "xkm_fab_number": ""},
    {},
]


def _offsets_of(body: bytes, *serials: str) -> list[int]:
    offsets: list[int] = []
    for serial in serials:
        start = body.find(serial.encode())
        while start != -1:
            offsets.extend(range(start, start + len(serial)))
            start = body.find(serial.encode(), start + 1)
    return sorted(offsets)


def _changed_offsets(before: bytes, after: bytes) -> list[int]:
    assert len(after) == len(before)
    return [i for i, (a, b) in enumerate(zip(before, after)) if a != b]


def test_ident_has_both_fab_numbers_replaced_in_place() -> None:
    redacted = redact_serials(IDENT_BODY, {ROUTE_FAB, XKM_FAB})
    assert _changed_offsets(IDENT_BODY, redacted) == _offsets_of(IDENT_BODY, ROUTE_FAB, XKM_FAB)
    parsed, original = json.loads(redacted), json.loads(IDENT_BODY)
    original["DeviceIdentLabel"]["FabNumber"] = "X" * 12
    original["XKMIdentLabel"]["FabNumber"] = "X" * 12
    assert parsed == original


@pytest.mark.parametrize("serials", [set(), {ROUTE_FAB}, {"", ROUTE_FAB}])
def test_fab_numbers_the_caller_does_not_know_are_taken_from_the_body(serials) -> None:
    redacted = redact_serials(IDENT_BODY, serials)
    assert ROUTE_FAB.encode() not in redacted and XKM_FAB.encode() not in redacted


def test_every_fab_in_a_supervision_roster_is_replaced() -> None:
    redacted = redact_serials(SUPERVISION_BODY, set())
    assert b"000111222333" not in redacted and b"000444555666" not in redacted
    assert len(redacted) == len(SUPERVISION_BODY)
    assert json.loads(redacted)["Enabled"] is True


@pytest.mark.parametrize("serials", [set(), {""}, {ROUTE_FAB, XKM_FAB, PEER_FAB}])
@pytest.mark.parametrize("body", [*NO_SERIAL_BODIES.values(), b'{"FabNumber":""}'])
def test_a_body_without_serial_is_unchanged(body, serials) -> None:
    assert redact_serials(body, serials) == body


def test_short_digit_strings_are_left_alone() -> None:
    body = b'{"MatNumber":"11487200","SWIDs":[1,2],"ReleaseVersion":"03.69"}'
    assert redact_serials(body, set()) == body


def test_a_short_fab_number_is_replaced_in_place_and_never_globally() -> None:
    body = b'{"Status":1,"FabNumber":"1","Light":1,"Ids":[11,1]}'
    assert redact_serials(body, {"1", ROUTE_FAB}) == (
        b'{"Status":1,"FabNumber":"X","Light":1,"Ids":[11,1]}'
    )


# ------------------------------------------------------------------ services
class _Client:
    def __init__(self, status: int, body: bytes) -> None:
        self.status, self.body = status, body
        self.requests: list[tuple[str, str]] = []

    async def request(self, method: str, resource: str, **kwargs):
        self.requests.append((method, resource))
        return self.status, self.body


def _hass(*coordinators: dict):
    entries = [
        SimpleNamespace(
            runtime_data=SimpleNamespace(coordinators=coords),
            data={"devices": [{"fabNr": UNLOADED_FAB, "deviceType": 7}]},
        )
        for coords in coordinators
    ]

    def async_loaded_entries(domain: str) -> list:
        assert domain == DOMAIN
        return entries

    return SimpleNamespace(
        data={}, config_entries=SimpleNamespace(async_loaded_entries=async_loaded_entries)
    )


def _call(monkeypatch, data: dict, body: bytes, ident: dict, status: int = 200):
    client = _Client(status, body)
    coordinator = SimpleNamespace(data=SimpleNamespace(ident=ident), client=client)
    hass = _hass({ROUTE_FAB: coordinator}, {PEER_FAB: SimpleNamespace()})
    device = SimpleNamespace(identifiers={(DOMAIN, ROUTE_FAB)})
    registry = SimpleNamespace(async_get=lambda device_id: device)
    monkeypatch.setattr(services, "dr", SimpleNamespace(async_get=lambda _hass: registry))
    return SimpleNamespace(hass=hass, data={ATTR_DEVICE_ID: "abc123", **data}), client


@pytest.mark.asyncio
@pytest.mark.parametrize("ident", IDENTS, ids=["full", "no-xkm", "empty"])
async def test_dump_rest_resource_returns_ident_without_serials(monkeypatch, ident) -> None:
    call, client = _call(monkeypatch, {ATTR_RESOURCE: "Ident"}, IDENT_BODY, ident)
    response = await _async_dump_rest_resource(call)

    assert client.requests == [("GET", f"/Devices/{ROUTE_FAB}/Ident")]
    dumped = json.dumps(response)
    for serial in (ROUTE_FAB, XKM_FAB):
        assert serial not in dumped
        assert serial.encode().hex() not in dumped
    expected = IDENT_BODY.replace(ROUTE_FAB.encode(), b"X" * 12).replace(
        XKM_FAB.encode(), b"X" * 12
    )
    assert response["length"] == len(IDENT_BODY)
    assert bytes.fromhex(response["hex"]) == expected
    assert json.loads(response["text"]) == json.loads(expected)


@pytest.mark.asyncio
@pytest.mark.parametrize(("resource", "body"), NO_SERIAL_BODIES.items())
@pytest.mark.parametrize("status", [200, 404])
async def test_dump_rest_resource_without_serial_is_unchanged(
    monkeypatch, resource, body, status
) -> None:
    call, _ = _call(monkeypatch, {ATTR_RESOURCE: resource}, body, IDENTS[0], status)
    assert await _async_dump_rest_resource(call) == {
        "resource": resource,
        "status": status,
        "length": len(body),
        "hex": body.hex(),
        "text": body.decode("utf-8", errors="replace"),
    }


def _dop2_14_1566(*strings: bytes) -> bytes:
    fields = b"".join(
        struct.pack(">HBH", idx, 0x20, len(value)) + value
        for idx, value in enumerate(strings, start=1)
    )
    header = struct.pack(">HHHHH", 10 + len(fields), 14, 1566, 0, len(strings))
    return header + struct.pack(">H", len(strings)) + fields


@pytest.mark.asyncio
async def test_dump_dop2_leaf_redacts_a_known_fab_in_a_string_field(monkeypatch) -> None:
    body = _dop2_14_1566(b"SN-DUMMY", XKM_FAB.encode())
    assert _walk_fields(body, 12, 2)[0][2] == (0x20, XKM_FAB)
    data = DUMP_DOP2_LEAF_SCHEMA({ATTR_DEVICE_ID: "abc123", ATTR_UNIT: 14, ATTR_ATTRIBUTE: 1566})
    call, client = _call(monkeypatch, data, body, IDENTS[0])
    response = await _async_dump_dop2_leaf(call)

    assert client.requests == [("GET", f"/Devices/{ROUTE_FAB}/DOP2/14/1566?idx1=0&idx2=0")]
    assert response["length"] == len(body)
    assert bytes.fromhex(response["hex"]) == body.replace(XKM_FAB.encode(), b"X" * 12)


def test_known_serials_include_appliances_that_did_not_set_up() -> None:
    coordinator = SimpleNamespace(data=SimpleNamespace(ident={}))
    hass = _hass({ROUTE_FAB: coordinator})
    assert UNLOADED_FAB in _known_serials(hass, ROUTE_FAB, coordinator)


@pytest.mark.asyncio
@pytest.mark.parametrize("dump", ["rest", "dop2"])
async def test_a_decrypt_error_does_not_name_the_serial(monkeypatch, dump) -> None:
    data = (
        {ATTR_RESOURCE: "Ident"}
        if dump == "rest"
        else DUMP_DOP2_LEAF_SCHEMA({ATTR_DEVICE_ID: "abc123", ATTR_UNIT: 2, ATTR_ATTRIBUTE: 1585})
    )
    call, client = _call(monkeypatch, data, b"", {})

    async def fail(method, resource, **kwargs):
        raise ParseError(f"Could not decrypt the answer for {resource}")

    client.request = fail
    handler = _async_dump_rest_resource if dump == "rest" else _async_dump_dop2_leaf
    with pytest.raises(HomeAssistantError) as err:
        await handler(call)
    assert ROUTE_FAB not in str(err.value)
