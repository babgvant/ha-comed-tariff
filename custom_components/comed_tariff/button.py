"""Manual refresh and explicit approval of a valid material change."""

from homeassistant.components.button import ButtonEntity
from homeassistant.helpers.entity import EntityCategory

from .entity import TariffEntity

PARALLEL_UPDATES = 1


async def async_setup_entry(hass, entry, async_add_entities):
    async_add_entities(
        [
            TariffButton(entry.runtime_data, "refresh"),
            TariffButton(entry.runtime_data, "approve_update"),
        ]
    )


class TariffButton(TariffEntity, ButtonEntity):
    _attr_entity_category = EntityCategory.CONFIG

    def __init__(self, coordinator, key):
        super().__init__(coordinator, key)
        self.key = key
        self._attr_icon = "mdi:refresh" if key == "refresh" else "mdi:check"

    async def async_press(self) -> None:
        if self.key == "refresh":
            await self.coordinator.async_request_refresh()
        else:
            await self.coordinator.async_approve()
