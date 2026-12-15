"""The signature of an appliance's answers: checked, and once the appliance
has earned trust, an answer that does not verify is not used.

Answers are built the way the integration signs its own answers to the
appliances (push_listener._sign_and_encrypt), the form tried first.
"""

import asyncio
import json
from types import SimpleNamespace

import pytest

import custom_components.miele_lan as miele_lan
from custom_components.miele_lan import diagnostics, repairs
from custom_components.miele_lan.answer_check import (
    AnswerGuard,
    UnverifiedAnswerError,
    answer_signature_variant,
)
from custom_components.miele_lan.api import MieleLanClient
from custom_components.miele_lan.push_listener import MIELE_CONTENT_TYPE, _sign_and_encrypt
from custom_components.miele_lan.push_trust import TRUST_AFTER, PushTrust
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


def _guard(trusted=()):
    reports = []
    trust = PushTrust(
        lambda fab, reason: reports.append((fab, reason)),
        trusted=trusted, drop_repeats=False, what="poll answer",
    )
    return AnswerGuard(KEY, trust), reports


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


# ------------------------------------------------------------ the decision
def test_nothing_is_refused_while_an_appliance_earns_trust() -> None:
    guard, reports = _guard()
    guard.check(STATE, 200, {}, BODY)  # unsigned: exempts it for the run
    for _ in range(TRUST_AFTER + 5):
        raw, headers = _answer()
        guard.check(STATE, 200, headers, raw)
    assert reports == []
    assert guard.checks[WASHER] == {"unsigned": 1, "ctype,padded": TRUST_AFTER + 5}
    assert guard.trust.state(WASHER)["exempt"] is True


def test_trust_is_earned_and_then_an_unsigned_answer_is_refused() -> None:
    guard, reports = _guard()
    for _ in range(TRUST_AFTER):
        raw, headers = _answer()
        guard.check(STATE, 200, headers, raw)

    with pytest.raises(UnverifiedAnswerError):
        guard.check(STATE, 200, {"Content-Type": "application/json"}, BODY)
    assert reports == [(WASHER, "signature")]


def test_a_trusted_appliance_refuses_a_forged_or_altered_answer() -> None:
    guard, reports = _guard(trusted={WASHER})
    raw, headers = _answer()

    with pytest.raises(UnverifiedAnswerError):
        guard.check(STATE, 200, {**headers, "Date": "Wed, 16 Dec 2026 21:00:00 GMT"}, raw)
    with pytest.raises(UnverifiedAnswerError):
        guard.check(STATE, 200, {**headers, "X-Signature": "MieleH256 AB:zz"}, raw)
    assert len(reports) == 2


def test_the_same_answer_twice_is_not_a_replay() -> None:
    """Two polls in the same second can get the same answer, signature too."""
    guard, reports = _guard(trusted={WASHER})
    raw, headers = _answer()
    guard.check(STATE, 200, headers, raw)
    guard.check(STATE, 200, headers, raw)
    assert reports == []


@pytest.mark.parametrize("resource,status,raw", [
    ("/Devices/", 200, BODY),  # not one appliance's resource
    (STATE, 404, BODY),  # an error answer
    (STATE, 200, b""),  # nothing to show
])
def test_only_a_200_answer_with_a_body_for_one_appliance_is_checked(resource, status, raw):
    guard, reports = _guard(trusted={WASHER})
    guard.check(resource, status, {}, raw)
    assert reports == [] and guard.checks == {}


# ------------------------------------------------------------ through the transport
def _client(guard, respond):
    client = MieleLanClient.from_hex(
        "192.0.2.41", GROUP_ID, GROUP_KEY, WASHER, answer_guard=guard,
    )
    attach_wire(client, FakeSession(respond))
    return client


@pytest.mark.asyncio
async def test_a_signed_answer_is_used() -> None:
    guard, _ = _guard(trusted={WASHER})
    raw, headers = _answer()
    client = _client(guard, lambda request: (200, raw, headers))

    status, body = await client._client.request("GET", STATE)

    assert (status, json.loads(body)) == (200, {"Status": 5, "ProgramID": 1})


