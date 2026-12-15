"""The signature of an appliance's answers: checked and counted per kind of
answer, and never refused, whatever the result. How appliances sign their
answers is not confirmed yet; refusing on a guess could break one.

Answers are built the way the integration signs its own answers to the
appliances (push_listener._sign_and_encrypt), the form tried first.
"""

import asyncio
import logging
import json
from types import SimpleNamespace

import pytest

import custom_components.miele_lan as miele_lan
from custom_components.miele_lan import diagnostics
from custom_components.miele_lan.answer_check import AnswerGuard, answer_signature_variant
from custom_components.miele_lan.api import MieleLanClient
from custom_components.miele_lan.push_listener import MIELE_CONTENT_TYPE, _sign_and_encrypt
from custom_components.miele_lan.transport import _decrypt
from tests.setup_harness import DRYER, WASHER, run_setup
from tests.support import FakeSession, attach_wire

GROUP_ID = "AB" * 8
GROUP_KEY = "5A" * 64
KEY = bytes.fromhex(GROUP_KEY)
DATE = "Tue, 15 Dec 2026 21:00:00 GMT"
STATE = f"/Devices/{WASHER}/State"
BODY = b'{"Status":5,"ProgramID":1}'
ANSWER_KEY = "miele_lan.entry.answer_trust"


def _answer(body: bytes = BODY, *, status: int = 200, date: str = DATE):
    """(raw body, headers) of an answer signed like the integration signs one."""
    raw, sig = _sign_and_encrypt(
        status=status, content_type=MIELE_CONTENT_TYPE, date=date,
        body_bytes=body, group_id=GROUP_ID, group_key=GROUP_KEY,
    )
    return raw, {"Content-Type": MIELE_CONTENT_TYPE, "Date": date, "X-Signature": sig}


DOP2 = f"/Devices/{WASHER}/DOP2/2/1586"
OTHER_DATE = "Wed, 16 Dec 2026 21:00:00 GMT"


# ------------------------------------------------------------ the form
def test_an_answer_signed_like_ours_is_recognised() -> None:
    raw, headers = _answer()
    sig = bytes.fromhex(headers["X-Signature"].split(":", 1)[1])
    variant = answer_signature_variant(
        status=200, headers=headers, padded=_decrypt(raw, sig, KEY), group_key=KEY, sig=sig,
    )
    assert variant == "ctype,padded"


def test_a_changed_date_or_status_matches_nothing() -> None:
    raw, headers = _answer()
    sig = bytes.fromhex(headers["X-Signature"].split(":", 1)[1])
    padded = _decrypt(raw, sig, KEY)
    assert answer_signature_variant(
        status=200, headers={**headers, "Date": "x"}, padded=padded, group_key=KEY, sig=sig,
    ) is None
    assert answer_signature_variant(
        status=201, headers=headers, padded=padded, group_key=KEY, sig=sig,
    ) is None


# ------------------------------------------------------------ counting, never refusing
def test_answers_are_counted_per_kind() -> None:
    guard = AnswerGuard(KEY)
    raw, headers = _answer()
    for _ in range(3):
        guard.check(STATE, 200, headers, raw)
    guard.check(DOP2, 200, {**headers, "Date": OTHER_DATE}, raw)
    guard.check(f"/Devices/{WASHER}/Ident?x=1", 200, {}, BODY)

    assert guard.checks == {WASHER: {
        "State": {"ctype,padded": 3},
        "DOP2": {"mismatched": 1},
        "Ident": {"unsigned": 1},
    }}


def test_answers_that_only_partly_verify_are_never_refused() -> None:
    """The case 1.32.0 broke: State answers verified, so the appliance was
    trusted, and then a DOP2 answer signed another way was refused."""
    guard = AnswerGuard(KEY)
    raw, headers = _answer()
    for _ in range(100):
        guard.check(STATE, 200, headers, raw)

    assert guard.check(DOP2, 200, {**headers, "Date": OTHER_DATE}, raw) is None
    assert guard.check(STATE, 200, {}, BODY) is None
    assert guard.check(STATE, 200, {**headers, "X-Signature": "MieleH256 AB:zz"}, raw) is None
    assert guard.checks[WASHER]["State"] == {"ctype,padded": 100, "unsigned": 1, "mismatched": 1}


