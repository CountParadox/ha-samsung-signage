"""Data update coordinator for Samsung signage displays."""

from __future__ import annotations

import asyncio
from datetime import timedelta
import logging
import time
from typing import Any

from homeassistant.components import persistent_notification
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import CONF_HOST, CONF_MAC
from homeassistant.core import HomeAssistant, callback
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.event import async_call_later
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator

from .api import (
    CMD_ASPECT,
    CMD_AUTO_POWER,
    CMD_BACKLIGHT,
    CMD_BRIGHTNESS,
    CMD_COLOR,
    CMD_COLOR_TEMPERATURE,
    CMD_COLOR_TONE,
    CMD_CONTRAST,
    CMD_ENERGY_SAVING,
    CMD_ERRORS,
    CMD_INPUT,
    CMD_KEY_LOCK,
    CMD_MUTE,
    CMD_NETWORK_STANDBY,
    CMD_OSD,
    CMD_PANEL,
    CMD_PANEL_TIME,
    CMD_PICTURE_MODE,
    CMD_POWER,
    CMD_SHARPNESS,
    CMD_SOUND_MODE,
    CMD_STATUS,
    CMD_TINT,
    CMD_VOLUME,
    POWER_OFF,
    POWER_ON,
    POWER_REBOOT,
    SamsungSignageClient,
    SamsungSignageCommandError,
    SamsungSignageConnectionError,
    SamsungSignageError,
    send_wake_on_lan,
)
from .const import (
    CONF_BROADCAST_ADDRESS,
    CONF_INPUTS,
    CONF_PICTURE_MODES,
    CONF_SCAN_INTERVAL,
    CONF_SCAN_NOW,
    DEFAULT_BROADCAST_ADDRESS,
    DEFAULT_INPUTS,
    DEFAULT_PICTURE_MODES,
    DEFAULT_SCAN_INTERVAL,
    DOMAIN,
    INPUT_VARIANTS,
    INPUTS,
    PICTURE_MODES,
    POWER_OFF_SECONDS,
    POWER_ON_SECONDS,
    SCAN_INPUTS,
    SETTLE_SECONDS,
    STARTING_POLL_SECONDS,
)

_LOGGER = logging.getLogger(__name__)

type SamsungSignageConfigEntry = ConfigEntry[SamsungSignageCoordinator]

POLLED = (
    CMD_ERRORS,
    CMD_CONTRAST,
    CMD_BRIGHTNESS,
    CMD_SHARPNESS,
    CMD_COLOR,
    CMD_TINT,
    CMD_AUTO_POWER,
    CMD_COLOR_TONE,
    CMD_COLOR_TEMPERATURE,
    CMD_BACKLIGHT,
    CMD_OSD,
    CMD_PICTURE_MODE,
    CMD_SOUND_MODE,
    CMD_KEY_LOCK,
    CMD_PANEL_TIME,
    CMD_ENERGY_SAVING,
    CMD_NETWORK_STANDBY,
    CMD_PANEL,
)