@pytest.mark.asyncio
async def test_plain_text_in_the_appliances_place_is_not_used() -> None:
    """The gap: an answer without X-Signature was taken as plain text."""
    guard, _ = _guard(trusted={WASHER})
    client = _client(guard, lambda request: (200, b'{"Status":1}', {}))

    with pytest.raises(UnverifiedAnswerError):
        await client._client.request("GET", STATE)


@pytest.mark.asyncio
async def test_a_client_without_a_guard_checks_nothing() -> None:
    """Enrollment and removal use short-lived clients without one."""
    client = MieleLanClient.from_hex("192.0.2.41", GROUP_ID, GROUP_KEY, WASHER)
    attach_wire(client, FakeSession(lambda request: (200, b'{"Status":1}', {})))

    assert (await client._client.request("GET", STATE))[1] == b'{"Status":1}'


# ------------------------------------------------------------ setup, repair, diagnostics
def test_setup_gives_every_coordinator_client_the_guard(monkeypatch, stored_addresses) -> None:
    stored_addresses[ANSWER_KEY] = [WASHER]

    result = run_setup(monkeypatch, announced={WASHER: "192.0.2.41", DRYER: "192.0.2.42"})

    runtime = result.entry.runtime_data
    # Trust earned in an earlier run is checked from the first answer.
    assert runtime.answer_guard.trust.trusted == {WASHER}
    assert [c.client.built_with["answer_guard"] for c in runtime.coordinators.values()] == [
        runtime.answer_guard, runtime.answer_guard,
    ]


def test_a_refused_answer_raises_the_repair(monkeypatch) -> None:
    result = run_setup(monkeypatch, announced={WASHER: "192.0.2.41"})
    guard = result.entry.runtime_data.answer_guard
    guard.trust = PushTrust(guard.trust._on_reject, trusted={WASHER}, drop_repeats=False)

    with pytest.raises(UnverifiedAnswerError):
        guard.check(STATE, 200, {}, BODY)

    issue = result.entry.issues["push_rejected_entry"]
    assert issue["is_fixable"] is True
    assert issue["translation_placeholders"] == {"appliance": "Washing machine"}


@pytest.fixture
def confirmed(monkeypatch):
    async def confirm(self, user_input=None):
        return {"type": "create_entry"}

    monkeypatch.setattr(repairs.ConfirmRepairFlow, "async_step_confirm", confirm)


@pytest.mark.asyncio
async def test_the_repair_forgets_answer_trust_too(confirmed, stored_addresses) -> None:
    guard, _ = _guard(trusted={WASHER})
    changes = []
    guard.trust._on_change = changes.append
    entry = SimpleNamespace(
        runtime_data=SimpleNamespace(listener=None, answer_guard=guard)
    )
    stored_addresses["miele_lan.entry.push_trust"] = [WASHER]
    flow = await repairs.async_create_fix_flow(None, "push_rejected_entry", {"entry_id": "entry"})
    flow.hass = SimpleNamespace(
        config_entries=SimpleNamespace(async_get_entry={"entry": entry}.get)
    )

    await flow.async_step_confirm({})

    assert changes == [frozenset()]
    # Push updates off: the push trust is forgotten in its store.
    assert "miele_lan.entry.push_trust" not in stored_addresses


def test_removing_the_entry_forgets_answer_trust(monkeypatch, stored_addresses) -> None:
    stored_addresses[ANSWER_KEY] = [WASHER]
    monkeypatch.setattr(miele_lan.ir, "async_delete_issue", lambda *args: None)
    entry = SimpleNamespace(entry_id="entry", data={"flow_kind": "local"}, options={})

    asyncio.run(miele_lan.async_remove_entry(SimpleNamespace(data={}), entry))

    assert ANSWER_KEY not in stored_addresses


@pytest.mark.asyncio
async def test_diagnostics_list_answer_checks_by_appliance_type(new_coordinator) -> None:
    guard, _ = _guard()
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
        "ctype,padded": 1,
        "unsigned": 1,
        "enforced": False,
        "exempt": True,
        "rejected": {},
    }]
    assert WASHER not in json.dumps(result)
