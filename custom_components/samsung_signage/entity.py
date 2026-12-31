"""Base entity for Samsung signage displays."""

from __future__ import annotations

from homeassistant.const import CONF_MAC
from homeassistant.helpers.device_registry import CONNECTION_NETWORK_MAC, DeviceInfo
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import CONF_FIRMWARE, CONF_MODEL, CONF_SERIAL, DOMAIN, MANUFACTURER
from .coordinator import SamsungSignageCoordinator


class SamsungSignageEntity(CoordinatorEntity[SamsungSignageCoordinator]):
    """Common device info and availability."""

    _attr_has_entity_name = True
    # Command whose value this entity shows. The entity is unavailable while the
    # display is off or refuses the command, as it does for some inputs.
    _command: int | None = None
    _needs_power = True

    def __init__(self, coordinator: SamsungSignageCoordinator, key: str) -> None:
        super().__init__(coordinator)
        entry = coordinator.config_entry
        data = entry.data
        device_id = entry.unique_id or entry.entry_id
        self._attr_unique_id = f"{device_id}_{key}"
        self._attr_translation_key = key
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, device_id)},
            manufacturer=MANUFACTURER,
            model=data.get(CONF_MODEL),
            name=entry.title,
            sw_version=data.get(CONF_FIRMWARE),
            serial_number=data.get(CONF_SERIAL),
            connections=(
                {(CONNECTION_NETWORK_MAC, data[CONF_MAC])}
                if data.get(CONF_MAC)
                else set()
            ),
        )

    @property
    def available(self) -> bool:
        if not super().available:
            return False
        if self._needs_power and not self.coordinator.is_on:
            return False
        return self._command is None or bool(self.coordinator.raw(self._command))
