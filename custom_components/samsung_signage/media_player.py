"""Media player: power, input, volume and mute, plus the raw command action."""

from __future__ import annotations

import voluptuous as vol

from homeassistant.components.media_player import (
    MediaPlayerDeviceClass,
    MediaPlayerEntity,
    MediaPlayerEntityFeature,
    MediaPlayerState,
)
from homeassistant.core import HomeAssistant, ServiceResponse, SupportsResponse
from homeassistant.exceptions import ServiceValidationError
from homeassistant.helpers import entity_platform
import homeassistant.helpers.config_validation as cv
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .api import CMD_INPUT, CMD_MUTE, CMD_VOLUME
from .const import INPUTS, SERVICE_SEND_COMMAND
from .coordinator import (
    SamsungSignageConfigEntry,
    SamsungSignageCoordinator,
    selectable_input,
)
from .entity import SamsungSignageEntity

NO_AUDIO = 0xFF


async def async_setup_entry(
    hass: HomeAssistant,
    entry: SamsungSignageConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    async_add_entities([SamsungSignageMediaPlayer(entry.runtime_data)])

    entity_platform.async_get_current_platform().async_register_entity_service(
        SERVICE_SEND_COMMAND,
        {
            vol.Required("command"): cv.string,
            vol.Optional("data", default=""): cv.string,
        },
        "async_send_command",
        supports_response=SupportsResponse.OPTIONAL,
    )


def input_name(code: int) -> str:
    return INPUTS.get(selectable_input(code), f"Input {code:02X}")


def parse_hex(value: str) -> bytes:
    try:
        return bytes.fromhex(value)
    except ValueError as err:
        raise ServiceValidationError(f"Not hex bytes: {value}") from err


class SamsungSignageMediaPlayer(SamsungSignageEntity, MediaPlayerEntity):
    """The display."""

    _attr_name = None
    _attr_device_class = MediaPlayerDeviceClass.TV
    _attr_volume_step = 0.01
    _attr_supported_features = (
        MediaPlayerEntityFeature.TURN_ON
        | MediaPlayerEntityFeature.TURN_OFF
        | MediaPlayerEntityFeature.VOLUME_SET
        | MediaPlayerEntityFeature.VOLUME_STEP
        | MediaPlayerEntityFeature.VOLUME_MUTE
        | MediaPlayerEntityFeature.SELECT_SOURCE
    )
    _needs_power = False

    def __init__(self, coordinator: SamsungSignageCoordinator) -> None:
        super().__init__(coordinator, "display")
        self._attr_translation_key = None
        self._sources = {input_name(code): code for code in coordinator.inputs}
        self._attr_source_list = list(self._sources)

    @property
    def state(self) -> MediaPlayerState:
        return MediaPlayerState.ON if self.coordinator.is_on else MediaPlayerState.OFF

    @property
    def source(self) -> str | None:
        code = self.coordinator.value(CMD_INPUT)
        return None if code is None else input_name(code)

    @property
    def volume_level(self) -> float | None:
        volume = self.coordinator.value(CMD_VOLUME)
        return None if volume in (None, NO_AUDIO) else volume / 100

    @property
    def is_volume_muted(self) -> bool | None:
        mute = self.coordinator.value(CMD_MUTE)
        return None if mute in (None, NO_AUDIO) else mute == 1

    async def async_turn_on(self) -> None:
        await self.coordinator.async_turn_on()

    async def async_turn_off(self) -> None:
        await self.coordinator.async_turn_off()

    async def async_select_source(self, source: str) -> None:
        if source not in self._sources:
            raise ServiceValidationError(f"Unknown input: {source}")
        await self.coordinator.async_set(CMD_INPUT, self._sources[source])

    async def async_set_volume_level(self, volume: float) -> None:
        await self.coordinator.async_set(CMD_VOLUME, round(volume * 100))

    async def async_mute_volume(self, mute: bool) -> None:
        await self.coordinator.async_set(CMD_MUTE, int(mute))

    async def async_send_command(self, command: str, data: str) -> ServiceResponse:
        """Send any MDC command and return the data of the reply."""
        code = parse_hex(command)
        if len(code) != 1:
            raise ServiceValidationError(f"Not a two-digit command: {command}")
        payload = parse_hex(data)
        if len(payload) > 255:
            raise ServiceValidationError("At most 255 data bytes can be sent")
        reply = await self.coordinator.async_send(code[0], payload)
        if payload:
            await self.coordinator.async_request_refresh()
        return {"response": reply.hex(" ")}
