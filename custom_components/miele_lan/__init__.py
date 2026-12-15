"""Miele@LAN — local Home Assistant integration.

Two setup paths share most plumbing:

* **Cloud-pair entry** (`flow_kind == "cloud"`): one entry per household, contains
  the cloud-issued GroupKey + the household devices list. We spin up a
  per-household push listener and one coordinator per device.

* **Manual entry** (`flow_kind == "manual"`): legacy single-device entry from
  the older locally-provisioned key flow. No push listener (polling-only).
"""

from __future__ import annotations

import asyncio
import logging
from typing import Any

from homeassistant.components import zeroconf as ha_zeroconf
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import Platform
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ConfigEntryNotReady
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers import issue_registry as ir
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.dispatcher import async_dispatcher_send

from .addresses import (
    RememberedAddresses,
    address_source,
    addresses_for_removal,
    addresses_for_setup,
    configured_addresses,
)
from .api import MieleLanClient
from .const import (
    CONF_ADVERTISE_ADDRESS,
    CONF_PUSH_UPDATES,
    CONF_DEVICES,
    CONF_GROUP_ID,
    CONF_GROUP_KEY,
    CONF_HA_FAB,
    CONF_HA_PORT,
    CONF_REFRESH_TOKEN,
    DEFAULT_HA_PUSH_PORT,
    DOMAIN,
)
from .coordinator import MieleLanCoordinator
from .enrollment import (
    DeviceIpResolver,
    EnrolledDevice,
    cleanup_stale_subscriptions,
    enroll_all,
    enroll_device,
    mdns_discover_household,
    mdns_household_ids,
    signed_get_fabs,
)
from .enrollment_report import (
    LEGACY_ISSUE_ID_PREFIX,
    FailedDevice,
    issue_id,
    issue_ids,
    issue_translation_placeholders,
    summary_line,
)
from .entity import appliance_added_signal, model_label
from .recovery import MissedApplianceWatcher
from .push_listener import (
    MielePushListener,
    PushEvent,
    detect_lan_ip,
    detect_lan_ip_toward,
    resolve_advertise_ip,
)
from .answer_check import AnswerGuard
from .push_trust import REJECTED_REPLAY, PushTrust, RememberedTrust
from .runtime import MieleLanConfigEntry, MieleLanRuntimeData
from .services import async_remove_services, async_setup_services

_LOGGER = logging.getLogger(__name__)

PLATFORMS: list[Platform] = [
    Platform.BINARY_SENSOR,
    Platform.BUTTON,
    Platform.EVENT,
    Platform.FAN,
    Platform.LIGHT,
    Platform.NUMBER,
    Platform.SELECT,
    Platform.SENSOR,
    Platform.SWITCH,
]


async def async_setup_entry(hass: HomeAssistant, entry: MieleLanConfigEntry) -> bool:
    """Set up Miele@LAN from a config entry. Both flow kinds (cloud OAuth and
    direct-keys with mDNS discovery) share the same runtime — one household
    entry, multi-device, push-first."""
    async_setup_services(hass)
    flow_kind = entry.data.get("flow_kind", "cloud")
    if flow_kind == "manual":
        # Legacy v1 single-device entries from pre-0.3.0 installs. Migrate
        # in-place to the new schema; the user can re-add via the menu.
        _LOGGER.warning(
            "config entry %s is in the old single-device schema — please "
            "remove and re-add via Settings → Devices & Services",
            entry.entry_id,
        )
        return False
    return await _setup_cloud(hass, entry)


async def async_migrate_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """2.1 → 2.2: drop the Miele refresh token, which nothing ever used.
    Version 1 entries are the legacy single-device schema and stay unloaded."""
    if entry.version != 2:
        return False
    if entry.minor_version < 2:
        hass.config_entries.async_update_entry(
            entry,
            data={k: v for k, v in entry.data.items() if k != CONF_REFRESH_TOKEN},
            minor_version=2,
        )
    return True


