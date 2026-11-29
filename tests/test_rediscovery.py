"""An appliance missing at setup is set up once it is reachable again."""

import asyncio
import sys
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from custom_components.miele_lan import rediscovery  # noqa: E402
from custom_components.miele_lan.rediscovery import (  # noqa: E402
    DATA_RETRY_RELOADS,
    RETRY_FIRST,
    RETRY_MAX,
    async_watch_for_missing,
    retry_delay,
    setup_finished,
)

WASHER = "000000000041"
DRYER = "000000000042"
ENTRY = "entry"


class _Hass:
    def __init__(self) -> None:
        self.data: dict = {}
        self.reloads: list[str] = []
        self.config_entries = SimpleNamespace(async_schedule_reload=self.reloads.append)


def _watch(hass, discoveries, missing=frozenset({WASHER})):
    """Run the watcher against a sequence of discovery results (or errors)."""
    answers = list(discoveries)
    sleeps: list[float] = []

    async def discover():
        answer = answers.pop(0)
        if isinstance(answer, Exception):
            raise answer
        return answer

    async def sleep(seconds):
        sleeps.append(seconds)
        if not answers:
            raise asyncio.CancelledError  # stands in for the entry unloading

    async def run():
        try:
            await async_watch_for_missing(
                hass, ENTRY, set(missing), discover, RETRY_FIRST, sleep=sleep
            )
        except asyncio.CancelledError:
            pass

    asyncio.run(run())
    return sleeps


def test_nothing_is_watched_when_every_appliance_is_set_up() -> None:
    hass = _Hass()
    hass.data[DATA_RETRY_RELOADS] = {ENTRY: 3}

    assert setup_finished(hass, ENTRY, set()) is None
    # ...and the backoff starts over.
    assert ENTRY not in hass.data[DATA_RETRY_RELOADS]


def test_a_missing_appliance_is_looked_for_after_five_minutes() -> None:
    assert setup_finished(_Hass(), ENTRY, {WASHER}) == RETRY_FIRST == 300


def test_the_entry_reloads_once_the_appliance_is_back() -> None:
    hass = _Hass()

    sleeps = _watch(hass, [set(), {DRYER}, {WASHER, DRYER}])

    assert hass.reloads == [ENTRY]
    assert sleeps == [RETRY_FIRST] * 3
    assert hass.data[DATA_RETRY_RELOADS][ENTRY] == 1


def test_only_a_missing_appliance_triggers_a_reload() -> None:
    hass = _Hass()

    _watch(hass, [{DRYER}, {DRYER}])

    assert hass.reloads == []


def test_a_failed_lookup_is_tried_again() -> None:
    hass = _Hass()

    _watch(hass, [OSError("no route"), {WASHER}])

    assert hass.reloads == [ENTRY]


def test_an_appliance_that_keeps_failing_waits_longer_each_time() -> None:
    """Visible but not set up (wrong key, refused subscription): no reload storm."""
    hass = _Hass()
    delays = []
    for _ in range(9):
        delays.append(setup_finished(hass, ENTRY, {WASHER}))
        _watch(hass, [{WASHER}])

    assert delays[:4] == [300, 600, 1200, 2400]
    assert delays[-1] == RETRY_MAX == 6 * 3600
    assert retry_delay(100) == RETRY_MAX


# ------------------------------------------------ real _setup_cloud, end to end
import custom_components.miele_lan as miele_lan  # noqa: E402
from types import MappingProxyType  # noqa: E402

from custom_components.miele_lan.enrollment import (  # noqa: E402
    EnrolledDevice,
    EnrollmentResult,
)
from custom_components.miele_lan.enrollment_report import FailedDevice  # noqa: E402


class _Listener:
    def __init__(self, **kwargs) -> None:
        self.hostname = "Miele-fakehost.local."

    async def start(self) -> None:
        return None

    async def stop(self) -> None:
        return None


class _Client:
    async def __aenter__(self):
        return self

    async def __aexit__(self, *exc):
        return None


