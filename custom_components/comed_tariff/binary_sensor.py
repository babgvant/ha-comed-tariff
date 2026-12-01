"""Always-available tariff health diagnostics."""

from homeassistant.components.binary_sensor import BinarySensorDeviceClass, BinarySensorEntity
from homeassistant.helpers.entity import EntityCategory

from .entity import TariffEntity
from .state import stale

PARALLEL_UPDATES = 0


async def async_setup_entry(hass, entry, async_add_entities):
    async_add_entities(
        [
            TariffBinarySensor(entry.runtime_data, key)
            for key in ("stale", "update_failed", "approval_pending")
        ]
    )


class TariffBinarySensor(TariffEntity, BinarySensorEntity):
    _attr_device_class = BinarySensorDeviceClass.PROBLEM
    _attr_entity_category = EntityCategory.DIAGNOSTIC

    def __init__(self, coordinator, key):
        super().__init__(coordinator, key)
        self.key = key

    @property
    def is_on(self):
        state = self.coordinator.data
        if self.key == "stale":
            return stale(
                state,
                self.coordinator.period,
                bool(state["error"]) or not self.coordinator.last_update_success,
            )
        if self.key == "approval_pending":
            return bool(state["quarantine"])
        return bool(state["error"]) or not self.coordinator.last_update_success

    @property
    def extra_state_attributes(self):
        return (
            {
                "reason": self.coordinator.data["error"]
                or (
                    str(self.coordinator.last_exception)
                    if self.coordinator.last_exception
                    else None
                )
            }
            if self.key == "update_failed"
            else None
        )