def _merge_mdns_adoptions(
    devices: list[dict[str, Any]], mdns_results: list[dict[str, Any]]
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """Union mDNS-confirmed fabs (or ones given a static IP) into the cloud
    worklist.

    A fab already present under either the `fabNr` or `fab` key (the two
    shapes `enroll_all` accepts) is not duplicated. Returns the merged
    worklist and the subset that was newly appended, in the same dict shape
    the enrollment worklist already uses.
    """
    known = {d.get("fabNr") or d.get("fab") for d in devices}
    known.discard(None)
    adopted = [
        {"fabNr": r["fabNr"], "deviceType": r.get("deviceType", 0), "deviceName": ""}
        for r in mdns_results
        if r.get("fabNr") and r["fabNr"] not in known
    ]
    return devices + adopted, adopted


def _push_unmatched_fab_action(
    expected_fabs: set[str], setup_complete: bool, fab: str,
) -> tuple[str, int]:
    """Decide how loudly to log a push whose fab has no coordinator yet.

    Enrollment creates a device's `/Subscriptions` entry (so the appliance
    starts pushing) before `_setup_cloud` spawns that device's coordinator —
    a push for a fab on our worklist during that window is an expected race,
    not an anomaly. Once setup has finished building every coordinator it
    expects to, a push with no coordinator is unexplained: a foreign
    appliance, or one that failed to enrol.
    """
    if not setup_complete and fab in expected_fabs:
        return "setup_in_progress", logging.DEBUG
    return "unknown", logging.WARNING


async def _setup_cloud(hass: HomeAssistant, entry: MieleLanConfigEntry) -> bool:
    """Run the cloud setup, and release what it started if it does not finish.

    A failure or a cancellation part-way (Home Assistant stopping during
    setup) would otherwise leak a half-started listener, which keeps its mDNS
    registration and bound port, and HA's retry then trips over them
    (issue #2). Closing twice is harmless (MieleLanRuntimeData.async_close).
    """
    runtime = entry.runtime_data = MieleLanRuntimeData()
    try:
        return await _async_setup_cloud(hass, entry, runtime)
    except BaseException:
        await runtime.async_close()
        raise


async def _async_setup_cloud(
    hass: HomeAssistant, entry: MieleLanConfigEntry, runtime: MieleLanRuntimeData
) -> bool:
    """Cloud-pair path: household key already extracted, enrol every device,
    start the push listener, spawn one coordinator per device."""
    group_id: str = entry.data[CONF_GROUP_ID]
    group_key: str = entry.data[CONF_GROUP_KEY]
    devices: list[dict[str, Any]] = list(entry.data.get(CONF_DEVICES) or [])
    ha_fab: str = entry.data[CONF_HA_FAB]
    ha_port: int = entry.data.get(CONF_HA_PORT, DEFAULT_HA_PUSH_PORT)
    # Bootstrap fab→IP map from the direct-keys setup blob, layered under
    # whatever the user has since set via the options flow (Settings →
    # Configure). mDNS results discovered below win over both on collision (a
    # stale cached IP from config-flow time shouldn't beat what the appliance
    # is announcing right now).
    static_ips = configured_addresses(entry)
    remembered_addresses = RememberedAddresses(hass, entry.entry_id)
    remembered = await remembered_addresses.async_load()

    # HA's LAN-facing IP on the interface that routes toward the appliances.
    # If we know any appliance IP, route toward it (multi-homed boxes pick the
    # right interface). Otherwise toward a public IP for now; once the mDNS
    # browse below has found an appliance, setup routes toward that instead.
    route_target = next(iter(static_ips.values()), None) or "1.1.1.1"
    detected_ip = detect_lan_ip(route_target)
    ha_lan_ip, advertise_is_configured = resolve_advertise_ip(
        configured=entry.options.get(CONF_ADVERTISE_ADDRESS), detected=detected_ip,
    )

    # Grab HA's shared zeroconf so we don't create competing instances.
    shared_zc = await ha_zeroconf.async_get_async_instance(hass)

    # Step 1: mDNS browse BEFORE starting the listener. Otherwise our own
    # listener would advertise with the household group and we'd "discover"
    # ourselves as a phantom appliance.
    _LOGGER.info(
        "browsing LAN for household %s (cloud devices listed: %d)",
        group_id, len(devices),
    )
    mdns_results = await mdns_discover_household(
        group_id_hex=group_id,
        group_key_hex=group_key,
        timeout=4.0,
        zeroconf=shared_zc,
        exclude_ha_fab=ha_fab,
        exclude_ip=ha_lan_ip,
        exclude_ip_is_configured=advertise_is_configured,
    )
    mdns_static = {r["fabNr"]: r["host"] for r in mdns_results if r.get("fabNr")}
    advertise_source = (
        "configured via advertise address option" if advertise_is_configured
        else f"auto-detected, routing toward {route_target}"
    )
    if not advertise_is_configured and not static_ips:
        # The public-IP route above picks the default route's interface. On a
        # host with several networks the appliances can sit on another one,
        # and then they cannot reach the address we advertise. Route toward
        # an appliance that just answered instead. Our own listener is not
        # running yet; the browse excluded the first guess, and the
        # `ha_fab` and device-type checks there catch our advertisement at
        # any address.
        toward = detect_lan_ip_toward(mdns_static.values())
        if toward:
            ha_lan_ip = toward
            advertise_source = "auto-detected, routing toward the appliances mDNS found"
    _LOGGER.info("push listener will advertise %s (%s)", ha_lan_ip, advertise_source)
    if mdns_static:
        _LOGGER.info("mDNS resolved %d fab→IP mapping(s): %s",
                     len(mdns_static), mdns_static)
    merged_static_ips = addresses_for_setup(
        discovered=mdns_static, configured=static_ips, remembered=remembered
    )
    devices, adopted = _merge_mdns_adoptions(devices, mdns_results)
    if adopted:
        # The cloud device list is frozen at config-entry creation (issue #37)
        # and can be missing an appliance the cloud never returned — an empty
        # list on an `au` account whose appliances the Miele app shows fine,
        # or a partial list missing one of several appliances. mDNS is
        # authoritative for what is actually on the LAN, so union it in.
        _LOGGER.info(
            "mDNS confirmed %d appliance(s) not in the entry's device list "
            "(%s) — adopting for this setup run",
            len(adopted), ", ".join(d["fabNr"] for d in adopted),
        )
    # An address entered for an appliance neither the cloud nor mDNS knows is
    # the only way to reach it. After the mDNS adoptions, so a fab found both
    # ways keeps the device type its announcement gave.
    devices, pinned = _merge_mdns_adoptions(devices, [{"fabNr": fab} for fab in static_ips])
    if pinned:
        _LOGGER.info(
            "%d appliance(s) with a static IP not in the entry's device list "
            "(%s) — adding them for this setup run",
            len(pinned), ", ".join(d["fabNr"] for d in pinned),
        )

    if not devices:
        # Only now can setup not go on: no source knows of an appliance. Bailing
        # before the mDNS browse (as this used to) made the fallback above dead
        # code, since it is reachable only when the cloud list is empty.
        #
        # Distinguish "no Miele appliances here" from "appliances here, but in a
        # different household". They look identical in the log otherwise, and
        # the second one sends people hunting for an mDNS fault they don't have.
        lan_groups = await mdns_household_ids(timeout=4.0, zeroconf=shared_zc)
        others = sorted(lan_groups - {group_id.upper()})
        if others:
            _LOGGER.error(
                "household %s has no appliances, but this LAN has Miele "
                "appliance(s) in household %s. Your appliances are commissioned "
                "into a group your Miele account does not currently own, so the "
                "cloud cannot hand over its key. Re-pair them in the Miele app "
                "so they join the account's current household, or set the "
                "integration up with 'Paste household credentials' if you can "
                "obtain the GroupKey for %s.",
                group_id, ", ".join(others), others[0],
            )
            return False
        # Nothing answered at all: at startup the appliance or the network may
        # simply not be up yet (#108), so let Home Assistant retry.
        raise ConfigEntryNotReady(
            f"household {group_id} has no appliances yet — the cloud listed none "
            "and no Miele appliance answered mDNS on this LAN. Check that Home "
            "Assistant shares a broadcast domain with the appliances (see the "
            "mDNS notes in the README)."
        )

    # Step 2: bring up the push listener (uses the same shared zeroconf).
    expected_fabs = {d.get("fabNr") or d.get("fab") for d in devices}
    expected_fabs.discard(None)

    async def _on_push(event: PushEvent) -> None:
        coords = runtime.coordinators
        coord = coords.get(event.peer_fab)
        if coord is None:
            action, level = _push_unmatched_fab_action(
                expected_fabs, runtime.setup_complete, event.peer_fab,
            )
            if action == "setup_in_progress":
                _LOGGER.log(
                    level,
                    "push for fab %s ignored — setup still in progress, no "
                    "coordinator yet (expected: %s)",
                    event.peer_fab, sorted(expected_fabs),
                )
            else:
                watcher = runtime.recovery
                if watcher is not None and watcher.notify_push(event.peer_fab):
                    return  # a missed appliance is back; the watcher sets it up
                _LOGGER.log(
                    level,
                    "push for unknown fab %s — no coordinator (known: %s)",
                    event.peer_fab, list(coords.keys()),
                )
            return
        coord.apply_push(event)

    rejected_issue_id = f"push_rejected_{entry.entry_id}"
    # Whether this run raised the push_rejected repair (see below).
    rejected_this_run = False

    def _on_push_rejected(fab: str, reason: str) -> None:
        """A push from `fab` was not acted on: poll it now. Tell the user only
        when its signature did not verify; a repeat may be a real one."""
        coordinator = runtime.coordinators.get(fab)
        if reason == REJECTED_REPLAY:
            if coordinator is not None:
                coordinator.repeated_push_dropped()
            return
        if coordinator is not None:
            coordinator.push_rejected()
        _raise_rejected_repair(fab)

    def _on_answer_rejected(fab: str, reason: str) -> None:
        """An answer from `fab` did not verify: the read that got it failed
        (answer_check.py), so nothing it said is shown. Tell the user."""
        _raise_rejected_repair(fab)

    def _raise_rejected_repair(fab: str) -> None:
        nonlocal rejected_this_run
        rejected_this_run = True
        coordinator = runtime.coordinators.get(fab)
        appliance = (
            coordinator.device_type.name.replace("_", " ").capitalize()
            if coordinator is not None
            else "Miele appliance"
        )
        ir.async_create_issue(
            hass,
            DOMAIN,
            rejected_issue_id,
            # Its fix forgets the remembered trust (repairs.py).
            is_fixable=True,
            data={"entry_id": entry.entry_id},
            severity=ir.IssueSeverity.WARNING,
            translation_key="push_rejected",
            translation_placeholders={"appliance": appliance},
        )

    # The appliances' answers are checked like their pushes, with trust of
    # their own, also remembered across restarts (answer_check.py).
    remembered_answer_trust = RememberedTrust(hass, entry.entry_id, "answer_trust")
    answer_trusted = await remembered_answer_trust.async_load()

    def _on_answer_trust_change(now_trusted: frozenset[str]) -> None:
        hass.async_create_task(remembered_answer_trust.async_save(now_trusted))

    answer_guard = AnswerGuard(
        bytes.fromhex(group_key),
        PushTrust(
            _on_answer_rejected,
            trusted=answer_trusted,
            on_change=_on_answer_trust_change,
            drop_repeats=False,
            what="poll answer",
        ),
    )
    runtime.answer_guard = answer_guard

    # With push updates switched off in the options there is no listener and
    # nothing is registered on the appliances: they are only polled (#104).
    push_enabled = entry.options.get(CONF_PUSH_UPDATES, True)
    listener: MielePushListener | None = None
    if push_enabled:
        # Trust earned in earlier runs (push_trust.py): checked from the first push.
        remembered_trust = RememberedTrust(hass, entry.entry_id)
        trusted = await remembered_trust.async_load()

        def _on_trust_change(now_trusted: frozenset[str]) -> None:
            hass.async_create_task(remembered_trust.async_save(now_trusted))

        listener = MielePushListener(
            our_fab=ha_fab,
            group_id=group_id,
            group_key=group_key,
            host_ip=ha_lan_ip,
            port=ha_port,
            on_push=_on_push,
            zeroconf=shared_zc,
            on_reject=_on_push_rejected,
            trusted=trusted,
            on_trust_change=_on_trust_change,
        )
        runtime.listener = listener
        try:
            await listener.start()
        except OSError as err:
            _LOGGER.error(
                "could not bind push listener on port %d: %s. Another "
                "program on this host is using the port: free it, or "
                "switch off 'Push updates' under Configure and reload Miele@LAN",
                ha_port, err,
            )
            await runtime.async_close()
            return False
        except Exception as err:
            # NotRunningException from zeroconf, or any other startup fault —
            # release whatever the listener already grabbed and ask HA to retry.
            # Without this, the leaked mDNS registration / bound port poisons the
            # next setup attempt (issue #2).
            await runtime.async_close()
            from zeroconf import NotRunningException  # local import — optional dep
            if isinstance(err, NotRunningException):
                raise ConfigEntryNotReady(
                    "HA's shared zeroconf is not running yet — retrying setup"
                ) from err
            raise
    else:
        _LOGGER.info("push updates are switched off in the options: appliances are polled only")

    resolver = DeviceIpResolver(static=merged_static_ips)
    try:
        enrollment_result = await enroll_all(
            devices,
            group_id_hex=group_id,
            group_key_hex=group_key,
            ha_fab=ha_fab,
            ha_hostname=listener.hostname if listener else "",
            ha_port=ha_port,
            resolver=resolver,
            session=async_get_clientsession(hass),
            push=push_enabled,
        )
    except Exception:
        await runtime.async_close()
        raise
    enrolled = enrollment_result.enrolled

    # Remembered across restarts (addresses.py): setup falls back to it when
    # the browse misses an appliance, and removal still knows where to clean
    # up. Merged, not replaced: an appliance asleep now keeps its address.
    runtime.address_sources = {
        ed.fab: address_source(ed.fab, discovered=mdns_static, configured=static_ips)
        for ed in enrolled
    }
    for fab, source in runtime.address_sources.items():
        if source == "remembered":
            _LOGGER.info("[%s] set up at its last known address; mDNS did not answer", fab)
    await remembered_addresses.async_remember({ed.fab: ed.host_ip for ed in enrolled})

    # Tidy up stale subscriptions from prior HA installs / fabs. The Miele
    # firmware never re-uses slot numbers, so leftover subs from an old
    # ha_fab keep accumulating until something deletes them. We sweep them
    # on every entry setup so reload-recovery is automatic.
    # Run only once the appliance has a coordinator, and through its client:
    # that client sends one request at a time, so the sweep queues behind
    # polls and commands instead of overlapping them.
    async def _cleanup(ed: EnrolledDevice) -> None:
        coord = runtime.coordinators.get(ed.fab)
        if coord is None:
            return
        try:
            n = await cleanup_stale_subscriptions(
                host_ip=ed.host_ip, fab=ed.fab,
                group_id_hex=group_id, group_key_hex=group_key,
                our_ha_fab=ha_fab,
                remove_ours=not push_enabled,
                client=coord.client,
            )
            if n:
                _LOGGER.info("[%s] removed %d stale subscription slot(s) at setup", ed.fab, n)
        except Exception as err:  # noqa: BLE001
            _LOGGER.debug("[%s] stale-sub cleanup at setup failed: %s", ed.fab, err)

    refresh_failed: list[FailedDevice] = []
    try:
        coords: dict[str, tuple[MieleLanCoordinator, MieleLanClient]] = {}
        for ed in enrolled:
            client = MieleLanClient.from_hex(
                host=ed.host_ip,
                group_id_hex=group_id,
                group_key_hex=group_key,
                route=ed.fab,
                answer_guard=answer_guard,
            )
            await client.__aenter__()
            runtime.clients.append(client)
            coords[ed.fab] = (
                MieleLanCoordinator(hass, entry, client, fab=ed.fab, enrollment=ed),
                client,
            )

        async def _first_refresh(fab: str, coord: MieleLanCoordinator) -> None:
            await coord.async_config_entry_first_refresh()
            # Registered as soon as it has data, so pushes reach it right away.
            runtime.coordinators[fab] = coord

        # One appliance failing its first refresh (a flaky dryer answering
        # 404 or timing out) used to fail the whole entry, taking every other
        # appliance down with it until Home Assistant's retry. It is now left
        # out like an appliance that could not be enrolled, and the recovery
        # watcher below brings it back. Only no working appliance at all is
        # still ConfigEntryNotReady (further down).
        results = await asyncio.gather(
            *(_first_refresh(fab, coord) for fab, (coord, _client) in coords.items()),
            return_exceptions=True,
        )
        for (fab, (_coord, client)), result in zip(coords.items(), results):
            if not isinstance(result, Exception):
                continue
            _LOGGER.warning("[%s] first refresh failed, leaving it out: %s", fab, result)
            # Its key worked a moment ago during enrollment, so this is the
            # appliance or its connection, not its setup.
            refresh_failed.append(
                FailedDevice(fab=fab, reason=f"first refresh failed: {result}", transient=True)
            )
            runtime.clients.remove(client)
            await _close_client(fab, client)
        for result in results:
            if isinstance(result, BaseException) and not isinstance(result, Exception):
                raise result  # cancellation and the like are not appliance faults
        # Keep the enrollment order, whatever order the refreshes finished in.
        runtime.coordinators = {
            fab: runtime.coordinators[fab] for fab in coords if fab in runtime.coordinators
        }
    except Exception:
        # Any failure here would otherwise leak the listener and all
        # already-opened clients — see issue #2's NotRunningException loop.
        await runtime.async_close()
        raise

    runtime.setup_complete = True

    if not runtime.coordinators:
        # No device reachable on the LAN yet. This is recoverable: an
        # appliance might be powered off, mDNS might be slow to populate,
        # multicast might be temporarily broken. Tear down what we started
        # so we don't leak the listener's mDNS registration + bound port,
        # then raise ConfigEntryNotReady so HA retries on its standard
        # backoff schedule. Users with permanently broken multicast can
        # configure static IPs via the options flow.
        await runtime.async_close()
        raise ConfigEntryNotReady(
            "no Miele devices reachable on the LAN yet — will retry. "
            "Configure static IPs in the integration's options if your "
            "network blocks mDNS/multicast."
        )

    # A repair about rejected pushes belongs to the run that raised it. With
    # trust remembered across restarts (push_trust.py), a push can already
    # have been rejected since the appliances were enrolled above: keep that.
    if not rejected_this_run:
        ir.async_delete_issue(hass, DOMAIN, rejected_issue_id)

    failed = enrollment_result.failed + refresh_failed
    line = summary_line(len(runtime.coordinators), failed)
    _LOGGER.log(logging.WARNING if failed else logging.INFO, line)
    # Earlier versions listed every appliance in one issue, which was deleted
    # and created again whenever that list changed.
    ir.async_delete_issue(hass, DOMAIN, f"{LEGACY_ISSUE_ID_PREFIX}{entry.entry_id}")
    device_types = {d.get("fabNr") or d.get("fab"): d.get("deviceType") for d in devices}
    for f in failed:
        # The id earlier versions used held the fab number, which the
        # diagnostics file must not, and would show the issue twice.
        ir.async_delete_issue(hass, DOMAIN, issue_ids(entry.entry_id, f.fab)[1])
        name = registered_appliance_name(hass, entry.entry_id, f.fab)
        if f.transient and name is not None:
            # Set up before: its device stays, with its entities unavailable
            # until it answers, which is how Home Assistant shows a device it
            # cannot reach. There is nothing for the user to fix, so no issue;
            # one raised earlier is left as it is. The watcher brings it back.
            continue
        ir.async_create_issue(
            hass,
            DOMAIN,
            issue_id(entry.entry_id, f.fab),
            is_fixable=False,
            severity=ir.IssueSeverity.WARNING,
            translation_key="appliance_unreachable" if f.transient else "appliance_not_set_up",
            translation_placeholders=issue_translation_placeholders(
                f, name or model_label(device_types.get(f.fab)),
            ),
        )
    # Only an appliance that set up is known to be fine again.
    for fab in runtime.coordinators:
        for stale in issue_ids(entry.entry_id, fab):
            ir.async_delete_issue(hass, DOMAIN, stale)

    # Released by Home Assistant itself when the entry unloads.
    entry.async_on_unload(entry.add_update_listener(_async_options_updated))
    # Entities gated on ident fields (hood fan, hood filters, extractor speed)
    # are created once below and won't reappear until a reload — give a
    # transient first-refresh /Ident failure a bounded chance to heal first.
    await asyncio.gather(
        *(coord.async_ensure_ident_ready() for coord in runtime.coordinators.values())
    )
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)

    # The stale-subscription sweep only tidies up after other installs, and
    # nothing in setup depends on it, so it runs in the background instead of
    # making setup wait for the slowest appliance. Cancelled if the entry
    # unloads first.
    # Appliances left out after a failed first refresh are skipped: they just
    # failed to answer, and the next setup sweeps them.
    async def _cleanup_all() -> None:
        await asyncio.gather(
            *(_cleanup(ed) for ed in enrolled if ed.fab in runtime.coordinators)
        )

    entry.async_create_background_task(
        hass, _cleanup_all(), name=f"{DOMAIN}_stale_subscription_cleanup"
    )

    # An appliance in another household can't be told apart from one that is
    # off, so look for other households on the LAN and say so once. In the
    # background: it is a 4 s browse that only adds a hint. Appliances whose
    # first refresh failed answered a signed request, so they are ours.
    if enrollment_result.failed:
        entry.async_create_background_task(
            hass,
            _hint_other_households(
                group_id=group_id,
                unenrolled=[f.fab for f in enrollment_result.failed],
                zeroconf=shared_zc,
            ),
            f"{DOMAIN} household check",
        )

    async def _add_missed(fab: str, addresses: list[str]) -> str | None:
        """Set up one appliance this setup missed, leaving the others alone.

        Tries `addresses` in order, then one mDNS browse; only an address
        whose signed `GET /Devices` lists the fab is used. Returns the
        address it was set up at, or None with nothing registered and its
        client closed.
        """
        session = async_get_clientsession(hass)

        async def _enroll(ip: str) -> EnrolledDevice | None:
            result = await enroll_device(
                fab=fab,
                host_ip=ip,
                group_id_hex=group_id,
                group_key_hex=group_key,
                ha_fab=ha_fab,
                ha_hostname=listener.hostname if listener else "",
                ha_port=ha_port,
                session=session,
                push=push_enabled,
            )
            return result if isinstance(result, EnrolledDevice) else None

        ed: EnrolledDevice | None = None
        for ip in dict.fromkeys(addresses):
            if ed := await _enroll(ip):
                break
        if ed is None:
            found = await mdns_discover_household(
                group_id_hex=group_id,
                group_key_hex=group_key,
                timeout=4.0,
                zeroconf=shared_zc,
                exclude_ha_fab=ha_fab,
                exclude_ip=ha_lan_ip,
                exclude_ip_is_configured=advertise_is_configured,
            )
            ip = next((r["host"] for r in found if r.get("fabNr") == fab), None)
            if ip is None or ip in addresses or not (ed := await _enroll(ip)):
                _LOGGER.debug("[%s] no address answered for it", fab)
                return None

        client = MieleLanClient.from_hex(
            host=ed.host_ip, group_id_hex=group_id, group_key_hex=group_key, route=fab,
            answer_guard=answer_guard,
        )
        await client.__aenter__()
        try:
            coord = MieleLanCoordinator(hass, entry, client, fab=fab, enrollment=ed)
            await coord.async_late_first_refresh()
            if coord.last_update_success:
                await coord.async_ensure_ident_ready()
        except BaseException:
            await _close_client(fab, client)
            raise
        if not coord.last_update_success or not coord.ident_ready:
            _LOGGER.debug(
                "[%s] first refresh %s", fab,
                f"failed: {coord.last_exception}" if not coord.last_update_success
                else "left /Ident empty",
            )
            await _close_client(fab, client)
            return None

        runtime.clients.append(client)
        runtime.coordinators[fab] = coord
        # Remembered like the ones setup reached (addresses.py).
        await remembered_addresses.async_remember({fab: ed.host_ip})
        runtime.address_sources[fab] = (
            "configured" if merged_static_ips.get(fab) == ed.host_ip else "discovered"
        )
        for stale in issue_ids(entry.entry_id, fab):
            ir.async_delete_issue(hass, DOMAIN, stale)
        entry.async_create_background_task(
            hass, _cleanup(ed), f"{DOMAIN} stale-subscription cleanup {fab}"
        )
        async_dispatcher_send(hass, appliance_added_signal(entry.entry_id), coord)
        return ed.host_ip

    # Appliances setup could not enrol (off, asleep, flaky Wi-Fi) are set up
    # in place once they are reachable: `_add_missed` enrols that one
    # appliance and the platforms add its entities. A reload would take every
    # other appliance unavailable and enrol each one again.
    missing = expected_fabs - set(runtime.coordinators)
    if missing:
        # Where each missed appliance was last seen: remembered from an earlier
        # setup (addresses.py), enrolled by this one (an appliance whose first
        # refresh failed), configured statically or found by this setup's
        # mDNS browse.
        known_addresses = {
            **remembered,
            **{ed.fab: ed.host_ip for ed in enrolled},
            **merged_static_ips,
        }
        watcher = MissedApplianceWatcher(
            missing_fabs=missing,
            # Only working appliances: a missed one's announcements must count.
            enrolled_ips={
                ed.host_ip for ed in enrolled if ed.fab in runtime.coordinators
            },
            known_addresses={
                fab: ip for fab, ip in known_addresses.items() if fab in missing
            },
            group_id=group_id,
            exclude_ha_fab=ha_fab,
            # Quiet: an appliance that stays off fails this every check, and
            # its unavailable entities already say so.
            probe=lambda ip: signed_get_fabs(
                ip=ip, group_id_hex=group_id, group_key_hex=group_key,
                failure_level=logging.DEBUG,
            ),
            add=_add_missed,
            zeroconf=shared_zc,
            create_task=lambda coro, name: entry.async_create_background_task(
                hass, coro, name
            ),
        )
        runtime.recovery = watcher
        await watcher.async_start()
    return True


