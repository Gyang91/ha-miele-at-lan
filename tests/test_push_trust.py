"""Stage 2: only verified pushes are acted on, without ever costing a real one."""

import asyncio
import email.utils
import json
from types import SimpleNamespace

from custom_components.miele_lan.transport import encrypt, sign_request

from custom_components.miele_lan import push_listener
from custom_components.miele_lan.push_listener import MielePushListener, _miele_pad
from custom_components.miele_lan.push_trust import (
    REJECTED_REPLAY,
    REJECTED_SIGNATURE,
    TRUST_AFTER,
    PushTrust,
)

WASHER = "000000000041"
DRYER = "000000000042"


def _trust():
    reports = []
    return PushTrust(lambda fab, reason: reports.append((fab, reason))), reports


def _earn(trust, fab=WASHER, start=0):
    for n in range(start, start + TRUST_AFTER):
        assert trust.check(fab, verified=True, signature=f"sig{n}") is None


# ------------------------------------------------------------ the decision
def test_every_push_is_acted_on_while_an_appliance_earns_trust() -> None:
    trust, reports = _trust()
    for n in range(TRUST_AFTER - 1):
        assert trust.check(WASHER, verified=True, signature=f"s{n}") is None
    assert trust.state(WASHER)["enforced"] is False
    assert reports == []


def test_a_trusted_appliance_s_unverified_push_is_rejected_and_reported() -> None:
    trust, reports = _trust()
    _earn(trust)

    assert trust.check(WASHER, verified=False, signature="forged") == REJECTED_SIGNATURE
    assert reports == [(WASHER, REJECTED_SIGNATURE)]
    # A real push right after is acted on again.
    assert trust.check(WASHER, verified=True, signature="next") is None
    assert trust.state(WASHER)["rejected"] == {REJECTED_SIGNATURE: 1}


def test_an_appliance_that_once_fails_to_verify_is_never_enforced_this_run() -> None:
    """Another model or a firmware update that signs differently loses nothing."""
    trust, reports = _trust()
    trust.check(WASHER, verified=True, signature="a")
    assert trust.check(WASHER, verified=False, signature="b") is None
    _earn(trust, start=100)
    _earn(trust, start=200)

    assert trust.check(WASHER, verified=False, signature="c") is None
    assert trust.state(WASHER) == {"enforced": False, "exempt": True, "rejected": {}}
    assert reports == []


def test_an_exact_repeat_is_dropped_and_reported_for_a_poll() -> None:
    """A repeat may be real: A -> B -> A within the Date's one second sends the
    first push again byte for byte. Dropped alone it would leave B showing,
    so it is reported, and the appliance is polled."""
    trust, reports = _trust()
    _earn(trust)

    assert trust.check(WASHER, verified=True, signature="sig5") == REJECTED_REPLAY
    assert reports == [(WASHER, REJECTED_REPLAY)]
    assert trust.state(WASHER)["rejected"] == {REJECTED_REPLAY: 1}


def test_each_appliance_earns_trust_on_its_own() -> None:
    """A newly added appliance starts unchecked, whatever the others are."""
    trust, _ = _trust()
    _earn(trust, WASHER)

    assert trust.check(DRYER, verified=False, signature="x") is None
    assert trust.state(WASHER)["enforced"] is True
    assert trust.state(DRYER) == {"enforced": False, "exempt": True, "rejected": {}}


def test_a_failing_report_never_breaks_push_handling() -> None:
    def broken(fab, reason):
        raise RuntimeError("boom")

    trust = PushTrust(broken)
    _earn(trust)
    assert trust.check(WASHER, verified=False, signature="x") == REJECTED_SIGNATURE


# ------------------------------------------- the real handler, end to end
GROUP_ID = "AB" * 8
GROUP_KEY = "5A" * 64
HA_FAB = "000999000001"
PATH = f"/Devices/{HA_FAB}/SuperVision/{WASHER}/State"


