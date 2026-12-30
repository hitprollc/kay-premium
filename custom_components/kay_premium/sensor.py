"""One sensor: how many things need attention. Its attributes feed the panel."""

from __future__ import annotations

from homeassistant.components.sensor import SensorEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.dispatcher import async_dispatcher_connect

from . import SIGNAL


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry, async_add_entities) -> None:
    async_add_entities([AdviceSensor(entry)])


class AdviceSensor(SensorEntity):
    _attr_name = "Kay Premium konsèy"
    _attr_icon = "mdi:shield-home"
    _attr_should_poll = False
    _unrecorded_attributes = frozenset({"problems", "checked", "mode_at", "outage"})

    def __init__(self, entry: ConfigEntry) -> None:
        self._manager = entry.runtime_data
        self._attr_unique_id = f"{entry.entry_id}_advice"

    async def async_added_to_hass(self) -> None:
        self.async_on_remove(async_dispatcher_connect(self.hass, SIGNAL, self.async_write_ha_state))

    @property
    def native_value(self) -> int:
        return len(self._manager.problems)

    @property
    def extra_state_attributes(self) -> dict:
        m = self._manager
        return {"problems": m.problems[:20], "mode": m.mode, "mode_at": m.mode_at, "checked": m.checked, "outage": m.outage}