@pytest.mark.parametrize("resource,status,raw", [
    ("/Devices/", 200, BODY),  # not one appliance's resource
    (STATE, 404, BODY),  # an error answer
    (STATE, 200, b""),  # nothing to show
])
def test_only_a_200_answer_with_a_body_for_one_appliance_is_checked(resource, status, raw):
    guard = AnswerGuard(KEY)
    guard.check(resource, status, {}, raw)
    assert guard.checks == {}


# ------------------------------------------------------------ through the transport
def _client(guard, respond):
    client = MieleLanClient.from_hex(
        "192.0.2.41", GROUP_ID, GROUP_KEY, WASHER, answer_guard=guard,
    )
    attach_wire(client, FakeSession(respond))
    return client


@pytest.mark.asyncio
@pytest.mark.parametrize("signed", [True, False], ids=["signed", "plain"])
async def test_every_answer_is_used_and_counted(signed) -> None:
    guard = AnswerGuard(KEY)
    raw, headers = _answer() if signed else (BODY, {})
    client = _client(guard, lambda request: (200, raw, headers))

    status, body = await client._client.request("GET", STATE)

    assert (status, json.loads(body)) == (200, {"Status": 5, "ProgramID": 1})
    assert guard.checks[WASHER]["State"] == {"ctype,padded" if signed else "unsigned": 1}


@pytest.mark.asyncio
async def test_a_fault_in_the_guard_never_costs_a_reading(caplog) -> None:
    class Broken:
        def check(self, *args):
            raise RuntimeError("bug")

    raw, headers = _answer()
    client = _client(Broken(), lambda request: (200, raw, headers))

    with caplog.at_level(logging.DEBUG):
        status, body = await client._client.request("GET", STATE)

    assert json.loads(body) == {"Status": 5, "ProgramID": 1}
    assert "answer signature check failed" in caplog.text


@pytest.mark.asyncio
async def test_a_client_without_a_guard_checks_nothing() -> None:
    """Enrollment and removal use short-lived clients without one."""
    client = MieleLanClient.from_hex("192.0.2.41", GROUP_ID, GROUP_KEY, WASHER)
    attach_wire(client, FakeSession(lambda request: (200, b'{"Status":1}', {})))

    assert (await client._client.request("GET", STATE))[1] == b'{"Status":1}'


# ------------------------------------------------------------ setup, repair, diagnostics
def test_setup_gives_every_coordinator_client_the_guard(monkeypatch) -> None:
    result = run_setup(monkeypatch, announced={WASHER: "192.0.2.41", DRYER: "192.0.2.42"})

    runtime = result.entry.runtime_data
    assert [c.client.built_with["answer_guard"] for c in runtime.coordinators.values()] == [
        runtime.answer_guard, runtime.answer_guard,
    ]


def test_setup_drops_answer_trust_that_1_32_kept(monkeypatch, stored_addresses) -> None:
    """1.32.0-1.33.0 refused answers of trusted appliances; nothing it
    learned may be acted on, and it is not kept."""
    stored_addresses[ANSWER_KEY] = [WASHER]

    run_setup(monkeypatch, announced={WASHER: "192.0.2.41"})

    assert ANSWER_KEY not in stored_addresses


def test_removing_the_entry_removes_old_answer_trust(monkeypatch, stored_addresses) -> None:
    stored_addresses[ANSWER_KEY] = [WASHER]
    monkeypatch.setattr(miele_lan.ir, "async_delete_issue", lambda *args: None)
    entry = SimpleNamespace(entry_id="entry", data={"flow_kind": "local"}, options={})

    asyncio.run(miele_lan.async_remove_entry(SimpleNamespace(data={}), entry))

    assert ANSWER_KEY not in stored_addresses


@pytest.mark.asyncio
async def test_diagnostics_list_answer_checks_by_appliance_type(new_coordinator) -> None:
    guard = AnswerGuard(KEY)
    raw, headers = _answer()
    guard.check(STATE, 200, headers, raw)
    guard.check(STATE, 200, {}, BODY)
    washer = new_coordinator(
        None, WASHER, publish=True,
        ident={"tech_type": "WCI660", "device_type": "1", "protocol_version": 4},
    )
    entry = SimpleNamespace(
        data={}, options={},
        runtime_data=SimpleNamespace(
            coordinators={WASHER: washer}, listener=None, answer_guard=guard,
            address_sources={},
        ),
    )

    result = await diagnostics.async_get_config_entry_diagnostics(None, entry)

    assert result["answer_signature_checks"] == [{
        "appliance": "WASHING_MACHINE",
        "by_kind": {"State": {"ctype,padded": 1, "unsigned": 1}},
    }]
    assert WASHER not in json.dumps(result)
