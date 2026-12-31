"""Binary sensors for Samsung signage displays."""

from __future__ import annotations

from homeassistant.components.binary_sensor import (
    BinarySensorDeviceClass,
    BinarySensorEntity,
)
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .api import CMD_ERRORS
from .coordinator import SamsungSignageConfigEntry, SamsungSignageCoordinator
from .entity import SamsungSignageEntity

# Position in the status reply; 1 means a fault for each of these.
FAULTS = {"lamp": 0, "temperature": 1, "brightness_sensor": 2, "fan": 5}
SIGNAL = 3


async def async_setup_entry(
    hass: HomeAssistant,
    entry: SamsungSignageConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    coordinator = entry.runtime_data
    async_add_entities([SamsungSignalSensor(coordinator), SamsungFaultSensor(coordinator)])


class SamsungSignalSensor(SamsungSignageEntity, BinarySensorEntity):
    """Whether the current input has a picture signal."""

    _command = CMD_ERRORS

    def __init__(self, coordinator: SamsungSignageCoordinator) -> None:
        super().__init__(coordinator, "signal")

    @property
    def is_on(self) -> bool | None:
        status = self.coordinator.raw(CMD_ERRORS)
        # 2 is sent for apps, which have no signal.
        if not status or len(status) <= SIGNAL or status[SIGNAL] > 1:
            return None
        return status[SIGNAL] == 0


class SamsungFaultSensor(SamsungSignageEntity, BinarySensorEntity):
    """On if the display reports a hardware fault."""

    _attr_device_class = BinarySensorDeviceClass.PROBLEM
    _attr_entity_category = EntityCategory.DIAGNOSTIC
    _command = CMD_ERRORS

    def __init__(self, coordinator: SamsungSignageCoordinator) -> None:
        super().__init__(coordinator, "fault")

    @property
    def _faults(self) -> list[str]:
        status = self.coordinator.raw(CMD_ERRORS) or b""
        return [
            name
            for name, position in FAULTS.items()
            if len(status) > position and status[position] == 1
        ]

    @property
    def is_on(self) -> bool:
        return bool(self._faults)

    @property
    def extra_state_attributes(self) -> dict[str, list[str]]:
        return {"faults": self._faults}