async def _hint_other_households(
    *,
    group_id: str,
    unenrolled: list[str],
    zeroconf: Any,
) -> None:
    """Log once when appliances could not be enrolled and this LAN has Miele
    appliances in another household.

    An appliance commissioned into another household fails its signed request,
    so nothing identifies it by fab, and its mDNS hostname comes from its
    Wi-Fi MAC, not the fab. That rules out naming the cause per appliance, but
    the household IDs on the LAN still tell the user where to look. Like the
    hint setup gives when the cloud lists no appliances. Best effort: it only
    adds a hint, so a failed browse is not worth more than a debug line.
    """
    try:
        lan_groups = await mdns_household_ids(timeout=4.0, zeroconf=zeroconf)
    except Exception as err:  # noqa: BLE001 - a hint must never break anything
        _LOGGER.debug("household check after failed enrollment failed: %s", err)
        return
    others = sorted(lan_groups - {group_id.upper()})
    if not others:
        return
    _LOGGER.warning(
        "%d appliance(s) could not be set up (%s), and this LAN has Miele "
        "appliance(s) in household %s, which is not this entry's household "
        "%s. If one of them is yours, it is commissioned into a household "
        "whose key this entry doesn't have. Re-pair it in the Miele app so it "
        "joins the account's current household, or set it up with 'Paste "
        "household credentials' if you can obtain the GroupKey for that "
        "household.",
        len(unenrolled), ", ".join(unenrolled), ", ".join(others), group_id.upper(),
    )


