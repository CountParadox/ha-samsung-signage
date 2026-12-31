"""Set the integration up inside Home Assistant against the simulated display.

Skipped unless pytest-homeassistant is installed.
"""

from __future__ import annotations

import asyncio
from datetime import timedelta
from unittest.mock import patch

import pytest

pytest.importorskip("pytest_homeassistant")

from homeassistant.core import HomeAssistant  # noqa: E402
from homeassistant.exceptions import HomeAssistantError, ServiceValidationError  # noqa: E402
from homeassistant.util import dt as dt_util  # noqa: E402
from pytest_homeassistant.common import async_fire_time_changed  # noqa: E402
from test_api import FakeDisplay  # noqa: E402

DOMAIN = "samsung_signage"
PLAYER = "media_player.lobby"


@pytest.fixture(autouse=True)
def _enable(enable_custom_integrations):
    """Load custom_components."""
    with patch(f"custom_components.{DOMAIN}.coordinator.SETTLE_SECONDS", 0):
        yield


@pytest.fixture
async def fake():
    display = FakeDisplay()
    await display.start()
    yield display
    await display.stop()


async def _start(hass: HomeAssistant, port: int):
    result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": "user"})
    assert result["type"] == "form"
    return await hass.config_entries.flow.async_configure(
        result["flow_id"], {"host": "127.0.0.1", "port": port, "display_id": 0}
    )


async def _add(hass: HomeAssistant, fake: FakeDisplay, scan: bool = False):
    result = await _start(hass, fake.port)
    assert result["step_id"] == "scan"
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {"scan_now": scan}
    )
    assert result["type"] == "create_entry"
    await hass.async_block_till_done()
    return result["result"]


async def _call(hass, domain, service, entity_id, **data):
    return await hass.services.async_call(
        domain, service, {"entity_id": entity_id, **data}, blocking=True
    )


async def test_flow_errors(hass: HomeAssistant, fake: FakeDisplay) -> None:
    result = await _start(hass, 9)
    assert result["errors"] == {"base": "cannot_connect"}
    fake.power = 0
    result = await _start(hass, fake.port)
    assert result["errors"] == {"base": "display_off"}


async def test_entities(hass: HomeAssistant, fake: FakeDisplay) -> None:
    entry = await _add(hass, fake)
    assert entry.title == "Lobby"
    assert entry.unique_id == "02:00:00:ab:cd:ef"

    player = hass.states.get(PLAYER)
    assert player.state == "on"
    assert player.attributes["source"] == "HDMI 2"
    assert player.attributes["volume_level"] == 0.51
    assert player.attributes["is_volume_muted"] is False
    for entity_id, state in {
        "number.lobby_backlight": "80",
        "number.lobby_color_temperature": "16000",
        "number.lobby_color": "unavailable",  # refused for a computer signal
        "select.lobby_picture_mode": "Shop & mall: text",
        "select.lobby_aspect_ratio": "16:9",
        "select.lobby_energy_saving": "Off",
        "switch.lobby_screen_off": "off",
        "switch.lobby_network_standby": "on",
        "sensor.lobby_temperature": "40",
        "sensor.lobby_panel_on_time": "191.2",
        "binary_sensor.lobby_signal": "off",
        "binary_sensor.lobby_fault": "off",
        "remote.lobby_remote": "on",
    }.items():
        assert hass.states.get(entity_id).state == state, entity_id

    result = await _start(hass, fake.port)
    assert result["reason"] == "already_configured"
    assert await hass.config_entries.async_unload(entry.entry_id)