class _Coordinator:
    def __init__(self, hass, entry, client, *, fab, enrollment) -> None:
        self.fab = fab

    async def async_config_entry_first_refresh(self) -> None:
        return None

    async def async_ensure_ident_ready(self) -> None:
        return None


class _Entry:
    entry_id = ENTRY

    def __init__(self) -> None:
        self.data = {
            "group_id": "AA" * 8,
            "group_key": "BB" * 64,
            "ha_fab": "000000000099",
            "devices": [
                {"fabNr": WASHER, "deviceType": 1, "deviceName": ""},
                {"fabNr": DRYER, "deviceType": 2, "deviceName": ""},
            ],
        }
        self.options = MappingProxyType({})
        self.background_tasks: list = []

    def add_update_listener(self, cb):
        return lambda: None

    def async_on_unload(self, cb) -> None:
        return None

    def async_create_background_task(self, hass, coro, name) -> None:
        self.background_tasks.append(name)
        coro.close()  # not run here; the watcher has its own tests above


class _SetupHass(_Hass):
    def __init__(self) -> None:
        super().__init__()

        async def forward(entry, platforms):
            return None

        self.config_entries.async_forward_entry_setups = forward


def _setup(monkeypatch, *, washer_found: bool) -> tuple[_SetupHass, _Entry]:
    monkeypatch.setattr(miele_lan, "detect_lan_ip", lambda target: "192.0.2.5")
    monkeypatch.setattr(miele_lan, "MielePushListener", _Listener)

    async def shared_zc(hass):
        return object()

    monkeypatch.setattr(miele_lan.ha_zeroconf, "async_get_async_instance", shared_zc)

    async def browse(**kwargs):
        return []

    monkeypatch.setattr(miele_lan, "mdns_discover_household", browse)

    def device(fab: str) -> EnrolledDevice:
        return EnrolledDevice(fab, "192.0.2.20", fab, True, ["/State"], 0.0)

    async def enroll(*args, **kwargs):
        if washer_found:
            return EnrollmentResult(enrolled=[device(DRYER), device(WASHER)], failed=[])
        return EnrollmentResult(
            enrolled=[device(DRYER)], failed=[FailedDevice(WASHER, "no_ip")]
        )

    monkeypatch.setattr(miele_lan, "enroll_all", enroll)

    async def cleanup(**kwargs):
        return 0

    monkeypatch.setattr(miele_lan, "cleanup_stale_subscriptions", cleanup)
    monkeypatch.setattr(miele_lan, "async_get_clientsession", lambda hass: None)
    monkeypatch.setattr(
        miele_lan.MieleLanClient, "from_hex", classmethod(lambda cls, **kw: _Client())
    )
    monkeypatch.setattr(miele_lan, "MieleLanCoordinator", _Coordinator)
    issues: dict = {}
    monkeypatch.setattr(
        miele_lan.ir, "async_create_issue",
        lambda hass, domain, issue_id, **kw: issues.__setitem__(issue_id, kw),
    )
    monkeypatch.setattr(
        miele_lan.ir, "async_delete_issue",
        lambda hass, domain, issue_id: issues.pop(issue_id, None),
    )

    hass, entry = _SetupHass(), _Entry()
    assert asyncio.run(miele_lan._setup_cloud(hass, entry)) is True
    entry.issues = issues
    return hass, entry


def test_setup_with_every_appliance_starts_nothing(monkeypatch) -> None:
    """The common case must behave exactly as before: no watcher, no repair."""
    hass, entry = _setup(monkeypatch, washer_found=True)

    assert entry.background_tasks == []
    assert entry.issues == {}
    assert set(entry.runtime_data.coordinators) == {WASHER, DRYER}


def test_setup_with_a_missing_appliance_starts_the_watcher(monkeypatch) -> None:
    hass, entry = _setup(monkeypatch, washer_found=False)

    assert entry.background_tasks == ["miele_lan_rediscovery"]
    assert f"unenrolled_devices_{ENTRY}" in entry.issues
    assert set(entry.runtime_data.coordinators) == {DRYER}
