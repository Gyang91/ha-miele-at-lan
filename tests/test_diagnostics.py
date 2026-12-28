"""Download diagnostics: what an appliance reports, with every secret removed.

Built on real coordinators (`new_coordinator`), so `data.ident` is the flat
dict `_fetch_full_ident` produces, not an appliance's raw /Ident.
"""

import json
from pathlib import Path
from types import SimpleNamespace

import pytest

from custom_components.miele_lan import diagnostics
from custom_components.miele_lan.const import MieleAppliance
from custom_components.miele_lan.coordinator import LEAF_MAX_MISSES
from custom_components.miele_lan.dop2 import parse_global_device_context
from custom_components.miele_lan.enrollment_report import issue_id
from tests.test_push_signature import GROUP_ID, GROUP_KEY, _listener, _signed_push, PATH

FIXTURES = Path(__file__).parent / "fixtures"
WASHER_FAB = "000000000042"
WASHER_XKM_FAB = "000123"
OVEN_FAB = "000000000077"
HA_FAB = "000999000001"


def _ident(fab: str, xkm_fab: str, device_type: MieleAppliance, tech: str, protocol: int,
           name: str) -> dict:
    """`data.ident` as _fetch_full_ident fills it."""
    return {
        "tech_type": tech,
        "fab_number": fab,
        "device_type": str(int(device_type)),
        "device_name": name,
        "mat_number": "12345678",
        "fab_index": "64",
        "xkm_tech_type": "EK057",
        "xkm_fab_number": xkm_fab,
        "xkm_release_version": "08.37",
        "protocol_version": protocol,
    }


def _wmv960(new_coordinator):
    # WMV960 on protocol 2, with the 67-byte ExtendedState it really sends
    # (tests/fixtures/wmv960_washer.json).
    extended = json.loads((FIXTURES / "wmv960_washer.json").read_text())[0]["ExtendedState"]
    return new_coordinator(
        None, WASHER_FAB, publish=True,
        ident=_ident(WASHER_FAB, WASHER_XKM_FAB, MieleAppliance.WASHING_MACHINE,
                     "WMV960", 2, "Upstairs washer"),
        state={"Status": 5, "ExtendedState": extended},
    )


def _oven(new_coordinator):
    return new_coordinator(
        None, OVEN_FAB, publish=True,
        ident=_ident(OVEN_FAB, "000456", MieleAppliance.OVEN, "H6800BMX", 4, "Kitchen oven"),
        state={"Status": 1},
    )


def _entry(coordinators: dict, listener=None) -> SimpleNamespace:
    return SimpleNamespace(
        data={
            "group_key": GROUP_KEY, "group_id": GROUP_ID, "ha_fab": HA_FAB,
            "static_ips": {WASHER_FAB: "192.0.2.20"}, "flow_kind": "cloud",
            "devices": [{"fabNr": WASHER_FAB}],
        },
        options={"static_ips": {WASHER_FAB: "192.0.2.20"}},
        runtime_data=SimpleNamespace(
            coordinators=coordinators, listener=listener,
            address_sources={WASHER_FAB: "configured", OVEN_FAB: "discovered"},
        ),
    )


async def _diagnostics(entry) -> dict:
    return await diagnostics.async_get_config_entry_diagnostics(None, entry)


@pytest.mark.asyncio
async def test_diagnostics_show_the_protocol_and_hide_every_secret(new_coordinator) -> None:
    washer = _wmv960(new_coordinator)
    listener = _listener()
    headers, body, sig = _signed_push()
    request = SimpleNamespace(
        method="PUT", path=PATH, path_qs=PATH, headers=headers,
        match_info={"peerfab": WASHER_FAB},
    )
    listener._record_signature(request, headers, body, sig)
    listener._record_signature(request, {**headers, "Date": "x"}, body, sig)

    result = await _diagnostics(_entry({WASHER_FAB: washer}, listener))

    (appliance,) = result["appliances"]
    assert appliance["device_type"] == "WASHING_MACHINE"
    assert appliance["protocol_version"] == 2
    assert appliance["ident"]["tech_type"] == "WMV960"
    assert appliance["ident"]["xkm_tech_type"] == "EK057"
    assert appliance["extended_state_length"] == 67
    assert appliance["address_source"] == "configured"
    checks = result["push_signature_checks"]
    assert checks["checked"] == 2
    (by_appliance,) = checks["by_appliance"]
    # How far the module's clock is off, from the verified push's signed Date.
    offset = by_appliance.pop("date_offset_s")
    assert offset["min"] == offset["max"] == offset["last"]
    assert [by_appliance] == [
        {
            "appliance": "WASHING_MACHINE",
            "matched": 1,
            "unmatched": 1,
            # Recorded directly, not through the handler: no trust decision yet.
            "enforced": False,
            "exempt": False,
            "rejected": {},
        }
    ]
    assert "<fab>" in checks["last_unmatched"]["path"]
    text = json.dumps(result)
    for secret in (
        GROUP_KEY, GROUP_ID, WASHER_FAB, WASHER_XKM_FAB, HA_FAB, "192.0.2.20",
        # The name the user gave the appliance.
        "Upstairs washer",
    ):
        assert secret not in text


def test_repair_issue_ids_carry_no_serial_number() -> None:
    # Home Assistant lists the integration's repair issues in the file.
    assert WASHER_FAB not in issue_id("entry", WASHER_FAB)