def registered_appliance_name(
    hass: HomeAssistant, entry_id: str, fab: str
) -> str | None:
    """The name Home Assistant shows for this appliance's device (the user's
    own name first), or None if this entry has never set it up.

    Looks only at this entry's devices: an identifier is unique within a
    config entry, not across them, and the registry's lookup by identifier
    alone is deprecated for that reason.
    """
    registry = dr.async_get(hass)
    for device in dr.async_entries_for_config_entry(registry, entry_id):
        if (DOMAIN, fab) in device.identifiers:
            return device.name_by_user or device.name
    return None


async def _async_options_updated(hass: HomeAssistant, entry: ConfigEntry) -> None:
    """Options flow changed the static-IP map — reload so it takes effect."""
    await hass.config_entries.async_reload(entry.entry_id)


async def _close_client(fab: str, client: MieleLanClient) -> None:
    try:
        await client.__aexit__(None, None, None)
    except Exception as err:  # noqa: BLE001
        _LOGGER.debug("[%s] client close raised: %s", fab, err)


async def async_unload_entry(hass: HomeAssistant, entry: MieleLanConfigEntry) -> bool:
    """Unload a config entry."""
    # First, so an appliance being added in place is cancelled and adds no
    # entities to platforms that are unloading.
    if entry.runtime_data.recovery is not None:
        await entry.runtime_data.recovery.async_stop()
    unload_ok = await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
    if not unload_ok:
        return False
    async_remove_services(hass)
    await entry.runtime_data.async_close()
    return True


