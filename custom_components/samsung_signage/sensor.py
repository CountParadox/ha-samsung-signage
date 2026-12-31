"""Sensors for Samsung signage displays."""

from __future__ import annotations

from homeassistant.components.sensor import (
    SensorDeviceClass,
    SensorEntity,
    SensorStateClass,
)
from homeassistant.const import EntityCategory, UnitOfTemperature, UnitOfTime
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .api import CMD_ERRORS, CMD_PANEL_TIME
from .coordinator import SamsungSignageConfigEntry, SamsungSignageCoordinator
from .entity import SamsungSignageEntity


async def async_setup_entry(
    hass: HomeAssistant,
    entry: SamsungSignageConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    coordinator = entry.runtime_data
    async_add_entities(
        [SamsungTemperatureSensor(coordinator), SamsungPanelTimeSensor(coordinator)]
    )


class SamsungTemperatureSensor(SamsungSignageEntity, SensorEntity):
    """Internal temperature reported by the display."""

    _attr_device_class = SensorDeviceClass.TEMPERATURE
    _attr_state_class = SensorStateClass.MEASUREMENT
    _attr_native_unit_of_measurement = UnitOfTemperature.CELSIUS
    _attr_entity_category = EntityCategory.DIAGNOSTIC
    _command = CMD_ERRORS

    def __init__(self, coordinator: SamsungSignageCoordinator) -> None:
        super().__init__(coordinator, "temperature")

    @property
    def native_value(self) -> int | None:
        status = self.coordinator.raw(CMD_ERRORS)
        return status[4] if status and len(status) > 4 else None


class SamsungPanelTimeSensor(SamsungSignageEntity, SensorEntity):
    """How long the panel has been on in total."""

    _attr_device_class = SensorDeviceClass.DURATION
    _attr_state_class = SensorStateClass.TOTAL_INCREASING
    _attr_native_unit_of_measurement = UnitOfTime.HOURS
    _attr_suggested_display_precision = 0
    _attr_entity_category = EntityCategory.DIAGNOSTIC
    _command = CMD_PANEL_TIME

    def __init__(self, coordinator: SamsungSignageCoordinator) -> None:
        super().__init__(coordinator, "panel_time")

    @property
    def native_value(self) -> float | None:
        # Counted in steps of ten minutes.
        raw = self.coordinator.raw(CMD_PANEL_TIME)
        return round(int.from_bytes(raw, "big") / 6, 1) if raw else None
