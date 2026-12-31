"""Config flow for Samsung signage displays."""

from __future__ import annotations

from typing import Any

import voluptuous as vol

from homeassistant.config_entries import (
    ConfigEntry,
    ConfigFlow,
    ConfigFlowResult,
    OptionsFlow,
)
from homeassistant.const import CONF_HOST, CONF_MAC, CONF_NAME, CONF_PORT
from homeassistant.core import callback
import homeassistant.helpers.config_validation as cv

from .api import (
    CMD_POWER,
    DEFAULT_DISPLAY_ID,
    DEFAULT_PORT,
    SamsungSignageClient,
    SamsungSignageConnectionError,
    SamsungSignageError,
)
from .const import (
    CONF_BROADCAST_ADDRESS,
    CONF_DISPLAY_ID,
    CONF_FIRMWARE,
    CONF_MODEL,
    CONF_SCAN_INTERVAL,
    CONF_SCAN_NOW,
    CONF_SERIAL,
    DEFAULT_BROADCAST_ADDRESS,
    DEFAULT_SCAN_INTERVAL,
    DOMAIN,
)


class SamsungSignageConfigFlow(ConfigFlow, domain=DOMAIN):
    """Add a display by IP address. It must be switched on."""

    VERSION = 1

    _title: str
    _data: dict[str, Any]

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        errors: dict[str, str] = {}
        if user_input is not None:
            host = user_input[CONF_HOST].strip()
            client = SamsungSignageClient(
                host, user_input[CONF_PORT], user_input[CONF_DISPLAY_ID]
            )
            info: dict[str, str] = {}
            try:
                if await client.command(CMD_POWER) == b"\x01":
                    info = await client.async_get_info()
                else:
                    errors["base"] = "display_off"
            except SamsungSignageConnectionError:
                errors["base"] = "cannot_connect"
            except SamsungSignageError:
                errors["base"] = "not_mdc"
            if not errors:
                await self.async_set_unique_id(
                    info.get("mac") or info.get("serial") or host
                )
                self._abort_if_unique_id_configured()
                self._title = (
                    user_input.get(CONF_NAME)
                    or info.get("name")
                    or info.get("model")
                    or f"Samsung {host}"
                )
                self._data = {
                    CONF_HOST: host,
                    CONF_PORT: user_input[CONF_PORT],
                    CONF_DISPLAY_ID: user_input[CONF_DISPLAY_ID],
                }
                for key, conf in (
                    ("mac", CONF_MAC),
                    ("model", CONF_MODEL),
                    ("serial", CONF_SERIAL),
                    ("firmware", CONF_FIRMWARE),
                ):
                    if info.get(key):
                        self._data[conf] = info[key]
                return await self.async_step_scan()

        schema = vol.Schema(
            {
                vol.Required(CONF_HOST): str,
                vol.Required(CONF_PORT, default=DEFAULT_PORT): cv.port,
                vol.Required(CONF_DISPLAY_ID, default=DEFAULT_DISPLAY_ID): vol.All(
                    vol.Coerce(int), vol.Range(min=0, max=253)
                ),
                vol.Optional(CONF_NAME): str,
            }
        )
        return self.async_show_form(
            step_id="user",
            data_schema=self.add_suggested_values_to_schema(schema, user_input),
            errors=errors,
        )

    async def async_step_scan(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Offer to scan, as displays cannot list their inputs."""
        if user_input is not None:
            return self.async_create_entry(
                title=self._title, data={**self._data, **user_input}
            )
        return self.async_show_form(
            step_id="scan",
            data_schema=vol.Schema({vol.Required(CONF_SCAN_NOW, default=True): bool}),
        )

    @staticmethod
    @callback
    def async_get_options_flow(config_entry: ConfigEntry) -> OptionsFlow:
        return SamsungSignageOptionsFlow()


class SamsungSignageOptionsFlow(OptionsFlow):
    """Polling interval and Wake-on-LAN broadcast address."""

    async def async_step_init(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        if user_input is not None:
            return self.async_create_entry(data=user_input)
        options = self.config_entry.options
        schema = vol.Schema(
            {
                vol.Required(
                    CONF_SCAN_INTERVAL,
                    default=options.get(CONF_SCAN_INTERVAL, DEFAULT_SCAN_INTERVAL),
                ): vol.All(vol.Coerce(int), vol.Range(min=5, max=300)),
                vol.Required(
                    CONF_BROADCAST_ADDRESS,
                    default=options.get(
                        CONF_BROADCAST_ADDRESS, DEFAULT_BROADCAST_ADDRESS
                    ),
                ): str,
            }
        )
        return self.async_show_form(step_id="init", data_schema=schema)
