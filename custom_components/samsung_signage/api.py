"""Client for Samsung's MDC (Multiple Display Control) protocol over TCP.

No Home Assistant dependency. A request is ``AA <command> <id> <length> <data>
<checksum>`` and the reply ``AA FF <id> <length> 'A'|'N' <command> <data> <checksum>``,
where N means that the display refused the command.
"""

from __future__ import annotations

import asyncio
from collections.abc import Iterable
import logging
import socket

_LOGGER = logging.getLogger(__name__)

DEFAULT_PORT = 1515
DEFAULT_DISPLAY_ID = 0

CMD_STATUS = 0x00
CMD_SERIAL = 0x0B
CMD_ERRORS = 0x0D
CMD_FIRMWARE = 0x0E
CMD_POWER = 0x11
CMD_VOLUME = 0x12
CMD_MUTE = 0x13
CMD_INPUT = 0x14
CMD_ASPECT = 0x15
CMD_SYSTEM = 0x1B
CMD_CONTRAST = 0x24
CMD_BRIGHTNESS = 0x25
CMD_SHARPNESS = 0x26
CMD_COLOR = 0x27
CMD_TINT = 0x28
CMD_AUTO_POWER = 0x33
CMD_COLOR_TONE = 0x3E
CMD_COLOR_TEMPERATURE = 0x3F
CMD_BACKLIGHT = 0x58
CMD_NAME = 0x67
CMD_OSD = 0x70
CMD_PICTURE_MODE = 0x71
CMD_SOUND_MODE = 0x72
CMD_KEY_LOCK = 0x77
CMD_PANEL_TIME = 0x83
CMD_MODEL = 0x8A
CMD_ENERGY_SAVING = 0x92
CMD_KEY = 0xB0
CMD_NETWORK_STANDBY = 0xB5
CMD_PANEL = 0xF9

SYSTEM_MAC = 0x81

POWER_OFF = 0
POWER_ON = 1
POWER_REBOOT = 2

CONNECT_TIMEOUT = 5.0
REPLY_TIMEOUT = 4.0
# Changing to an HDMI input is only answered once the display has locked on to it,
# which took over 7 seconds on a DM48E.
INPUT_TIMEOUT = 15.0
# The display sometimes refuses to mute just after its volume changed.
MUTE_ATTEMPTS = 6
MUTE_RETRY_SECONDS = 0.5

_HEADER = 0xAA
_REPLY = 0xFF
_ACK = ord("A")
_NAK = ord("N")


class SamsungSignageError(Exception):
    """Base error."""


class SamsungSignageConnectionError(SamsungSignageError):
    """The display cannot be reached, or stopped answering."""


class SamsungSignageProtocolError(SamsungSignageError):
    """The answer is not MDC."""


class SamsungSignageCommandError(SamsungSignageError):
    """The display refused a command."""


def build_request(command: int, display_id: int, data: bytes = b"") -> bytes:
    body = bytes((command, display_id, len(data))) + data
    return bytes((_HEADER,)) + body + bytes((sum(body) & 0xFF,))


def text(data: bytes | None) -> str:
    """Decode a text reply, which can be padded with zero bytes."""
    return (data or b"").split(b"\0")[0].decode("utf-8", errors="replace").strip()


async def _read_reply(reader: asyncio.StreamReader) -> tuple[int, int, bytes]:
    """The next reply as (ACK or NAK, command, data)."""
    header = await reader.readexactly(4)
    if header[0] != _HEADER or header[1] != _REPLY:
        raise SamsungSignageProtocolError(f"Unexpected answer: {header.hex(' ')}")
    length = header[3]
    rest = await reader.readexactly(length + 1)
    if (sum(header[1:]) + sum(rest[:-1])) & 0xFF != rest[-1]:
        raise SamsungSignageProtocolError("Wrong checksum in the answer")
    if length < 2 or rest[0] not in (_ACK, _NAK):
        raise SamsungSignageProtocolError(f"Unexpected answer: {rest.hex(' ')}")
    return rest[0], rest[1], rest[2:-1]


