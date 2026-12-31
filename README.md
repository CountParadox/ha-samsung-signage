# Samsung Signage Display for Home Assistant

Home Assistant integration for Samsung commercial and digital signage displays. It
uses Samsung's MDC (Multiple Display Control) protocol over the network (TCP port
1515), so it works locally with no cloud and no pairing.

> **Tested with:** Samsung DM48E (firmware 1020.6). Other Samsung signage displays that
> speak MDC over the network should work, but are untested. Home TVs do not speak MDC;
> use Home Assistant's own Samsung TV integration for those.

## Features

- **Media player**: power on/off, input selection, volume and mute.
- **Picture**: backlight, brightness, contrast, sharpness, color, tint, color
  temperature, color tone, picture mode, aspect ratio, energy saving.
- **Screen off**: blank the panel while the display stays on.
- **Remote**: send remote-control key presses (menu, arrows, enter, return, ...).
- **Status**: picture signal, hardware faults, internal temperature, panel on time.
- **Other**: remote/key lock, on-screen display, automatic power on, network standby,
  restart.
- **Scan** for the inputs and picture modes that the display has.
- **Raw command action** for anything else in the MDC protocol.

## Requirements

- The display is on the network, and MDC is allowed over it. If the integration cannot
  connect, look for **MDC connection** in the display's menu and set it to **RJ45**.
- **Network standby** switched on, if you want to switch the display on from Home
  Assistant (see below). The integration has a switch for it.

## Installation

### Home Assistant Marketplace

[![Open this repository in the Home Assistant Marketplace](https://my.home-assistant.io/badges/marketplace_repository.svg)](https://my.home-assistant.io/redirect/marketplace_repository/?owner=CountParadox&repository=ha-samsung-signage&category=integration)

1. Press the button above. If the Marketplace doesn't know this repository yet, it
   offers to add it as a custom repository first.
2. Install **Samsung Signage Display** and restart Home Assistant.

The Marketplace needs Home Assistant 2026.11 or later. On earlier versions, add
`https://github.com/CountParadox/ha-samsung-signage` with type **Integration** under
**Custom repositories** in HACS.

### Manual

Copy `custom_components/samsung_signage` into your Home Assistant
`config/custom_components` folder and restart.

## Setup

**Settings → Devices & services → Add integration → Samsung Signage Display**, then
enter the display's IP address. The display must be switched on while you add it.
Reserve its address in your router, so that it does not change.

| Field | Default | Notes |
| --- | --- | --- |
| Host | | IP address of the display |
| Port | 1515 | |
| Display ID | 0 | The device ID from the display's menu, normally 0 or 1. A display does not answer to a wrong ID. |
| Name | | Leave empty to use the name set on the display |

Options (the **Configure** button): polling interval and the Wake-on-LAN broadcast
address.

### Scan

A display cannot say which inputs and picture modes it has, so the integration offers
to find them by trying each one. The display is muted and visibly switches around for
up to a minute, then returns to its input and picture mode. A notification shows what
was found. Without a scan, common inputs are listed. The **Scan inputs** button runs it
again.

An input is listed if the display accepts it, whether or not anything is connected.

## Power on and off

With **Network standby** on, the display stays reachable when it is off and is switched
on directly. It then takes about 15 seconds to start, during which only the media player
and remote are available.

With network standby off, the display cannot be reached when it is off. It then shows
as off, and the integration tries Wake-on-LAN to switch it on, which is untested.

## Entities

| Type | Entities |
| --- | --- |
| Media player | The display: power, input, volume, mute |
| Number | Backlight, Brightness, Contrast, Sharpness, Color, Tint, Color temperature |
| Select | Picture mode, Energy saving, Aspect ratio, Color tone, Sound mode (disabled by default) |
| Switch | Screen off, Remote and key lock, On-screen display, Automatic power on, Network standby |
| Sensor | Temperature, Panel on time |
| Binary sensor | Signal, Fault |
| Remote | Remote key presses |
| Button | Scan inputs, Restart |

Everything except the media player and remote is unavailable while the display is off.

The display keeps separate picture settings for each input, and refuses some of them for
some inputs and picture modes. Color, tint and color tone, for example, are unavailable
for a computer signal.

## Remote keys

```yaml
action: remote.send_command
target:
  entity_id: remote.lobby_screen_remote
data:
  command:
    - menu
    - down
    - enter
```

Key names: `power`, `power_off`, `source`, `menu`, `home`, `tools`, `info`, `up`, `down`,
`left`, `right`, `enter`, `return`, `exit`, `volume_up`, `volume_down`, `mute`,
`channel_up`, `channel_down`, `play`, `pause`, `stop`, `rewind`, `fast_forward`, `red`,
`green`, `yellow`, `blue`, `magicinfo`, `lock` and `0`-`9`. A two-digit hex key code (for
example `1A`) also works.

## Raw commands

`samsung_signage.send_command` sends any MDC command and returns the data of the reply
as hex bytes. Leave out `data` to read a value.

```yaml
action: samsung_signage.send_command
target:
  entity_id: media_player.lobby_screen
data:
  command: "12"
  data: "1e"
response_variable: answer
```

This can also change settings that cut the display off, such as its network
configuration, or reset it. Check the command before you send it.

## Limitations

- Displays with MDC's **Secured Protocol** (a PIN and encryption) switched on are not
  supported.
- The display mixes up its replies when several controllers are connected at once. Close
  Samsung's MDC software while you use this integration.

## Protocol notes

- Request: `AA <command> <id> <length> <data> <checksum>`. The checksum is the low byte
  of the sum of everything after `AA`. `AA 12 01 01 0A 1E` sets the volume of display 1
  to 10.
- Reply: `AA FF <id> <length> 41 <command> <data> <checksum>`, with `4E` in place of `41`
  when the command is refused.
- A change to an HDMI input is only answered once the picture is there, which can take
  over 7 seconds.

The command codes come from Samsung's MDC specification, as documented by
[python-samsung-mdc](https://github.com/vgavro/samsung-mdc).

## Development

```bash
pip install pytest-homeassistant
```

```bash
pytest -p pytest_homeassistant tests
```

The protocol client lives in `custom_components/samsung_signage/api.py` and has no Home
Assistant dependency. The Home Assistant test harness does not support Windows.

## Trademark

Samsung is a trademark of Samsung Electronics. The name is used only to identify the
displays this integration controls; this project is not affiliated with or endorsed by
Samsung.

## More integrations

All of my Home Assistant integrations: <https://countparadox.github.io/ha-integrations/>