def _signed(n: int, *, status: int = 5, tamper: bool = False):
    """A push as the washer sends it; each one is dated a second apart."""
    plain = json.dumps({"Resource": "/State", "Content": {"Status": status}}).encode()
    padded = _miele_pad(plain)
    date = email.utils.formatdate(1_790_000_000 + n, usegmt=True)
    headers = {
        "Host": "192.0.2.10:18082",
        "Content-Type": "application/vnd.miele.v1+json; charset=utf-8",
        "Accept": "application/vnd.miele.v1+json",
        "Date": date,
    }
    auth, iv = sign_request(
        "PUT", headers["Host"], resource=PATH, date=date,
        group_id=bytes.fromhex(GROUP_ID), group_key=bytes.fromhex(GROUP_KEY),
        content_type=headers["Content-Type"], body=padded,
    )
    gk = bytes.fromhex(GROUP_KEY)
    body = encrypt(padded, gk[: len(gk) // 2], iv)
    headers["Authorization"] = auth
    if tamper:
        headers["Date"] = email.utils.formatdate(1_790_000_000 + n + 1, usegmt=True)
    return headers, body


def _handler_setup():
    emitted, reports = [], []

    async def on_push(event):
        emitted.append(event.content.get("Status"))

    listener = MielePushListener(
        our_fab=HA_FAB, group_id=GROUP_ID, group_key=GROUP_KEY,
        host_ip="192.0.2.1", port=18082, on_push=on_push,
        on_reject=lambda fab, reason: reports.append((fab, reason)),
    )

    async def deliver(headers, body):
        async def read():
            return body

        request = SimpleNamespace(
            app={"push": listener}, match_info={"peerfab": WASHER}, path=PATH,
            path_qs=PATH, method="PUT", remote="192.0.2.10", headers=headers, read=read,
        )
        response = await push_listener._handle_supervision_push(request)
        assert response.status == 204  # the appliance always gets its usual answer

    return listener, emitted, reports, deliver


def test_the_real_handler_acts_on_real_pushes_and_drops_a_forged_one() -> None:
    listener, emitted, reports, deliver = _handler_setup()

    async def run():
        for n in range(TRUST_AFTER):
            await deliver(*_signed(n))
        await deliver(*_signed(100, status=7, tamper=True))  # forged "finished"
        await deliver(*_signed(101, status=6))  # real again

    asyncio.run(run())

    assert emitted == [5] * TRUST_AFTER + [6]
    assert reports == [(WASHER, REJECTED_SIGNATURE)]


def test_a_push_that_cannot_be_checked_is_still_acted_on(monkeypatch) -> None:
    """An error in checking must never cost a real push."""
    listener, emitted, reports, deliver = _handler_setup()

    async def run():
        for n in range(TRUST_AFTER):
            await deliver(*_signed(n))

        def broken(**kwargs):
            raise ValueError("unexpected format")

        monkeypatch.setattr(push_listener, "push_signature_variant", broken)
        await deliver(*_signed(200, status=6))

    asyncio.run(run())

    assert emitted[-1] == 6
    assert reports == []


def test_before_trust_is_earned_even_an_unverified_push_is_acted_on() -> None:
    """No rejection without proof that this appliance signs its pushes."""
    listener, emitted, reports, deliver = _handler_setup()

    asyncio.run(deliver(*_signed(1, status=7, tamper=True)))

    assert emitted == [7]
    assert reports == []


# --------------------------------------------------------- the coordinator
def test_a_rejected_push_switches_the_appliance_to_polling_at_once() -> None:
    from custom_components.miele_lan.coordinator import MieleLanCoordinator

    calls = []
    coordinator = SimpleNamespace(
        _last_push_at=123.0,
        _apply_adaptive_poll_interval=lambda: calls.append(("interval", coordinator._last_push_at)),
        async_request_refresh=lambda: calls.append(("refresh",)) or asyncio.sleep(0),
        hass=SimpleNamespace(async_create_task=lambda coro: coro.close()),
    )

    MieleLanCoordinator.push_rejected(coordinator)

    assert coordinator._last_push_at is None
    assert calls == [("interval", None), ("refresh",)]