@pytest.mark.asyncio
async def test_appliances_are_sorted_by_type_and_model(new_coordinator) -> None:
    washer, oven = _wmv960(new_coordinator), _oven(new_coordinator)

    result = await _diagnostics(_entry({WASHER_FAB: washer, OVEN_FAB: oven}))

    assert [a["device_type"] for a in result["appliances"]] == ["OVEN", "WASHING_MACHINE"]


@pytest.mark.asyncio
async def test_each_optional_read_reports_how_it_went(new_coordinator) -> None:
    washer, oven = _wmv960(new_coordinator), _oven(new_coordinator)
    washer._hours_unsupported = True
    washer._device_context_miss_cycles = 1
    washer._device_context_last_fetch = 0.0
    oven._data.dop2["hours_of_operation"] = {"hours": 12}

    result = await _diagnostics(_entry({WASHER_FAB: washer, OVEN_FAB: oven}))
    by_type = {a["device_type"]: a["dop2_leaves"] for a in result["appliances"]}

    assert by_type["WASHING_MACHINE"]["2/119"] == "unsupported"
    assert by_type["WASHING_MACHINE"]["2/1585"] == "failing 1/3"
    # The old protocol has no DOP2 notifications, and a washer none anyway.
    assert by_type["WASHING_MACHINE"]["2/131"] == "not_applicable"
    assert by_type["OVEN"]["2/119"] == "answered"
    assert by_type["OVEN"]["2/1585"] == "not_applicable"


@pytest.mark.asyncio
async def test_a_leaf_given_up_after_its_misses_is_unsupported(new_coordinator) -> None:
    dishwasher = new_coordinator(
        None, "000000000099", publish=True,
        ident=_ident("000000000099", "000789", MieleAppliance.DISHWASHER, "G7655", 4, ""),
    )
    assert dishwasher.leaf_status()["2/131"] == "not_tried"
    dishwasher._notifications_leaf.miss()
    assert dishwasher.leaf_status()["2/131"] == f"failing 1/{LEAF_MAX_MISSES}"
    for _ in range(LEAF_MAX_MISSES):
        dishwasher._notifications_leaf.miss()
    assert dishwasher.leaf_status()["2/131"] == "unsupported"


@pytest.mark.asyncio
async def test_device_context_values_are_in_the_file(new_coordinator) -> None:
    washer = _wmv960(new_coordinator)
    washer._data.device_context = parse_global_device_context(
        bytes.fromhex((FIXTURES / "wci660_dop2_1585_running_27min.hex").read_text().strip())
    )

    result = await _diagnostics(_entry({WASHER_FAB: washer}))

    context = result["appliances"][0]["device_context"]
    assert context["program_energy_wh"] == 785
    # The whole file has to survive a JSON round trip.
    assert json.loads(json.dumps(result)) == result


def _g7655(new_coordinator, client=None):
    return new_coordinator(
        client, "000000000099", publish=True,
        ident=_ident("000000000099", "000789", MieleAppliance.DISHWASHER, "G7655", 4, ""),
        state={"Status": 5},
    )


@pytest.mark.asyncio
async def test_a_read_given_up_or_failing_after_an_answer_says_so(new_coordinator) -> None:
    """Given up, and a running miss streak, win over an earlier answer."""
    from custom_components.miele_lan.coordinator import (
        DEVICE_CONTEXT_MAX_MISS_CYCLES,
        Notifications,
    )

    dishwasher = _g7655(new_coordinator)
    dishwasher._device_context_answered = True
    dishwasher._device_context_last_fetch = 0.0
    dishwasher._device_context_miss_cycles = 1
    assert dishwasher.leaf_status()["2/1585"] == f"failing 1/{DEVICE_CONTEXT_MAX_MISS_CYCLES}"
    dishwasher._device_context_unsupported = True
    assert dishwasher.leaf_status()["2/1585"] == "unsupported"

    dishwasher._data.notifications = Notifications()
    assert dishwasher.leaf_status()["2/131"] == "answered"
    dishwasher._notifications_leaf.unsupported()
    assert dishwasher.leaf_status()["2/131"] == "unsupported"


@pytest.mark.asyncio
async def test_a_read_while_asleep_counts_as_tried(new_coordinator) -> None:
    """An empty 500 is a sleeping module: no miss is counted, but it was read."""
    from unittest.mock import AsyncMock

    client = SimpleNamespace(request=AsyncMock(return_value=(500, b"")))
    dishwasher = _g7655(new_coordinator, client)
    assert dishwasher.leaf_status()["2/131"] == "not_tried"

    await dishwasher._maybe_refresh_notifications()

    assert client.request.await_count == 1
    assert dishwasher._notifications_leaf.misses == 0
    assert dishwasher.leaf_status()["2/131"] == "no_answer_yet"


@pytest.mark.asyncio
async def test_addresses_typed_into_the_options_are_hidden(new_coordinator) -> None:
    entry = _entry({})
    entry.options = {
        "static_ips_text": f"{WASHER_FAB}=192.0.2.20",
        "advertise_address": "192.0.2.5",
    }

    text = json.dumps(await _diagnostics(entry))

    for secret in (WASHER_FAB, "192.0.2.20", "192.0.2.5"):
        assert secret not in text