async def async_remove_entry(hass: HomeAssistant, entry: ConfigEntry) -> None:
    """Called when the user *removes* (not just unloads) the entry.

    We tidy up after ourselves by deleting our `/Subscriptions/` slots on
    every appliance and disabling our SuperVision peer entry. Best-effort —
    failures are logged but never block removal.
    """
    ir.async_delete_issue(hass, DOMAIN, f"{LEGACY_ISSUE_ID_PREFIX}{entry.entry_id}")
    ir.async_delete_issue(hass, DOMAIN, f"push_rejected_{entry.entry_id}")
    remembered_addresses = RememberedAddresses(hass, entry.entry_id)
    try:
        remembered = await remembered_addresses.async_load()
        known_fabs = (
            {d.get("fabNr") or d.get("fab") for d in entry.data.get(CONF_DEVICES) or []}
            | set(remembered)
            | set(configured_addresses(entry))
        )
        for fab in sorted(f for f in known_fabs if f):
            for stale in issue_ids(entry.entry_id, fab):
                ir.async_delete_issue(hass, DOMAIN, stale)
        await _async_remove_registrations(hass, entry, remembered)
    finally:
        await remembered_addresses.async_remove()
        await RememberedTrust(hass, entry.entry_id).async_remove()
        await RememberedTrust(hass, entry.entry_id, "answer_trust").async_remove()


async def _async_remove_registrations(
    hass: HomeAssistant, entry: ConfigEntry, remembered: dict[str, str]
) -> None:
    """Remove this Home Assistant's registration from every reachable appliance."""
    if entry.data.get("flow_kind") != "cloud":
        return
    group_id = entry.data.get(CONF_GROUP_ID)
    group_key = entry.data.get(CONF_GROUP_KEY)
    ha_fab = entry.data.get(CONF_HA_FAB)
    hosts = addresses_for_removal(
        configured=configured_addresses(entry), remembered=remembered
    )
    if not (group_id and group_key and ha_fab and hosts):
        return
    await asyncio.gather(
        *(
            cleanup_stale_subscriptions(
                host_ip=ip, fab=fab,
                group_id_hex=group_id, group_key_hex=group_key,
                our_ha_fab=ha_fab, only_ours=True,
            )
            for fab, ip in hosts.items()
        )
    )
