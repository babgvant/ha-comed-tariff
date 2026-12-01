"""Shared device and availability semantics."""

from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import DOMAIN
from .coordinator import TariffCoordinator


class TariffEntity(CoordinatorEntity[TariffCoordinator]):
    _attr_has_entity_name = True
    _attr_attribution = "Tariff data provided by Commonwealth Edison Company"

    def __init__(self, coordinator: TariffCoordinator, key: str):
        super().__init__(coordinator)
        self._attr_unique_id = f"{coordinator.entry.entry_id}_{key}"
        self._attr_translation_key = key
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, coordinator.entry.entry_id)},
            name="ComEd Tariff",
            manufacturer="Commonwealth Edison Company",
            model="Residential Hourly Pricing",
        )

    @property
    def available(self) -> bool:
        # Source availability is exposed separately; coordinator transport success
        # must not disable the durable last-known-good tariff.
        return True
