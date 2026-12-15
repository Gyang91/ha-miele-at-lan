"""Run the real `_setup_cloud` with the network replaced.

Only what talks to the LAN is faked: the mDNS browse, the push listener, the
appliance clients and coordinators, and Home Assistant's issue registry.
Enrollment asks the real `DeviceIpResolver` for each appliance's address and
enrolls it only when the resolver has one, the way `enroll_all` does.
"""

from __future__ import annotations

import asyncio
from dataclasses import dataclass, field
from types import MappingProxyType, SimpleNamespace

import custom_components.miele_lan as miele_lan
from custom_components.miele_lan.const import MieleAppliance
from custom_components.miele_lan.enrollment import (
    EnrolledDevice,
    EnrollmentResult,
)
from custom_components.miele_lan.enrollment_report import FailedDevice

ENTRY = "entry"
WASHER = "000000000041"
DRYER = "000000000042"


class _Listener:
    # What the last setup passed in, e.g. its on_reject handler.
    last_kwargs: dict = {}

    def __init__(self, **kwargs) -> None:
        self.hostname = "Miele-fakehost.local."
        _Listener.last_kwargs = kwargs

    async def start(self) -> None:
        return None

    async def stop(self) -> None:
        return None


class _Client:
    def __init__(self, **kwargs) -> None:
        # What setup built it with, e.g. its answer_guard.
        self.built_with = kwargs

    async def __aenter__(self):
        return self

    async def __aexit__(self, *exc):
        return None


class _Coordinator:
    def __init__(self, hass, entry, client, *, fab, enrollment) -> None:
        self.fab = fab
        self.host_ip = enrollment.host_ip
        self.client = client
        self.device_type = MieleAppliance.WASHING_MACHINE
        # What a rejected or repeated push asked of it.
        self.calls: list[str] = []

    def push_rejected(self) -> None:
        self.calls.append("push_rejected")

    def repeated_push_dropped(self) -> None:
        self.calls.append("repeated_push_dropped")

    async def async_config_entry_first_refresh(self) -> None:
        return None

    async def async_ensure_ident_ready(self) -> None:
        return None


class Entry:
    entry_id = ENTRY

    def __init__(self, configured: dict[str, str] | None = None) -> None:
        self.data = {
            "group_id": "AA" * 8,
            "group_key": "BB" * 64,
            "ha_fab": "000000000099",
            "devices": [
                {"fabNr": WASHER, "deviceType": 1, "deviceName": ""},
                {"fabNr": DRYER, "deviceType": 2, "deviceName": ""},
            ],
        }
        self.options = MappingProxyType({"static_ips": configured} if configured else {})
        self.background_tasks: list[str] = []
        self.issues: dict = {}

    def add_update_listener(self, cb):
        return lambda: None

    def async_on_unload(self, cb) -> None:
        return None

    def async_create_background_task(self, hass, coro, name) -> None:
        self.background_tasks.append(name)
        coro.close()  # not run here; the watcher has its own tests


class Hass:
    def __init__(self) -> None:
        self.data: dict = {}
        self.reloads: list[str] = []

        async def forward(entry, platforms):
            return None

        self.config_entries = SimpleNamespace(
            async_schedule_reload=self.reloads.append,
            async_entries=lambda domain=None: [],
            async_forward_entry_setups=forward,
        )


@dataclass
class SetupResult:
    hass: Hass
    entry: Entry
    tried: dict[str, str | None] = field(default_factory=dict)
    # What the recovery watcher was started for: missed fab -> known address.
    watched: dict[str, str] | None = None


def run_setup(
    monkeypatch,
    *,
    announced: dict[str, str],
    configured: dict[str, str] | None = None,
) -> SetupResult:
    """Set up WASHER and DRYER; `announced` is what the mDNS browse finds."""
    result = SetupResult(Hass(), Entry(configured))
    monkeypatch.setattr(miele_lan, "detect_lan_ip", lambda target: "192.0.2.5")
    monkeypatch.setattr(miele_lan, "MielePushListener", _Listener)

    async def shared_zc(hass):
        return object()

    monkeypatch.setattr(miele_lan.ha_zeroconf, "async_get_async_instance", shared_zc)

    async def browse(**kwargs):
        return [{"fabNr": fab, "host": ip} for fab, ip in announced.items()]

    monkeypatch.setattr(miele_lan, "mdns_discover_household", browse)

    async def enroll(devices, *, resolver, **kwargs):
        enrolled, failed = [], []
        for device in devices:
            fab = device["fabNr"]
            ip = await resolver.resolve(fab)
            result.tried[fab] = ip
            if ip:
                enrolled.append(EnrolledDevice(fab, ip, fab, True, ["/State"], 0.0))
            else:
                failed.append(FailedDevice(fab, "no LAN IP found"))
        return EnrollmentResult(enrolled=enrolled, failed=failed)

    monkeypatch.setattr(miele_lan, "enroll_all", enroll)

    async def cleanup(**kwargs):
        return 0

    monkeypatch.setattr(miele_lan, "cleanup_stale_subscriptions", cleanup)
    monkeypatch.setattr(miele_lan, "async_get_clientsession", lambda hass: None)
    monkeypatch.setattr(
        miele_lan.MieleLanClient, "from_hex", classmethod(lambda cls, **kw: _Client(**kw))
    )
    monkeypatch.setattr(miele_lan, "MieleLanCoordinator", _Coordinator)

    class _Watcher:  # recovery.py has its own tests
        def __init__(self, *, missing_fabs, known_addresses, **kwargs) -> None:
            result.watched = {fab: known_addresses.get(fab) for fab in missing_fabs}

        async def async_start(self) -> None:
            return None

        async def async_stop(self) -> None:
            return None

    monkeypatch.setattr(miele_lan, "MissedApplianceWatcher", _Watcher)
    monkeypatch.setattr(miele_lan, "registered_appliance_name", lambda hass, entry_id, fab: None)
    monkeypatch.setattr(
        miele_lan.ir, "async_create_issue",
        lambda hass, domain, issue_id, **kw: result.entry.issues.__setitem__(issue_id, kw),
    )
    monkeypatch.setattr(
        miele_lan.ir, "async_delete_issue",
        lambda hass, domain, issue_id: result.entry.issues.pop(issue_id, None),
    )

    assert asyncio.run(miele_lan._setup_cloud(result.hass, result.entry)) is True
    return result
