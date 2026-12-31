"""Picture level numbers for Samsung signage displays."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass

from homeassistant.components.number import (
    NumberEntity,
    NumberEntityDescription,
    NumberMode,
)
from homeassistant.const import EntityCategory, UnitOfTemperature
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .api import (
    CMD_BACKLIGHT,
    CMD_BRIGHTNESS,
    CMD_COLOR,
    CMD_COLOR_TEMPERATURE,
    CMD_CONTRAST,
    CMD_SHARPNESS,
    CMD_TINT,
)
from .coordinator import SamsungSignageConfigEntry, SamsungSignageCoordinator
from .entity import SamsungSignageEntity


def color_temperature(kelvin: float) -> int:
    """The nearest step the protocol has: 2800, 3000, 3500, 4000 ... 16000 K."""
    return 28 if kelvin < 2900 else max(30, round(kelvin / 500) * 5)


@dataclass(frozen=True, kw_only=True)
class SamsungNumberDescription(NumberEntityDescription):
    command: int
    native_min_value: float = 0
    native_max_value: float = 100
    native_step: float = 1
    scale: int = 1
    to_code: Callable[[float], int] = round


NUMBERS: tuple[SamsungNumberDescription, ...] = (
    SamsungNumberDescription(key="backlight", command=CMD_BACKLIGHT),
    SamsungNumberDescription(
        key="brightness", command=CMD_BRIGHTNESS, entity_category=EntityCategory.CONFIG
    ),
    SamsungNumberDescription(
        key="contrast", command=CMD_CONTRAST, entity_category=EntityCategory.CONFIG
    ),
    SamsungNumberDescription(
        key="sharpness", command=CMD_SHARPNESS, entity_category=EntityCategory.CONFIG
    ),
    SamsungNumberDescription(
        key="color", command=CMD_COLOR, entity_category=EntityCategory.CONFIG
    ),
    SamsungNumberDescription(
        key="tint",
        command=CMD_TINT,
        native_step=2,
        entity_category=EntityCategory.CONFIG,
    ),
    SamsungNumberDescription(
        key="color_temperature",
        command=CMD_COLOR_TEMPERATURE,
        native_min_value=2800,
        native_max_value=16000,
        native_step=100,
        native_unit_of_measurement=UnitOfTemperature.KELVIN,
        scale=100,
        to_code=color_temperature,
        entity_category=EntityCategory.CONFIG,
    ),
)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: SamsungSignageConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    async_add_entities(
        SamsungNumber(entry.runtime_data, description) for description in NUMBERS
    )


class SamsungNumber(SamsungSignageEntity, NumberEntity):
    entity_description: SamsungNumberDescription
    _attr_mode = NumberMode.SLIDER

    def __init__(
        self,
        coordinator: SamsungSignageCoordinator,
        description: SamsungNumberDescription,
    ) -> None:
        super().__init__(coordinator, description.key)
        self.entity_description = description
        self._command = description.command

    @property
    def native_value(self) -> float | None:
        value = self.coordinator.value(self._command)
        return None if value is None else value * self.entity_description.scale

    async def async_set_native_value(self, value: float) -> None:
        await self.coordinator.async_set(
            self._command, self.entity_description.to_code(value)
        )
