"""Switches for Samsung signage displays."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from homeassistant.components.switch import SwitchEntity, SwitchEntityDescription
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .api import (
    CMD_AUTO_POWER,
    CMD_KEY_LOCK,
    CMD_NETWORK_STANDBY,
    CMD_OSD,
    CMD_PANEL,
)
from .coordinator import SamsungSignageConfigEntry, SamsungSignageCoordinator
from .entity import SamsungSignageEntity


@dataclass(frozen=True, kw_only=True)
class SamsungSwitchDescription(SwitchEntityDescription):
    command: int


SWITCHES: tuple[SamsungSwitchDescription, ...] = (
    # Blanks the panel while the display stays on.
    SamsungSwitchDescription(key="screen_off", command=CMD_PANEL),
    SamsungSwitchDescription(
        key="remote_lock", command=CMD_KEY_LOCK, entity_category=EntityCategory.CONFIG
    ),
    SamsungSwitchDescription(
        key="osd", command=CMD_OSD, entity_category=EntityCategory.CONFIG
    ),
    SamsungSwitchDescription(
        key="auto_power", command=CMD_AUTO_POWER, entity_category=EntityCategory.CONFIG
    ),
    # Must stay on for the display to be switched on without Wake-on-LAN.
    SamsungSwitchDescription(
        key="network_standby",
        command=CMD_NETWORK_STANDBY,
        entity_category=EntityCategory.CONFIG,
    ),
)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: SamsungSignageConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    async_add_entities(
        SamsungSwitch(entry.runtime_data, description) for description in SWITCHES
    )


class SamsungSwitch(SamsungSignageEntity, SwitchEntity):
    entity_description: SamsungSwitchDescription

    def __init__(
        self,
        coordinator: SamsungSignageCoordinator,
        description: SamsungSwitchDescription,
    ) -> None:
        super().__init__(coordinator, description.key)
        self.entity_description = description
        self._command = description.command

    @property
    def is_on(self) -> bool | None:
        value = self.coordinator.value(self._command)
        return None if value is None else value == 1

    async def async_turn_on(self, **kwargs: Any) -> None:
        await self.coordinator.async_set(self._command, 1)

    async def async_turn_off(self, **kwargs: Any) -> None:
        await self.coordinator.async_set(self._command, 0)
