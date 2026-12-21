<p align="center">
  <img alt="Miele@LAN" src="custom_components/miele_lan/brand/icon@2x.png" width="128"/>
</p>

<h1 align="center">Miele@LAN</h1>

<p align="center">
  <a href="https://github.com/Gyang91/ha-miele-at-lan/releases/latest"><img alt="Latest release" src="https://img.shields.io/github/v/release/Gyang91/ha-miele-at-lan?label=release"/></a>
  <a href="https://github.com/Gyang91/ha-miele-at-lan/actions/workflows/ci.yml"><img alt="CI" src="https://github.com/Gyang91/ha-miele-at-lan/actions/workflows/ci.yml/badge.svg"/></a>
  <a href="https://github.com/Gyang91/ha-miele-at-lan/actions/workflows/validate.yml"><img alt="Validate" src="https://github.com/Gyang91/ha-miele-at-lan/actions/workflows/validate.yml/badge.svg"/></a>
  <a href="https://github.com/Gyang91/ha-miele-at-lan/actions/workflows/security-audit.yml"><img alt="Security audit" src="https://github.com/Gyang91/ha-miele-at-lan/actions/workflows/security-audit.yml/badge.svg"/></a>
  <a href="https://www.home-assistant.io"><img alt="HA 2024.12+" src="https://img.shields.io/badge/HA-2024.12%2B-blue.svg"/></a>
  <a href="LICENSE"><img alt="License" src="https://img.shields.io/github/license/Gyang91/ha-miele-at-lan.svg"/></a>
</p>

Local Home Assistant integration for Miele@home appliances. Talks directly to the appliance over the LAN: no cloud account at runtime, no sidecar server, no Miele 3rd-party API.

