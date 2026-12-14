"""Energy / water totals from DOP2 2/1585: lifetime from device attributes
5 and 6, the running programme from prog fields 10 and 11."""

import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from custom_components.miele_lan import sensor  # noqa: E402
from custom_components.miele_lan.const import MieleAppliance  # noqa: E402
from custom_components.miele_lan.coordinator import MieleLanData  # noqa: E402
from custom_components.miele_lan.dop2 import (  # noqa: E402
    parse_global_device_context,
    program_consumption_advertised,
)

FIXTURES = Path(__file__).parent / "fixtures"


def _ctx(name: str) -> dict:
    raw = (FIXTURES / name).read_text().replace("\n", "").replace(" ", "")
    return parse_global_device_context(bytes.fromhex(raw))


@pytest.mark.parametrize("fixture,energy_wh,water_l", [
    # G7655 values match the Miele app on the capture date (upstream PR #63).
    ("g7655_dop2_1585.hex", 182600, 2447),
    # EK037 tumble dryer: keeps energy (~231 kWh fits ~0.4 kWh per run in
    # the app), keeps no water counter.
    ("ek037_tumble_dryer_dop2_1585.hex", 231112, None),
    # A washer-dryer capture without these attributes.
    ("wtw870_dop2_1585.hex", None, None),
    # WCI660: RequestMask 0 on energy, IntType 0 on both. The fork once read
    # field 1 as "kept" and missed this washer's 1.9 MWh.
    ("wci660_dop2_1585_running.hex", 1904007, 93023),
    # WEJ885 tags its energy 46 (GLOBAL_VALINT_ECO_ENERGY_WATT).
    ("wej885_dop2_1585.hex", 114805, 9052),
])
def test_lifetime_counters(fixture: str, energy_wh, water_l) -> None:
    ctx = _ctx(fixture)
    assert ctx["lifetime_energy_wh"] == energy_wh
    assert ctx["lifetime_water_l"] == water_l


def test_program_counter_rises_with_the_lifetime_counter() -> None:
    """Two captures of one drying run, about 20 minutes apart."""
    before = _ctx("ek037_tumble_dryer_dop2_1585.hex")
    after = _ctx("ek037_tumble_dryer_dop2_1585_later.hex")
    assert (before["program_energy_wh"], after["program_energy_wh"]) == (56, 109)
    assert after["lifetime_energy_wh"] - before["lifetime_energy_wh"] == 53
    assert after["program_energy_wh"] - before["program_energy_wh"] == 53
    # The dryer keeps no water counter: an untagged 0, never advertised.
    assert after["program_water_l"] == 0
    assert not program_consumption_advertised(after, 11)


@pytest.mark.parametrize(("name", "energy_wh", "water_l"), [
    ("wci660_dop2_1585_running.hex", 19, 6),
    ("wci660_dop2_1585_running_27min.hex", 785, 16),
    ("wci660_dop2_1585_program_ended.hex", 855, 36),
])
def test_program_counter_follows_the_running_programme(name, energy_wh, water_l) -> None:
    """One WCI660 wash. Its device attributes 3/4 keep the previous
    programme's 170 Wh / 29 L until this one ends, so they are not read."""
    ctx = _ctx(name)
    assert (ctx["program_energy_wh"], ctx["program_water_l"]) == (energy_wh, water_l)


def test_dishwashers_tag_their_program_counters() -> None:
    ctx = _ctx("g7655_dop2_1585.hex")
    assert (ctx["program_energy_wh"], ctx["program_water_l"]) == (600, 8)
    assert program_consumption_advertised(ctx, 10)


def test_an_idle_untagged_zero_does_not_advertise_a_counter() -> None:
    """An idle WEJ885 sends 0 whether or not it counts; its attrs 3/4 still
    hold the last programme (375 Wh / 52 L)."""
    ctx = _ctx("wej885_dop2_1585.hex")
    assert (ctx["program_energy_wh"], ctx["program_water_l"]) == (0, 0)
    assert not program_consumption_advertised(ctx, 10)
    assert not program_consumption_advertised(ctx, 11)
    keys = _keys(_Coord(MieleAppliance.WASHING_MACHINE, ctx))
    assert keys.isdisjoint({"program_energy", "program_water"})


def test_dryer_parse_keeps_wash2dry() -> None:
    assert _ctx("ek037_tumble_dryer_dop2_1585.hex")["wash2dry_state"] == "active"


class _Coord:
    def __init__(self, device_type: MieleAppliance, ctx: dict) -> None:
        from types import SimpleNamespace

        self.data = MieleLanData()
        self.data.ident = {"device_type": int(device_type)}
        self.data.device_context = ctx
        self.device_type = device_type
        self.client = SimpleNamespace(route="000000000001", host="192.0.2.1")


def _keys(coord) -> set[str]:
    return {e.entity_description.key for e in sensor._device_context_sensors(coord)}


def test_dryer_gets_energy_but_no_water_sensors() -> None:
    keys = _keys(_Coord(MieleAppliance.TUMBLE_DRYER, _ctx("ek037_tumble_dryer_dop2_1585.hex")))
    assert {"lifetime_energy", "program_energy"} <= keys
    assert keys.isdisjoint({"lifetime_water", "program_water"})


def test_dishwasher_gets_both_sensors() -> None:
    keys = _keys(_Coord(MieleAppliance.DISHWASHER, _ctx("g7655_dop2_1585.hex")))
    assert {"lifetime_energy", "lifetime_water"} <= keys


def test_no_sensor_without_the_counter() -> None:
    keys = _keys(_Coord(MieleAppliance.WASHER_DRYER, _ctx("wtw870_dop2_1585.hex")))
    assert keys.isdisjoint({"lifetime_energy", "lifetime_water"})


def test_energy_sensor_is_energy_dashboard_ready() -> None:
    from homeassistant.components.sensor import SensorDeviceClass, SensorStateClass

    (d,) = [d for d in sensor.DEVICE_CONTEXT_SENSORS if d.description.key == "lifetime_energy"]
    assert d.description.device_class is SensorDeviceClass.ENERGY
    assert d.description.state_class is SensorStateClass.TOTAL_INCREASING
    assert d.description.native_unit_of_measurement == "Wh"


def _prog_ctx(field: int, mask: int, value, tag: int) -> dict:
    return {"prog": {field: (0x10, {1: (2, mask), 2: (5, value), 3: (4, tag)})}}


def test_a_counter_in_an_unknown_unit_creates_no_entity() -> None:
    """45 is GLOBAL_VALINT_ECO_ENERGY_KWH: never guessed, so never shown;
    an entity for it could only ever be unknown."""
    from custom_components.miele_lan.dop2 import _program_consumption

    ctx = _prog_ctx(10, 8, 1, 45)
    assert _program_consumption(ctx["prog"], 10) is None
    assert not program_consumption_advertised(ctx, 10)
    assert program_consumption_advertised(_prog_ctx(10, 8, 1, 121), 10)


def test_a_non_number_forecast_is_not_read() -> None:
    from custom_components.miele_lan.dop2 import _eco_forecast

    assert _eco_forecast(_prog_ctx(8, 8, True, 0)["prog"], 8) is None
    assert _eco_forecast(_prog_ctx(8, 8, 40, 0)["prog"], 8) == 40
