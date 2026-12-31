"""Buttons for Samsung signage displays."""

from __future__ import annotations

from homeassistant.components.button import ButtonDeviceClass, ButtonEntity
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .coordinator import SamsungSignageConfigEntry, SamsungSignageCoordinator
from .entity import SamsungSignageEntity


async def async_setup_entry(
    hass: HomeAssistant,
    entry: SamsungSignageConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    coordinator = entry.runtime_data
    async_add_entities([SamsungScanButton(coordinator), SamsungRestartButton(coordinator)])


class SamsungScanButton(SamsungSignageEntity, ButtonEntity):
    """Looks for inputs and picture modes. The display visibly switches."""

    _attr_entity_category = EntityCategory.CONFIG

    def __init__(self, coordinator: SamsungSignageCoordinator) -> None:
        super().__init__(coordinator, "scan")

    async def async_press(self) -> None:
        self.coordinator.async_start_scan()


class SamsungRestartButton(SamsungSignageEntity, ButtonEntity):
    _attr_device_class = ButtonDeviceClass.RESTART
    _attr_entity_category = EntityCategory.CONFIG

    def __init__(self, coordinator: SamsungSignageCoordinator) -> None:
        super().__init__(coordinator, "restart")

    async def async_press(self) -> None:
        await self.coordinator.async_restart()