Fork of [tiehfood/ha-miele-at-lan](https://github.com/tiehfood/ha-miele-at-lan). Same domain (`miele_lan`), so it replaces the original in place. Version numbers are this fork's own. Differences: [Fork changes](#fork-changes). History: [CHANGELOG.md](CHANGELOG.md).

## Features

- Miele's local REST + DOP2 binary protocol: `MieleH256` HMAC-SHA256 + AES-CBC, signed with the household `GroupKey`.
- Real-time state via Miele's **SuperVision push**. Polling runs alongside: every 60 s, every 10 s while a programme runs on an appliance without push.
- Never wakes an appliance in the background. Waking happens only on a user action (wake button, power switch).
- mDNS auto-discovery (`_mieleathome._tcp`): one config flow adds every appliance in the household.
- Provisioning tool for factory-fresh appliances: `tools/miele_lan_provision.py`.
- Optional Miele cloud OAuth pairing: fetches the household `GroupKey` once; the Miele app keeps working.
- Cooling appliances are read-only (see [Limitations](#limitations)).

## Supported appliances

| Family | Models | Sensors | Controls |
|---|---|---|---|
| **Oven** (incl. steam, combi, microwave) | H7560BP, H7164BP, DGC7860HCXL, DGM7440, … | status, program, phase, remaining/elapsed/start-in, program start/end time, progress, finish time, cavity & core temps, target & core-target, door, signals, light, hours of operation | stop, wake, power, light |
| **Hob** | KM7576, KM7895 FL induction, induction + extractor | per-zone power (1..12 incl. ½ steps, boost/boost+, keep-warm), residual heat, timer, status | — |
| **Dishwasher** | G7000 series, semi-pro/professional | status, program, phase, remaining/elapsed/start-in, program start/end time, progress, finish time, door, signals, AutoDos, salt, rinse aid, lifetime energy & water ¹, energy & water per program ⁵ | start / stop / pause / resume, wake, power, programme ⁶ |
| **Washing machine** | WWG/WWV/WWI/WTV series | status, program, phase, spin speed, target temp, remaining/elapsed/start-in, program start/end time, progress, finish time, door, signals, Smart Grid, TwinDos levels & Wash2Dry ¹, energy & water per program ⁵, hours of operation | start / stop, wake, power ², programme ⁶ |
| **Tumble dryer** | TWC/TWV/TMV series | status, program, phase, drying step, remaining/elapsed/start-in, program start/end time, progress, finish time, door, signals, Smart Grid, Wash2Dry, energy per program & lifetime ¹, hours of operation | start / stop, wake, power ², programme, drying step, DryCare 40 ⁶ |
| **Fridge / freezer / fridge-freezer** | KF 7772 B, K 7000, KFN, KFNS, … | per-zone current & target temp, per-zone door, SuperCool, SuperFreeze, failure | — (see [Limitations](#limitations)) |
| **Wine cabinet** | KWT 6000, KWNS, KWTUS, wine + freezer | per-zone temp, per-zone door, light state | — (see [Limitations](#limitations)) |
| **Hood / range vent** | DA series, EK039W | fan step, light state, grease & charcoal filter use ³ | fan (off / 1-3 / boost, boost 2 where the hood has it) ³, fan run-on time ³, light (dimmable where the hood reports it), power ⁴ |
| **Coffee system** | CVA series | status, Mobile Start | wake, power, light |
| **Dish warmer** | ESW series | status, door | wake, power |

Diagnostic entities (raw enums, WLAN info, push state, firmware version) are created but disabled by default. Enable them per device under **Configure entities**.

1. From DOP2 leaf `2/1585`. Only where the Wi-Fi module exposes DOP2 (not on EK057 washers with firmware 08.x). Read only while the appliance is on; the entities appear once the leaf first answers. Energy in Wh and water in L are the appliance's own counters (`total_increasing`, Energy dashboard ready); program counters restart with each program. Program counters follow the running program (seen on a WCI660 washer and an EK037 dryer; dishwashers report them too) and appear once the appliance first counts; they keep their value after the program ends, also across a restart. A washer or dryer is read about every 10 minutes and never woken, so the value can be up to 10 minutes behind. On the Energy dashboard, add an appliance's lifetime **or** its program sensor, not both, or its use is counted twice. **Energy forecast** and **Water forecast** (diagnostic, in %): the appliance's forecast for the selected programme; the Miele app shows 100 % as five drops. Seen on a WCI660 washing machine (energy and water) and G7655, G7197 and G7650 dishwashers (energy only); they appear once the appliance first reports one, keep their value after the programme ends and, after a Home Assistant restart, until the appliance is read again, and are not meant for the Energy dashboard.
2. DOP2 leaf `2/1586`. Washers, washer-dryers and dryers get **Power** once they have answered the DOP2 device read (`2/1585`), so the first time it can take until the appliance is next switched on; after that they keep it across restarts. Those without DOP2 (the older protocol, the newer W2/T2 machines, EK057 washers such as a WWI860) get none. Tested on an EK037 dryer and (upstream) a WTR870 washer-dryer: off within a second; on via wake-and-retry. Switching on an appliance in deep standby keeps trying for about 45 seconds, in rare cases a little over a minute; one press is enough.
3. Legacy Dop1 protocol, used for hoods reporting `ProtocolVersion 2`, as the official Miele app does. **Grease filter** and **Charcoal filter** show in % how much of the hood's own operating-hour limit each filter has used, and can go above 100 % when a filter is overdue; the 0–4 saturation grades appear only on hoods that report them. Hoods reporting 3/4 keep the read-only fan step and the light, and get a power switch instead.
4. Only for hoods reporting `ProtocolVersion 3/4`. On Dop1 hoods the fan entity covers on/off, and GLOBAL_USER_REQ (the switch's fallback) answers HTTP 404.
5. Older washing machines and dishwashers on the old protocol (`ProtocolVersion 2`), which have no lifetime totals: **Energy consumption** (kWh) and **Water consumption** (L) of the current or last programme (checked on a WMV960 washer and a G6992 dishwasher). They are `total_increasing`, so they can go on the Energy dashboard: each new programme counts as a reset. While the appliance is off they keep their last value, also across a Home Assistant restart. A dishwasher gets them once it is first switched on, and only if it reports the layout they are read from. Washer-dryers and tumble dryers of that generation do not report their use.
6. A **Programme** select, on dishwashers, washing machines, washer-dryers and tumble dryers that list their programmes in DOP2 `2/1584` (checked on a G7655 dishwasher and, upstream, a TWH780WP dryer and a WTR870 washer-dryer). The list is read once per Home Assistant run, the first time the appliance is on and has answered `2/1585`, so the select can take until then to appear; the appliance is never woken for it. Tumble dryers with an EK037 network module, or one Home Assistant cannot identify, get none: a TCR870WP dryer dropped off Wi-Fi for about a minute on a read of `2/1577`. Tumble dryers that report their programme options in DOP2 `2/1574` (upstream: a TWH780WP) also get **Drying step** (only the steps the chosen programme allows, driest first; it shows the step the dryer uses, which DryCare 40 can change) and **DryCare 40** (available only for programmes that offer it). Both follow a programme chosen on the machine, in the Miele app or in Home Assistant; a change made only at the machine can take up to 10 minutes to show. See [Choose and start a program](#choose-and-start-a-program-from-home-assistant).

### Integrated extractor speed (KMDA7634, KMDA7876)

Read-only **Extractor speed** sensor (Off, 1–3, Boost). Discrete steps, not measured airflow. The extractor cannot be changed from Home Assistant, nor from the Miele app. (Earlier versions also had a read-only **Extractor** fan entity showing the same speed; use the sensor instead.)

<!-- ha-marketplace:exclude-start -->
## Installation

### Marketplace (Home Assistant 2026.11 and newer)

The Marketplace replaced HACS in Home Assistant 2026.11. An install made with HACS before the upgrade moved to the Marketplace automatically.

[![Open Marketplace repository on My Home Assistant](https://my.home-assistant.io/badges/marketplace_repository.svg)](https://my.home-assistant.io/redirect/marketplace_repository/?owner=Gyang91&repository=ha-miele-at-lan&category=integration)

Or: **Settings → Marketplace → Add from link** → `https://github.com/Gyang91/ha-miele-at-lan`, type **Integration** → **Install**. The first time, accept the notice "Before you install from the Marketplace"; adding from a link needs a GitHub connection, which Home Assistant asks for.

### HACS (Home Assistant 2026.10 and older)

[![Open in HACS](https://my.home-assistant.io/badges/hacs_repository.svg)](https://my.home-assistant.io/redirect/hacs_repository/?owner=Gyang91&repository=ha-miele-at-lan&category=integration)

Or: HACS → ⋮ → Custom repositories → `https://github.com/Gyang91/ha-miele-at-lan`, type **Integration** → download → restart HA.

### Switching from the original repository

Remove `tiehfood/ha-miele-at-lan` in the Marketplace (or HACS), add this one, install, restart. Config entries, devices and entity IDs are kept.

### Updating

New releases show up like any other Home Assistant update. Install it, then restart Home Assistant when asked.

### Manual

Copy `custom_components/miele_lan/` to `<config>/custom_components/miele_lan/` and restart.
<!-- ha-marketplace:exclude-end -->

### Adding your household

**Settings → Devices & services → Add Integration → Miele@LAN.** Three setup paths:

- **Cloud pairing (recommended).** Log in once with your Miele account; HA fetches the household `GroupKey`, mDNS-discovers every appliance and provisions a SuperVision push listener. The Miele app keeps working. Pick the country your Miele *account* is registered with (the sales company, not necessarily where you live); HA finds the regional backend itself.
- **Paste a pre-obtained token.** An `access_token` from a Miele OAuth flow against `prod.map.miele-iot.com`, used once to fetch the `GroupKey`.
- **Paste household credentials.** `GroupID` + `GroupKey` (e.g. from `MieleRESTServer`). No cloud round-trip; works for every country.

Factory-fresh appliances: run `python tools/miele_lan_provision.py` first. It writes a new `GroupID`/`GroupKey` and binds the appliance to your LAN. The keys are saved to `keys.yaml` in the repository root, which git ignores; pass `--out` (or `--keys` for `verify`) to use another file.

> **Warning:** the appliance does not validate commissioning payloads. An empty `GroupKey` or a `GroupID` of `0` is accepted with `200 OK`; every later write of the real keys is then refused with `403 Forbidden`. Recovery only on the appliance: settings → **Miele@home** → reset, then reconnect in the Miele app. Use `tools/miele_lan_provision.py`, which validates key lengths.

### Supported countries (cloud pairing)

Every sales company Miele's MAP gateway serves, plus the 17 countries a Miele importer serves (66 in all at the time of writing):

```
ae ar at au be bg br ca ch cl cn co cy cz de dk ee eg es fi fr gb ge gr gt hk hr hu
id ie il in is it jp kr kw lb lt lu lv md mt mx my ng nl no nz pa ph pl pt qa ro rs
sa se sg si sk th tr ua us za
```

Check against the live gateway:

```sh
python tools/dump_map_countries.py --check    # exits non-zero if Miele changed anything (importer countries are not checked)
```

Country missing: use **Paste household credentials** (region-independent).

### Capturing the OAuth redirect (cloud pairing)

The login ends with a `miele://oauth2-code/?code=…&state=…` redirect that browsers refuse to open. Grab it from the network log:

1. Open the authorization URL from the config flow in **Chrome / Edge on a desktop**.
2. Open **DevTools → Network** (F12) **before** logging in; enable *Preserve log*.
3. Log in with your Miele account.
4. Find the **last request whose URL starts with `miele://`** (blocked, usually red).
5. Right-click → *Copy → Copy link address*.
6. Paste the full URL into the config flow.

Firefox: DevTools → Network → the blocked `miele://` redirect.

## How to

Entity IDs follow the device name; replace `my_washer` / `my_dryer` with yours.

### Get notified when a program has finished

```yaml
triggers:
  - trigger: state
    entity_id: sensor.my_washer_status
    to: program_ended
actions:
  - action: notify.mobile_app_my_phone
    data:
      message: The washing machine has finished.
```

### Show when the laundry will be done

Add `sensor.my_washer_program_end` to a dashboard (e.g. a Tile card). It shows the expected end time and stays after the program ends until the appliance is switched off. For a delayed start it includes the delay.

### Add the dryer to the Energy dashboard

**Settings → Dashboards → Energy → Individual devices → Add device** → `sensor.my_dryer_lifetime_energy_consumption`. Only for appliances that report the counter (see [Supported appliances](#supported-appliances), footnote 1). For an older washer or dishwasher, add its **Energy consumption** sensor the same way, and its **Water consumption** under **Water consumption** (footnote 5).

### Switch the dryer off after it has finished

```yaml
triggers:
  - trigger: state
    entity_id: sensor.my_dryer_status
    to: program_ended
    for:
      minutes: 30
actions:
  - action: switch.turn_off
    target:
      entity_id: switch.my_dryer_power
```

### Choose and start a program from Home Assistant

1. Switch the appliance on. On a washing machine or dryer, also press its **remote start** (MobileStart) button: `binary_sensor.my_washer_mobile_start` turns on. A dryer refused a programme until MobileStart was active ("Mobile Start is not active on the appliance").
2. Pick the program in `select.my_washer_programme`, where the appliance has it (footnote 6), or on the panel. On a dryer, set **Drying step** and **DryCare 40** after the program. Choosing a program never starts it, and is only possible while the appliance is on and not running.
3. Press `button.my_washer_start` (or use it in an automation).

Start needs remote control enabled on the appliance, and is refused while mobile start is off or a delayed start is set; the error names the reason.

## Limitations

- **Fridges, freezers and wine cabinets are read-only.** K7000/EasyControl firmware (XKM `EK057*`) has no LAN write path; every PUT/POST returns HTTP 403 (verified on a KF 7772 B). The Miele app writes via a device-initiated cloud WebSocket. [Miele's documentation](https://www.miele.de/support/customer-assistance/app-1199/alle_kategorien/mobilecontrol_und_mobilestart-132299522827): MobileStart is permanently on and not togglable on cooling appliances. State changes still arrive in real time via push.
- **Washers with an EK057 module (firmware 08.x)** expose no DOP2 at all (no `DOP2` resource, every leaf 404). Without DOP2: no TwinDos levels, no energy/water, no Wash2Dry, no power switch. Over `/State` they accept `{"DeviceAction": 2}` but stay off, and refuse `{"DeviceAction": 3}` with HTTP 400. Tested on a WWI860.
- **Energy and water** need DOP2 `2/1585` or, on old-protocol washing machines and dishwashers, `/State.ExtendedState` (footnote 5).
- **Ovens on the old protocol** that report no cavity or core temperature in `/State` get them from `/State.ExtendedState`, as the Miele app does (checked on a H6800BMX). A H6800BMX gets no light entity: it always reports the light off and refuses to switch it.
- **Program selection only where the appliance lists its programs** (footnote 6). A WCR890 washer's `2/1577` did not follow its panel, so on some models the **Programme** select may not show what the panel shows. For appliances without the select, the experimental `miele_lan.select_program` service (**Select programme (experimental)**) writes a program number to DOP2 `2/1577`, the way the Miele app does, but never starts it. It returns the HTTP status and the leaf before and after, so you can see whether your appliance accepts it.
- **No firmware update trigger.** `/Update/` is read-only.
- **`Mobile Controllable`** must be enabled on the panel for writes to cycle appliances (oven, dishwasher, washer, dryer).
- **One household per HA install, and one HA install per household.** If two Home Assistant installs run Miele@LAN on the same appliances, each removes the other's push registration when it starts; the other then falls back to polling.
- **Removing Miele@LAN** removes Home Assistant's registration from every appliance it has reached since Home Assistant started. An appliance that is switched off at that moment keeps it until the next setup clears it.
- **mDNS required.** HA and the appliances must share a broadcast domain (same VLAN, no Docker bridge, no IoT-VLAN isolation). Semi-professional appliances (e.g. the PG8133 dishwasher) announce themselves as `_mielesemiprof._tcp` instead of `_mieleathome._tcp`; both are found.

## Troubleshooting

**Asking for help with an appliance.** Settings → Devices & services → **Miele@LAN** → ⋮ → **Download diagnostics**, and attach the file. It contains no keys, household ID, addresses, appliance names or serial numbers.

**Appliance not discovered.** Check that HA receives Miele mDNS (HA terminal app or SSH):

```sh
# Home Assistant OS / Debian / most Linux
avahi-browse -rt _mieleathome._tcp
# macOS
dns-sd -B _mieleathome._tcp local.
```

Nothing listed: the network drops multicast. Usual causes: IGMP snooping without an IGMP querier, a VLAN ACL, an mDNS-blocking firewall rule, HA in a Docker bridge (use `network_mode: host`).

**"household … has no appliances".** Check the log for a second line naming a *different* household: the appliances were commissioned into an earlier household than the one your account owns. Re-pair them in the Miele app, or use **Paste household credentials** with the GroupKey of the household they advertise. If no Miele appliance answered mDNS at all, it is a network problem (see above).

**One appliance missing.** The integration raises a **repair issue** naming it. Usually the appliance was never fully commissioned: its mDNS TXT record shows `group=` with nothing after it (compare with a working appliance using the commands above). Fix: appliance settings → **Miele@home** → reset, then reconnect in the Miele app.

**Push not working (updates only every 60 s).** Enable `Mobile Controllable` on the appliance; make sure HA's listener port (default 18082) is reachable from the appliance subnet. The diagnostic **Push status** sensor shows **Push active** (state `push_active`) when push works. The other states: **Push ready, no update yet** (`push_ready`), **Basic push, no update yet** (`subs_ready`, normal for some models), **Polling only** (`polling`).

**Ruling push updates out.** When troubleshooting an appliance problem, Settings → Devices & services → **Miele@LAN** → **Configure**, switch off **Push updates**. Home Assistant then registers nothing on the appliances (and removes a registration it made before) and asks each one for its state itself: once a minute, and every 10 seconds while a programme runs. It applies to all appliances; saving reloads the integration. Leave it on otherwise.

**"could not bind push listener on port 18082".** Another program on the Home Assistant host already uses that port. Free it, or switch off **Push updates** under **Configure**, then reload Miele@LAN.

**`HTTP error 403` on writes.** `Mobile Controllable` is off on the panel. Cooling appliances always answer 403 (see [Limitations](#limitations)).

**Debug logs:**

```yaml
logger:
  logs:
    custom_components.miele_lan: debug
```

**Raw data for bug reports.** Services `miele_lan.dump_dop2_leaf` (**Dump DOP2 leaf**) and `miele_lan.dump_rest_resource` (**Dump REST resource**) read one DOP2 leaf or REST resource and return it (read-only). In their result, every serial number of the household's appliances, and every `FabNumber` value, is replaced with `X` characters of the same length, so the result can be pasted into a public issue.

**Answers show "mismatched" in diagnostics.** Under `answer_signature_checks`, Download diagnostics counts, per appliance and kind of answer (`State`, `Ident`, `DOP2`, ...), which signed form its answers use. This changes nothing for the appliance: answers are never refused. To help confirm how appliances sign them, if a kind only shows `mismatched`, find the real form from a packet capture, on your own machine: capture a minute of polling (`tcpdump -i any -s 0 -w miele.pcap host <appliance-ip> and port 80`, for example from the Advanced SSH & Web Terminal add-on), then run `python3 tools/check_answer_signature.py miele.pcap --config-entries /config/.storage/core.config_entries` from a copy of this repository (needs the `cryptography` package). Report only what it prints: it holds no key, no signature and no appliance data. Never share the capture together with your key.

## Development

```sh
git clone https://github.com/Gyang91/ha-miele-at-lan
cd ha-miele-at-lan
python3.14 -m venv .venv && . .venv/bin/activate
pip install -r requirements_test.txt
pytest tests/ -q
```

Parser and protocol tests need no running Home Assistant.

## Fork changes

Differences from upstream [tiehfood/ha-miele-at-lan](https://github.com/tiehfood/ha-miele-at-lan). The fork branched at v1.17.1 and takes upstream changes by cherry-pick, not merge; the upstream fixes that apply to this fork, up to v1.34.0, are included, and selected fixes from later releases up to v1.51.0 (for example programme names, cooling super modes, hob timers, dryer Hygiene dry, older warming drawers and coffee machines switched on the way the app does, the IP address on the device card). Later upstream releases restructured much of the code; the rest of them is not ported yet.

| Area | Change |
|---|---|
| Standby | Background polling never wakes an appliance. DOP2 `2/1585` is skipped while the appliance is off; a 500 while idle means "asleep" and never latches the leaf unsupported. Before, `PUT /State {"DeviceAction": 2}` every 10 minutes kept washers, dryers and dishwashers out of standby (drum light switching on at night). |
| Polling | Push no longer restarts the poll timer, so poll-only data (DOP2 `2/1585`, WLAN, hours of operation) stays current during a program. |
| Entities | DOP2 `2/1585` entities appear once the leaf first answers, not only at setup. TwinDos entities only on washers. |
| New sensors | Program start / end time (all cycle appliances), Smart Grid, energy and water per program and lifetime. |
| New controls | Power switch for tumble dryers. Programme select; Drying step select and DryCare 40 switch for tumble dryers (ported from upstream, see footnote 6). |
| Reliability | Miele@LAN remembers where it last reached each appliance (only addresses the appliance answered on, kept across restarts). If the short mDNS search at startup misses an appliance, it is set up at that address; what the appliance announces now, or an address you pinned, always wins. An appliance with no known address yet (or that is off) is set up by itself once it is reachable again (looked for every 5 minutes; a reload of the integration), instead of staying missing until a manual reload. Static IPs are rarely needed; the options name each field by your appliance's name. An appliance the options do not list goes in their **Other appliances** box, one `fabnumber=IP address` line each (the fab number has 12 digits); it is then set up at that address, so remove its line once the appliance is gone. All network errors reported readably; one request at a time per appliance. A command the appliance acknowledges but refuses (a `Failure` entry) is reported as an error instead of looking successful. |
| Diagnostics | **Download diagnostics** on the Miele@LAN entry (Settings → Devices & services → Miele@LAN → ⋮). It shows what decides an appliance's entities: protocol version, Wi-Fi module, firmware, the raw `/State` and the length of its `ExtendedState`, how each optional DOP2 read went (answered, failing, given up), and the values read from `2/1585`. Keys, the household ID, addresses, the names you gave appliances and serial numbers are removed, also from the ids of repair issues Home Assistant adds to the file. |
| Security | No Miele cloud token is stored or renewed after setup. Removing the integration gives up on an appliance that does not answer instead of waiting minutes. Push signatures are checked: a status push whose signature does not match the household key (altered, or sent by another device on the network) is ignored. An exact repeat of a recent push is dropped and the appliance read again at once, since a real change and back within a second repeats a push too. This does not stop a push recorded before the last restart: its signed date is not yet checked, as appliance clocks can be off (Download diagnostics shows by how much). Each appliance first earns trust (20 verified pushes in a row), which is remembered across restarts, so a push is checked from the first one after a restart. Until an appliance has earned it, one that signs differently (another model) is not checked in that run, so a real push is not lost. An ignored push switches that appliance to polling at once and raises a repair; if it keeps coming back after a firmware update of the appliance, the repair's **Submit** lets it earn trust again. The appliance's answers to Miele@LAN's own status requests are not refused: how appliances sign them is not confirmed yet, so their signatures are only checked and counted, per appliance and kind of answer, and every answer is used as before. The Miele app is not affected. Download diagnostics shows, per appliance, whether its pushes are checked and which signed form its answers use. |
| Code | Typed `entry.runtime_data`, shared error mapping, unused imports removed. |
| Maintenance | Weekly upstream sync: upstream commits that apply cleanly and pass the tests on their own are cherry-picked and merged through a pull request; the rest is listed in the *Upstream changes to review* issue for a manual port (skipped ones in `.github/upstream-ignore.txt`), release-please releases, CI (Python 3.14 / HA 2026.11), HACS + hassfest validation, daily security audit (pip-audit, OSV-Scanner, Gitleaks, dependency review), Dependabot. |

Releases follow conventional commits: `feat:`, `fix:` and `perf:` release; `chore:`, `ci:`, `docs:` and `test:` do not.

## Disclaimer

This project is independent and not affiliated with, endorsed by, or supported by Miele & Cie. KG. **Miele®** and **Miele@home®** are registered trademarks of Miele & Cie. KG; the appliance model names (KM, H, DGC, G, WWG, TWC, KF, KFN, KWT, KWNS, ESW, CVA, DA) are likewise Miele trademarks used here purely for identification. Use of this software may void your appliance warranty — use at your own risk.

The brand icons at `custom_components/miele_lan/brand/` (also shown at the top of this page) are the property of Miele & Cie. KG and are bundled so Home Assistant can show the manufacturer logo on the device card. If a Miele representative would like them removed or replaced, please open an issue.

## Credits

Built on years of prior reverse-engineering. Thanks to:

- **[akappner](https://github.com/akappner)** — [`MieleRESTServer`](https://github.com/akappner/MieleRESTServer), [`asyncmiele`](https://pypi.org/project/asyncmiele/), and [`dop2rs`](https://github.com/akappner/dop2rs). Original public RE of `MieleH256`, DOP2, and the provisioning flow.
- **[schneidair](https://community.home-assistant.io/u/schneidair)** — independent discovery of the `MielePairing:Pairing` auth on EK057S.
- **[ajander](https://community.home-assistant.io/u/ajander)** — SpeedOven commissioning pcap.
- **[astrandb](https://github.com/astrandb)** + the HA core Miele maintainers — upstream cloud integration and [`pymiele`](https://pypi.org/project/pymiele/), used here for cross-reference.
- **[tiehfood](https://github.com/tiehfood)** — the original Miele@LAN integration this fork is based on.
- **HA Community thread [#840093](https://community.home-assistant.io/t/mielerestserver-miele-home-without-cloud-possible/840093)** contributors — for surfacing SuperVision, model quirks, and the OTA hosts.
