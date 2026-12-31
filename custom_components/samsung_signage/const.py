"""Constants for the Samsung signage display integration."""

from __future__ import annotations

DOMAIN = "samsung_signage"
MANUFACTURER = "Samsung"

CONF_DISPLAY_ID = "display_id"
CONF_MODEL = "model"
CONF_SERIAL = "serial"
CONF_FIRMWARE = "firmware"
CONF_INPUTS = "inputs"
CONF_PICTURE_MODES = "picture_modes"
CONF_SCAN_NOW = "scan_now"
CONF_SCAN_INTERVAL = "scan_interval"
CONF_BROADCAST_ADDRESS = "broadcast_address"

DEFAULT_SCAN_INTERVAL = 10
DEFAULT_BROADCAST_ADDRESS = "255.255.255.255"

SERVICE_SEND_COMMAND = "send_command"

# The display is off the network for about 15 seconds while it starts, and first
# reports its old power state.
POWER_ON_SECONDS = 45
POWER_OFF_SECONDS = 6
STARTING_POLL_SECONDS = 3
# Readings can lag behind a change by this much.
SETTLE_SECONDS = 2.5

INPUTS: dict[int, str] = {
    0x04: "S-Video",
    0x08: "Component",
    0x0C: "AV",
    0x0D: "AV 2",
    0x0E: "SCART",
    0x14: "PC",
    0x18: "DVI",
    0x1E: "BNC",
    0x20: "MagicInfo",
    0x21: "HDMI 1",
    0x23: "HDMI 2",
    0x25: "DisplayPort",
    0x26: "DisplayPort 2",
    0x27: "DisplayPort 3",
    0x31: "HDMI 3",
    0x33: "HDMI 4",
    0x40: "TV",
    0x50: "Plug-in module",
    0x55: "HDBaseT",
    0x60: "MagicInfo S",
    0x61: "Screen mirroring",
    0x62: "Internal storage",
    0x63: "URL launcher",
    0x65: "Web browser",
    0x66: "Remote workspace",
}
# Reported for a computer on HDMI, or video on DVI. They cannot be selected.
INPUT_VARIANTS = {0x1F: 0x18, 0x22: 0x21, 0x24: 0x23, 0x32: 0x31, 0x34: 0x33}
# Offered until the inputs are scanned.
DEFAULT_INPUTS = [0x21, 0x23, 0x25, 0x18, 0x14]
# HDMI last, because those are the slow ones.
SCAN_INPUTS = sorted(INPUTS, key=lambda code: code in (0x21, 0x23, 0x31, 0x33))

PICTURE_MODES: dict[int, str] = {
    0x00: "Dynamic",
    0x01: "Standard",
    0x02: "Movie",
    0x03: "Custom",
    0x04: "Natural",
    0x05: "Calibration (TV)",
    0x10: "Entertain",
    0x11: "Internet",
    0x12: "Text",
    0x13: "Custom (PC)",
    0x14: "Advertisement",
    0x15: "Information",
    0x16: "Calibration",
    0x20: "Shop & mall: video",
    0x21: "Shop & mall: text",
    0x22: "Office & school: video",
    0x23: "Office & school: text",
    0x24: "Terminal & station: video",
    0x25: "Terminal & station: text",
    0x26: "Video wall: video",
    0x27: "Video wall: text",
    0x30: "HDR+",
}
DEFAULT_PICTURE_MODES = [0x20, 0x21, 0x22, 0x23, 0x24, 0x25, 0x26, 0x27, 0x16]

SOUND_MODES = {
    0x00: "Standard",
    0x01: "Music",
    0x02: "Movie",
    0x03: "Clear voice",
    0x04: "Custom",
    0x05: "Amplify",
    0x06: "Optimized",
}
COLOR_TONES = {
    0x00: "Cool 2",
    0x01: "Cool 1",
    0x02: "Standard",
    0x03: "Warm 1",
    0x04: "Warm 2",
    0x50: "Off",
}
ENERGY_SAVING = {
    0x00: "Off",
    0x01: "Low",
    0x02: "Medium",
    0x03: "High",
    0x04: "Picture off",
}
# The display translates these between its computer and video variants itself.
ASPECT_RATIOS = {
    0x10: "16:9",
    0x18: "4:3",
    0x20: "Original ratio",
    0x09: "Screen fit",
    0x04: "Zoom",
    0x05: "Zoom 1",
    0x06: "Zoom 2",
    0x31: "Wide zoom",
    0x0D: "Custom",
}
ASPECT_VARIANTS = {0x01: 0x10, 0x0B: 0x18, 0x22: 0x0D}

KEYS: dict[str, int] = {
    "power": 0x02,
    "power_off": 0x98,
    "source": 0x01,
    "menu": 0x1A,
    "home": 0x79,
    "tools": 0x4B,
    "info": 0x1F,
    "up": 0x60,
    "down": 0x61,
    "left": 0x65,
    "right": 0x62,
    "enter": 0x68,
    "return": 0x58,
    "exit": 0x2D,
    "volume_up": 0x07,
    "volume_down": 0x0B,
    "mute": 0x0F,
    "channel_up": 0x12,
    "channel_down": 0x10,
    "play": 0x47,
    "pause": 0x4A,
    "stop": 0x46,
    "rewind": 0x45,
    "fast_forward": 0x48,
    "red": 0x6C,
    "green": 0x14,
    "yellow": 0x15,
    "blue": 0x16,
    "magicinfo": 0x30,
    "lock": 0x77,
    "0": 0x11,
    "1": 0x04,
    "2": 0x05,
    "3": 0x06,
    "4": 0x08,
    "5": 0x09,
    "6": 0x0A,
    "7": 0x0C,
    "8": 0x0D,
    "9": 0x0E,
}