class SamsungSignageCoordinator(DataUpdateCoordinator[dict[int, bytes | None]]):
    """Poll one display. The data holds the last reply to each command."""

    config_entry: SamsungSignageConfigEntry

    def __init__(
        self,
        hass: HomeAssistant,
        entry: SamsungSignageConfigEntry,
        client: SamsungSignageClient,
    ) -> None:
        super().__init__(
            hass,
            _LOGGER,
            config_entry=entry,
            name=f"{DOMAIN} {client.host}",
            update_interval=timedelta(
                seconds=entry.options.get(CONF_SCAN_INTERVAL, DEFAULT_SCAN_INTERVAL)
            ),
        )
        self.client = client
        self.inputs: list[int] = entry.data.get(CONF_INPUTS, DEFAULT_INPUTS)
        self.picture_modes: list[int] = entry.data.get(
            CONF_PICTURE_MODES, DEFAULT_PICTURE_MODES
        )
        # A power change on its way: (wanted state, give up at).
        self._power_change: tuple[bool, float] | None = None
        # Values just set, which readings may not show yet: command -> (value, until).
        self._recent: dict[int, tuple[bytes, float]] = {}
        # Commands that got no answer at all, which would slow every poll down.
        self._silent: set[int] = set()
        self._scan_task: Any = None
        self._cancel_check: Any = None

    async def _async_update_data(self) -> dict[int, bytes | None]:
        data = await self._async_read()
        now = time.monotonic()
        if self._power_change is not None:
            wanted, deadline = self._power_change
            if now >= deadline:
                self._power_change = None
            elif (data[CMD_POWER] == b"\x01") != wanted:
                # Still starting up or shutting down.
                return {CMD_POWER: bytes((wanted,))}
        for command, (value, until) in list(self._recent.items()):
            if now >= until:
                del self._recent[command]
            elif data[CMD_POWER] == b"\x01":
                data[command] = value
        return data

    async def _async_read(self) -> dict[int, bytes | None]:
        off: dict[int, bytes | None] = {CMD_POWER: b"\x00"}
        try:
            status = (await self.client.batch([(CMD_STATUS, b"")]))[0]
            if status is None or len(status) < 5 or status[0] != POWER_ON:
                return off
            data: dict[int, bytes | None] = {
                CMD_POWER: b"\x01",
                CMD_VOLUME: status[1:2],
                CMD_MUTE: status[2:3],
                CMD_INPUT: status[3:4],
                CMD_ASPECT: status[4:5],
            }
            commands = [c for c in POLLED if c not in self._silent]
            try:
                replies = await self.client.batch([(c, b"") for c in commands])
            except SamsungSignageConnectionError:
                if self.data and len(self.data) > len(data):
                    # Busy for a moment, for example while it changes input.
                    return {**self.data, **data}
                replies = await self._async_read_one_by_one(commands)
            data.update(zip(commands, replies, strict=True))
        except SamsungSignageError as err:
            # Without network standby, a display that is off cannot be reached.
            _LOGGER.debug("%s: %s", self.client.host, err)
            return off
        return data

    async def _async_read_one_by_one(self, commands: list[int]) -> list[bytes | None]:
        """Find the commands this model does not answer, to skip them from now on."""
        replies: list[bytes | None] = []
        silent: set[int] = set()
        for command in commands:
            try:
                replies.extend(await self.client.batch([(command, b"")]))
            except SamsungSignageConnectionError:
                await self.client.batch([(CMD_STATUS, b"")])  # still there?
                silent.add(command)
                replies.append(None)
        self._silent |= silent
        return replies

    @property
    def is_on(self) -> bool:
        return bool(self.data) and self.data.get(CMD_POWER) == b"\x01"

    def raw(self, command: int) -> bytes | None:
        """The last reply to a command, or None if it is unknown or refused."""
        return (self.data or {}).get(command) if self.is_on else None

    def value(self, command: int) -> int | None:
        raw = self.raw(command)
        return raw[0] if raw else None

    async def async_set(self, command: int, value: int) -> None:
        """Set a one-byte value and show it right away."""
        reply = await self.async_send(command, bytes((value,)))
        self._recent[command] = (reply[:1], time.monotonic() + SETTLE_SECONDS)
        self.async_set_updated_data({**(self.data or {}), command: reply[:1]})
        # Other settings can depend on this one, such as the picture on the input.
        self._schedule_check(SETTLE_SECONDS + 0.1)

    async def async_send(self, command: int, data: bytes) -> bytes:
        """Send a command and return the data of its reply."""
        try:
            return await self.client.command(command, data)
        except SamsungSignageCommandError as err:
            raise HomeAssistantError(
                f"{err}. It may not be available for the current input or picture mode"
            ) from err
        except SamsungSignageError as err:
            raise HomeAssistantError(str(err)) from err

    async def async_turn_off(self) -> None:
        try:
            await self.client.command(CMD_POWER, bytes((POWER_OFF,)))
        except SamsungSignageConnectionError as err:
            if self.is_on:
                raise HomeAssistantError(str(err)) from err
        except SamsungSignageError as err:
            raise HomeAssistantError(str(err)) from err
        self._expect_power(False, POWER_OFF_SECONDS)

    async def async_turn_on(self) -> None:
        try:
            await self.client.command(CMD_POWER, bytes((POWER_ON,)))
        except SamsungSignageError as err:
            # Without network standby it only listens for a wake-up packet.
            entry = self.config_entry
            if not (mac := entry.data.get(CONF_MAC)):
                raise HomeAssistantError(str(err)) from err
            addresses = [
                entry.options.get(CONF_BROADCAST_ADDRESS, DEFAULT_BROADCAST_ADDRESS),
                entry.data[CONF_HOST],
            ]
            await self.hass.async_add_executor_job(send_wake_on_lan, mac, addresses)
        if not self.is_on:
            self._expect_power(True, POWER_ON_SECONDS)

    async def async_restart(self) -> None:
        await self.async_send(CMD_POWER, bytes((POWER_REBOOT,)))
        self._expect_power(True, POWER_ON_SECONDS)

    @callback
    def _expect_power(self, on: bool, seconds: float) -> None:
        self._recent.clear()
        self._power_change = (on, time.monotonic() + seconds)
        self.async_set_updated_data({CMD_POWER: bytes((on,))})
        self._schedule_check(STARTING_POLL_SECONDS)

    @callback
    def _schedule_check(self, delay: float) -> None:
        self._stop_check()
        self._cancel_check = async_call_later(self.hass, delay, self._async_check)

    async def _async_check(self, _now: Any) -> None:
        self._cancel_check = None
        await self.async_refresh()
        if self._power_change is not None and self._cancel_check is None:
            self._schedule_check(STARTING_POLL_SECONDS)

    @callback
    def _stop_check(self) -> None:
        if self._cancel_check is not None:
            self._cancel_check()
            self._cancel_check = None

    async def async_shutdown(self) -> None:
        self._stop_check()
        await super().async_shutdown()

    @callback
    def async_start_scan(self) -> None:
        """Look for inputs and picture modes in the background."""
        if not self.is_on:
            raise HomeAssistantError("Switch the display on before scanning")
        if self._scan_task is not None and not self._scan_task.done():
            raise HomeAssistantError("A scan is already running")
        self._scan_task = self.config_entry.async_create_background_task(
            self.hass, self._async_scan(), f"{self.name} scan"
        )

    async def _async_scan(self) -> None:
        entry = self.config_entry
        client = self.client
        changes: dict[str, Any] = {}
        summary: list[str] = []
        try:
            source, mode, mute = await client.batch(
                [(CMD_INPUT, b""), (CMD_PICTURE_MODE, b""), (CMD_MUTE, b"")]
            )
            if mode:
                try:
                    modes = await client.async_scan(CMD_PICTURE_MODE, PICTURE_MODES)
                finally:
                    await client.command(CMD_PICTURE_MODE, mode)
                if modes:
                    changes[CONF_PICTURE_MODES] = modes
                    summary.append(f"Picture modes: {len(modes)}.")
            if source:
                if mute == b"\x00":
                    await self._async_try(CMD_MUTE, b"\x01")
                try:
                    inputs = await client.async_scan(CMD_INPUT, SCAN_INPUTS)
                finally:
                    await self._async_restore_input(source)
                    if mute == b"\x00":
                        await self._async_try(CMD_MUTE, b"\x00")
                if inputs:
                    changes[CONF_INPUTS] = sorted(inputs, key=list(INPUTS).index)
                    names = ", ".join(INPUTS[c] for c in changes[CONF_INPUTS])
                    summary.append(f"Inputs: {names}.")
        except SamsungSignageError as err:
            _LOGGER.warning("Scan of %s stopped: %s", client.host, err)
            summary.append(f"The scan did not finish: {err}")
        await asyncio.sleep(SETTLE_SECONDS)
        persistent_notification.async_create(
            self.hass,
            " ".join(summary) or "Nothing was found.",
            title=f"{entry.title}: scan",
            notification_id=f"{DOMAIN}_{entry.entry_id}_scan",
        )
        data = {k: v for k, v in entry.data.items() if k != CONF_SCAN_NOW}
        # Reloads the entry if anything changed, so that entities list the results.
        if not self.hass.config_entries.async_update_entry(
            entry, data={**data, **changes}
        ):
            await self.async_request_refresh()

    async def _async_restore_input(self, source: bytes) -> None:
        """Go back to an input. The display can be busy after trying others."""
        code = bytes((selectable_input(source[0]),))
        for _ in range(3):
            if await self._async_try(CMD_INPUT, code):
                return
            await asyncio.sleep(1)
        _LOGGER.warning("Could not return %s to its input", self.client.host)

    async def _async_try(self, command: int, data: bytes) -> bool:
        try:
            await self.client.command(command, data)
        except SamsungSignageError as err:
            _LOGGER.debug("%s: %s", self.client.host, err)
            return False
        return True


def selectable_input(code: int) -> int:
    """The code that selects an input the display reports."""
    return INPUT_VARIANTS.get(code, code)
