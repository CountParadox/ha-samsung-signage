"""Remote entity: sends remote-control key presses to the display."""

from __future__ import annotations

import asyncio
from collections.abc import Iterable
from typing import Any

from homeassistant.components.remote import (
    ATTR_DELAY_SECS,
    ATTR_NUM_REPEATS,
    DEFAULT_DELAY_SECS,
    RemoteEntity,
)
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ServiceValidationError
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .api import CMD_KEY
from .const import KEYS
from .coordinator import SamsungSignageConfigEntry, SamsungSignageCoordinator
from .entity import SamsungSignageEntity


async def async_setup_entry(
    hass: HomeAssistant,
    entry: SamsungSignageConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    async_add_entities([SamsungSignageRemote(entry.runtime_data)])


def key_code(command: str) -> int:
    """A key name from KEYS, or a raw two-digit hex key code."""
    name = command.strip().lower().replace(" ", "_")
    if name in KEYS:
        return KEYS[name]
    if len(name) == 2:
        try:
            return bytes.fromhex(name)[0]
        except ValueError:
            pass
    raise ServiceValidationError(
        f"Unknown key '{command}'. Use one of: {', '.join(KEYS)}, "
        "or a two-digit hex key code."
    )


class SamsungSignageRemote(SamsungSignageEntity, RemoteEntity):
    """On/off follows the display; send_command presses remote keys."""

    _needs_power = False

    def __init__(self, coordinator: SamsungSignageCoordinator) -> None:
        super().__init__(coordinator, "remote")

    @property
    def is_on(self) -> bool:
        return self.coordinator.is_on

    @property
    def extra_state_attributes(self) -> dict[str, list[str]]:
        return {"keys": list(KEYS)}

    async def async_turn_on(self, **kwargs: Any) -> None:
        await self.coordinator.async_turn_on()

    async def async_turn_off(self, **kwargs: Any) -> None:
        await self.coordinator.async_turn_off()

    async def async_send_command(self, command: Iterable[str], **kwargs: Any) -> None:
        codes = [key_code(item) for item in command]
        delay = kwargs.get(ATTR_DELAY_SECS, DEFAULT_DELAY_SECS)
        first = True
        for _ in range(kwargs.get(ATTR_NUM_REPEATS, 1)):
            for code in codes:
                if not first:
                    await asyncio.sleep(delay)
                first = False
                await self.coordinator.async_send(CMD_KEY, bytes((code,)))
        # Keys can change the volume, mute or input.
        await self.coordinator.async_request_refresh()
