"""Mode selects for Samsung signage displays."""

from __future__ import annotations

from dataclasses import dataclass, field

from homeassistant.components.select import SelectEntity, SelectEntityDescription
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .api import (
    CMD_ASPECT,
    CMD_COLOR_TONE,
    CMD_ENERGY_SAVING,
    CMD_PICTURE_MODE,
    CMD_SOUND_MODE,
)
from .const import (
    ASPECT_RATIOS,
    ASPECT_VARIANTS,
    COLOR_TONES,
    ENERGY_SAVING,
    PICTURE_MODES,
    SOUND_MODES,
)
from .coordinator import SamsungSignageConfigEntry, SamsungSignageCoordinator
from .entity import SamsungSignageEntity


@dataclass(frozen=True, kw_only=True)
class SamsungSelectDescription(SelectEntityDescription):
    command: int
    values: dict[int, str]
    # Codes the display reports for a value that is set with another code.
    variants: dict[int, int] = field(default_factory=dict)


SELECTS: tuple[SamsungSelectDescription, ...] = (
    SamsungSelectDescription(
        key="picture_mode", command=CMD_PICTURE_MODE, values=PICTURE_MODES
    ),
    SamsungSelectDescription(
        key="energy_saving", command=CMD_ENERGY_SAVING, values=ENERGY_SAVING
    ),
    SamsungSelectDescription(
        key="aspect_ratio",
        command=CMD_ASPECT,
        values=ASPECT_RATIOS,
        variants=ASPECT_VARIANTS,
        entity_category=EntityCategory.CONFIG,
    ),
    SamsungSelectDescription(
        key="color_tone",
        command=CMD_COLOR_TONE,
        values=COLOR_TONES,
        entity_category=EntityCategory.CONFIG,
    ),
    # Refused by the DM48E, which does report a sound mode.
    SamsungSelectDescription(
        key="sound_mode",
        command=CMD_SOUND_MODE,
        values=SOUND_MODES,
        entity_category=EntityCategory.CONFIG,
        entity_registry_enabled_default=False,
    ),
)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: SamsungSignageConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    async_add_entities(
        SamsungSelect(entry.runtime_data, description) for description in SELECTS
    )


class SamsungSelect(SamsungSignageEntity, SelectEntity):
    entity_description: SamsungSelectDescription

    def __init__(
        self,
        coordinator: SamsungSignageCoordinator,
        description: SamsungSelectDescription,
    ) -> None:
        super().__init__(coordinator, description.key)
        self.entity_description = description
        self._command = description.command
        codes = (
            coordinator.picture_modes
            if description.command == CMD_PICTURE_MODE
            else description.values
        )
        self._codes = {description.values[code]: code for code in codes}
        self._attr_options = list(self._codes)

    @property
    def current_option(self) -> str | None:
        value = self.coordinator.value(self._command)
        description = self.entity_description
        option = description.values.get(description.variants.get(value, value))
        return option if option in self._codes else None

    async def async_select_option(self, option: str) -> None:
        await self.coordinator.async_set(self._command, self._codes[option])