async def test_control(hass: HomeAssistant, fake: FakeDisplay) -> None:
    await _add(hass, fake)
    await _call(hass, "media_player", "select_source", PLAYER, source="HDMI 1")
    assert fake.values[0x14] == 0x21
    assert hass.states.get(PLAYER).attributes["source"] == "HDMI 1"
    await _call(hass, "media_player", "volume_set", PLAYER, volume_level=0.29)
    assert fake.values[0x12] == 29
    await _call(hass, "media_player", "volume_up", PLAYER)
    assert fake.values[0x12] == 30
    await _call(hass, "media_player", "volume_mute", PLAYER, is_volume_muted=True)
    assert hass.states.get(PLAYER).attributes["is_volume_muted"] is True

    number = "number.lobby_color_temperature"
    await _call(hass, "number", "set_value", number, value=6600)
    assert fake.values[0x3F] == 65
    assert hass.states.get(number).state == "6500"
    await _call(hass, "number", "set_value", number, value=2800)
    assert fake.values[0x3F] == 28
    await _call(
        hass, "select", "select_option", "select.lobby_energy_saving", option="Low"
    )
    assert fake.values[0x92] == 1
    await _call(hass, "switch", "turn_on", "switch.lobby_screen_off")
    assert fake.values[0xF9] == 1
    await _call(
        hass, "remote", "send_command", "remote.lobby_remote", command=["menu", "2D"]
    )
    assert fake.keys == [0x1A, 0x2D]
    with pytest.raises(ServiceValidationError):
        await _call(
            hass, "remote", "send_command", "remote.lobby_remote", command=["nope"]
        )

    response = await hass.services.async_call(
        DOMAIN,
        "send_command",
        {"entity_id": PLAYER, "command": "8a"},
        blocking=True,
        return_response=True,
    )
    assert response == {PLAYER: {"response": "44 4d 34 38 45"}}
    with pytest.raises(HomeAssistantError, match="refused command 27"):
        await _call(hass, DOMAIN, "send_command", PLAYER, command="27", data="10")
    with pytest.raises(ServiceValidationError):
        await _call(hass, DOMAIN, "send_command", PLAYER, command="zz")


async def test_power(hass: HomeAssistant, fake: FakeDisplay) -> None:
    entry = await _add(hass, fake)
    coordinator = entry.runtime_data
    await _call(hass, "media_player", "turn_off", PLAYER)
    assert fake.power == 0
    # The DM48E still says that it is on for a moment.
    fake.power = 1
    await coordinator.async_refresh()
    assert hass.states.get(PLAYER).state == "off"
    fake.power = 0
    await coordinator.async_refresh()
    assert hass.states.get("number.lobby_backlight").state == "unavailable"

    await _call(hass, "media_player", "turn_on", PLAYER)
    assert fake.power == 1
    # It is off the network while it starts.
    await fake.stop()
    await coordinator.async_refresh()
    assert hass.states.get(PLAYER).state == "on"
    assert hass.states.get("number.lobby_backlight").state == "unavailable"
    await fake.start(fake.port)
    async_fire_time_changed(hass, dt_util.utcnow() + timedelta(seconds=4))
    await hass.async_block_till_done(wait_background_tasks=True)
    assert hass.states.get("number.lobby_backlight").state == "80"


async def test_off_and_unreachable_uses_wake_on_lan(
    hass: HomeAssistant, fake: FakeDisplay
) -> None:
    entry = await _add(hass, fake)
    await fake.stop()
    await entry.runtime_data.async_refresh()
    assert hass.states.get(PLAYER).state == "off"
    with patch(f"custom_components.{DOMAIN}.coordinator.send_wake_on_lan") as wake:
        await _call(hass, "media_player", "turn_on", PLAYER)
    assert wake.call_args.args == (
        "02:00:00:ab:cd:ef",
        ["255.255.255.255", "127.0.0.1"],
    )


async def test_scan(hass: HomeAssistant, fake: FakeDisplay) -> None:
    entry = await _add(hass, fake, scan=True)
    if task := entry.runtime_data._scan_task:
        await asyncio.wait([task])
    await hass.async_block_till_done()
    assert "scan_now" not in entry.data
    assert hass.states.get(PLAYER).attributes["source_list"] == [
        "Component",
        "AV",
        "PC",
        "DVI",
        "MagicInfo",
        "HDMI 1",
        "HDMI 2",
        "DisplayPort",
        "MagicInfo S",
        "Screen mirroring",
    ]
    options = hass.states.get("select.lobby_picture_mode").attributes["options"]
    assert len(options) == 9
    # Everything is back to how it was.
    assert (fake.values[0x14], fake.values[0x71], fake.values[0x13]) == (0x23, 0x21, 0)


async def test_silent_command_is_skipped(hass: HomeAssistant, fake: FakeDisplay) -> None:
    fake.silent = {0x83}
    with patch(f"custom_components.{DOMAIN}.api.REPLY_TIMEOUT", 0.2):
        entry = await _add(hass, fake)
    assert entry.runtime_data._silent == {0x83}
    assert hass.states.get("sensor.lobby_panel_on_time").state == "unavailable"
    assert hass.states.get("number.lobby_backlight").state == "80"
