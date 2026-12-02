"""Tariff breakdown and optional price sensors consuming existing HA entities."""

from __future__ import annotations

from datetime import datetime, timedelta
from decimal import Decimal
from typing import Any

from homeassistant.components.sensor import SensorDeviceClass, SensorEntity, SensorStateClass
from homeassistant.core import callback
from homeassistant.helpers.entity import EntityCategory
from homeassistant.helpers.event import async_track_state_change_event, async_track_time_interval
from homeassistant.util import dt as dt_util

from .const import PRICE_KEYS, RATE_UNIT
from .engine import Snapshot, calculate, marginal_price
from .entity import TariffEntity

PARALLEL_UPDATES = 0
TIME_KEYS = ("last_checked", "last_updated", "last_successful_retrieval")


async def async_setup_entry(hass, entry, async_add_entities):
    coordinator = entry.runtime_data
    entities = [
        TariffSensor(coordinator, key) for key in (*PRICE_KEYS, "effective_date", *TIME_KEYS)
    ]
    for key, setting in (
        ("current_grid_price", "current_source"),
        ("estimated_hourly_grid_price", "estimated_source"),
    ):
        if coordinator.settings[setting]:
            entities.append(WholesaleSensor(coordinator, key, coordinator.settings[setting]))
    async_add_entities(entities)


class TariffSensor(TariffEntity, SensorEntity):
    def __init__(self, coordinator, key):
        super().__init__(coordinator, key)
        self.key = key
        if key in PRICE_KEYS:
            self._attr_native_unit_of_measurement = RATE_UNIT
            self._attr_state_class = SensorStateClass.MEASUREMENT
            self._attr_suggested_display_precision = 5
            self._attr_icon = "mdi:currency-usd"
        else:
            self._attr_entity_category = EntityCategory.DIAGNOSTIC
            self._attr_device_class = (
                SensorDeviceClass.DATE if key == "effective_date" else SensorDeviceClass.TIMESTAMP
            )

    @property
    def available(self) -> bool:
        state = self.coordinator.data
        return bool(
            state and (state.get(self.key) if self.key in TIME_KEYS else state.get("active"))
        )

    @property
    def native_value(self):
        state = self.coordinator.data
        if self.key in TIME_KEYS:
            return datetime.fromisoformat(state[self.key]) if state[self.key] else None
        if not state["active"]:
            return None
        snapshot = Snapshot.from_dict(state["active"])
        if self.key == "effective_date":
            return snapshot.period
        return calculate(snapshot)[self.key]

    @property
    def extra_state_attributes(self) -> dict[str, Any] | None:
        if self.key != "grid_adder" or not (active := self.coordinator.data.get("active")):
            return None
        return {
            "billing_period": active["period"][:7],
            "service_class": active["service_class"],
            "manual_override": any(c["manual"] for c in active["components"]),
            "calculation": "marginal import adder; excludes wholesale, fixed and capacity costs",
            **self.coordinator.data.get("active_context", {}),
        }


class WholesaleSensor(TariffSensor):
    """Freshness uses last_reported so repeated equal prices count as updates."""

    def __init__(self, coordinator, key: str, source_entity: str):
        super().__init__(coordinator, "grid_adder")
        self.key = key
        self.source_entity = source_entity
        self._attr_unique_id = f"{coordinator.entry.entry_id}_{key}"
        self._attr_translation_key = key

    async def async_added_to_hass(self) -> None:
        await super().async_added_to_hass()
        self.async_on_remove(
            async_track_state_change_event(self.hass, [self.source_entity], self._source_changed)
        )
        # A source can stop sending updates; expire it without waiting for an event.
        self.async_on_remove(
            async_track_time_interval(self.hass, self._source_changed, timedelta(seconds=15))
        )

    @callback
    def _source_changed(self, event) -> None:
        self.async_write_ha_state()

    @property
    def available(self) -> bool:
        return self.native_value is not None

    @property
    def native_value(self) -> Decimal | None:
        active = self.coordinator.data.get("active")
        source = self.hass.states.get(self.source_entity)
        if not active or not source:
            return None
        reported = getattr(source, "last_reported", source.last_updated)
        age = (dt_util.utcnow() - reported).total_seconds()
        return marginal_price(
            calculate(Snapshot.from_dict(active))["grid_adder"],
            source.state,
            source.attributes.get("unit_of_measurement"),
            age,
        )

    @property
    def extra_state_attributes(self):
        return {
            "wholesale_source": self.source_entity,
            "freshness_seconds": 180,
            "price_kind": "current estimate; not completed-hour settlement",
        }
