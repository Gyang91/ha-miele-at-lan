"""An appliance missing at setup is set up once it is reachable again."""

import asyncio
import sys
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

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
from .setup_harness import DRYER as H_DRYER  # noqa: E402
from .setup_harness import WASHER as H_WASHER  # noqa: E402
from .setup_harness import run_setup  # noqa: E402


def test_setup_with_every_appliance_starts_nothing(monkeypatch) -> None:
    """The common case must behave exactly as before: no watcher, no repair."""
    result = run_setup(
        monkeypatch, announced={H_WASHER: "192.0.2.20", H_DRYER: "192.0.2.21"}
    )

    assert result.entry.background_tasks == ["miele_lan_stale_subscription_cleanup"]
    assert result.entry.issues == {}
    assert set(result.entry.runtime_data.coordinators) == {H_WASHER, H_DRYER}


def test_setup_with_a_missing_appliance_starts_the_watcher(monkeypatch) -> None:
    result = run_setup(monkeypatch, announced={H_DRYER: "192.0.2.21"})

    assert result.entry.background_tasks == ["miele_lan_rediscovery", "miele_lan_stale_subscription_cleanup"]
    assert "unenrolled_devices_entry" in result.entry.issues
    assert set(result.entry.runtime_data.coordinators) == {H_DRYER}