class SamsungSignageClient:
    """Talks to one display, one command at a time.

    The connection is opened for each batch of commands. The display mixes up the
    replies to several open connections, so none is kept open in between.
    """

    def __init__(
        self, host: str, port: int = DEFAULT_PORT, display_id: int = DEFAULT_DISPLAY_ID
    ) -> None:
        self.host = host
        self.port = port
        self.display_id = display_id
        self._lock = asyncio.Lock()

    async def batch(
        self, commands: Iterable[tuple[int, bytes]]
    ) -> list[bytes | None]:
        """Send commands over one connection. None stands for a refused command."""
        async with self._lock:
            try:
                async with asyncio.timeout(CONNECT_TIMEOUT):
                    reader, writer = await asyncio.open_connection(self.host, self.port)
            except (OSError, TimeoutError) as err:
                raise SamsungSignageConnectionError(
                    f"Cannot connect to {self.host}:{self.port}"
                ) from err
            try:
                return [
                    await self._exchange(reader, writer, command, data)
                    for command, data in commands
                ]
            except TimeoutError as err:
                raise SamsungSignageConnectionError(
                    f"{self.host} did not answer"
                ) from err
            except (OSError, EOFError) as err:
                raise SamsungSignageConnectionError(
                    f"{self.host} closed the connection"
                ) from err
            finally:
                writer.close()
                try:
                    await writer.wait_closed()
                except OSError:
                    pass

    async def _exchange(
        self,
        reader: asyncio.StreamReader,
        writer: asyncio.StreamWriter,
        command: int,
        data: bytes,
    ) -> bytes | None:
        writer.write(build_request(command, self.display_id, data))
        await writer.drain()
        async with asyncio.timeout(
            INPUT_TIMEOUT if command == CMD_INPUT and data else REPLY_TIMEOUT
        ):
            while True:
                status, replied, answer = await _read_reply(reader)
                if replied == command:
                    return answer if status == _ACK else None
                # A late reply, or one meant for another controller.
                _LOGGER.debug("Skipped a reply to command %02x", replied)

    async def command(self, command: int, data: bytes = b"") -> bytes:
        """Send one command and return the data of its reply."""
        attempts = MUTE_ATTEMPTS if command == CMD_MUTE and data else 1
        for attempt in range(attempts):
            if attempt:
                await asyncio.sleep(MUTE_RETRY_SECONDS)
            answer = (await self.batch([(command, data)]))[0]
            if answer is not None:
                return answer
        raise SamsungSignageCommandError(
            f"The display refused command {command:02X}"
            + (f" with data {data.hex(' ')}" if data else "")
        )

    async def async_get_info(self) -> dict[str, str]:
        """Identity of the display. It answers these in standby only in part."""
        serial, firmware, model, name, mac = await self.batch(
            [
                (CMD_SERIAL, b""),
                (CMD_FIRMWARE, b""),
                (CMD_MODEL, b""),
                (CMD_NAME, b""),
                (CMD_SYSTEM, bytes((SYSTEM_MAC,))),
            ]
        )
        info = {
            "serial": text(serial),
            "firmware": text(firmware),
            "model": text(model),
            "name": text(name).removeprefix("[Signage]").strip(),
            "mac": "",
        }
        digits = text((mac or b"")[1:]).lower()
        if len(digits) == 12 and all(c in "0123456789abcdef" for c in digits):
            info["mac"] = ":".join(digits[i : i + 2] for i in range(0, 12, 2))
        return {key: value for key, value in info.items() if value}

    async def async_scan(self, command: int, codes: Iterable[int]) -> list[int]:
        """The codes the display accepts, found by trying each one."""
        found: list[int] = []
        for code in codes:
            try:
                answer = (await self.batch([(command, bytes((code,)))]))[0]
            except SamsungSignageConnectionError as err:
                # Some inputs keep the display busy. Give up only if it is gone.
                _LOGGER.debug("No answer to %02x %02x: %s", command, code, err)
                await self.batch([(CMD_POWER, b"")])
                continue
            if answer is not None:
                found.append(code)
        return found


def send_wake_on_lan(mac: str, addresses: Iterable[str]) -> None:
    """Broadcast a Wake-on-LAN packet."""
    packet = b"\xff" * 6 + bytes.fromhex(mac.replace(":", "")) * 16
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
        sock.setsockopt(socket.SOL_SOCKET, socket.SO_BROADCAST, 1)
        for address in addresses:
            try:
                sock.sendto(packet, (address, 9))
            except OSError as err:
                _LOGGER.debug("Wake-on-LAN to %s failed: %s", address, err)
