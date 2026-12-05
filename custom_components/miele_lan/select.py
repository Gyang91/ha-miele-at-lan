"""Miele@LAN select — hood fan run-on time (Nachlaufzeit).

How long the extraction fan keeps running after it's switched off. Written
over Dop1 (see const.py); the appliance offers exactly the discrete values in
`RUN_ON_TIME_MINUTES`.
"""

from __future__ import annotations


from homeassistant.components.select import SelectEntity, SelectEntityDescription
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .const import RUN_ON_TIME_MINUTES
from .coordinator import MieleLanCoordinator
from .entity import MieleLanEntity, async_setup_appliance_entities
from .runtime import MieleLanConfigEntry

# "off" plus one option per nonzero run-on time, e.g. "5_min", "15_min".
RUN_ON_OPTIONS: dict[str, int] = {
    ("off" if m == 0 else f"{m}_min"): m for m in RUN_ON_TIME_MINUTES
}


async def async_setup_entry(
    hass: HomeAssistant,
    entry: MieleLanConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    def _entities(coord: MieleLanCoordinator) -> list[SelectEntity]:
        entities: list[SelectEntity] = []
        if coord.hood_dop1_supported:
            entities.append(MieleLanFanRunOnSelect(coord))
        return entities

    async_setup_appliance_entities(hass, entry, async_add_entities, _entities)


class MieleLanFanRunOnSelect(MieleLanEntity, SelectEntity):
    """Hood fan run-on time.

    The appliance doesn't report this setting back in /State and the Dop1
    read path only covers Programmierfunktionen, so the entity is optimistic:
    it shows the last value written from Home Assistant, and stays unknown
    until something sets it.
    """

    entity_description = SelectEntityDescription(
        key="fan_run_on_time",
        translation_key="fan_run_on_time",
    )
    _attr_options = list(RUN_ON_OPTIONS)

    def __init__(self, coordinator: MieleLanCoordinator) -> None:
        super().__init__(coordinator, "fan_run_on_time")
        self._attr_current_option: str | None = None

    async def async_select_option(self, option: str) -> None:
        await self.coordinator.client.set_fan_run_on_time(RUN_ON_OPTIONS[option])
        self._attr_current_option = option
        self.async_write_ha_state()
