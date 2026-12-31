"""Protocol tests against a simulated display, modelled on a DM48E."""

from __future__ import annotations

import asyncio
import importlib.util
from pathlib import Path
import sys

import pytest

# Loaded by path, so that these tests also run without Home Assistant.
_PATH = Path(__file__).parents[1] / "custom_components/samsung_signage/api.py"
_SPEC = importlib.util.spec_from_file_location("samsung_signage_api", _PATH)
api = importlib.util.module_from_spec(_SPEC)
sys.modules[_SPEC.name] = api
_SPEC.loader.exec_module(api)

INPUTS = {0x08, 0x0C, 0x14, 0x18, 0x20, 0x21, 0x23, 0x25, 0x60, 0x61}
PICTURE_MODES = {0x16, *range(0x20, 0x28)}


class FakeDisplay:
    """Answers like the DM48E did."""

    def __init__(self, display_id: int = 0) -> None:
        self.display_id = display_id
        self.power = 1
        self.values = {
            0x12: 51, 0x13: 0, 0x14: 0x23, 0x15: 0x10, 0x24: 70, 0x25: 45, 0x26: 80,
            0x33: 0, 0x3F: 160, 0x58: 80, 0x70: 1, 0x71: 0x21, 0x72: 0, 0x77: 0,
            0x92: 0, 0xB5: 1, 0xF9: 0,
        }  # fmt: skip
        self.fixed = {
            0x0B: b"0ABCDE000000A\0\0\0",
            0x0D: bytes((0, 0, 2, 1, 40, 0)),
            0x0E: b"T-TEST-1020.6",
            0x67: b"[Signage]Lobby",
            0x83: b"\x04\x7b",
            0x8A: b"DM48E",
        }
        self.silent: set[int] = set()
        self.refuse_mute = 0
        self.stale: bytes | None = None
        self.keys: list[int] = []
        self.sets: list[tuple[int, int]] = []

    async def start(self, port: int = 0) -> None:
        self.server = await asyncio.start_server(self._serve, "127.0.0.1", port)
        self.port = self.server.sockets[0].getsockname()[1]

    async def stop(self) -> None:
        self.server.close()

    def reply(self, ok: bool, command: int, data: bytes) -> bytes:
        body = bytes((0xFF, self.display_id, len(data) + 2, ord("A" if ok else "N")))
        body += bytes((command,)) + data
        return b"\xaa" + body + bytes((sum(body) & 0xFF,))

    async def _serve(self, reader, writer) -> None:
        try:
            while True:
                header, command, display_id, length = await reader.readexactly(4)
                rest = await reader.readexactly(length + 1)
                assert header == 0xAA
                assert (command + display_id + length + sum(rest[:-1])) & 0xFF == rest[-1]
                if display_id != self.display_id or command in self.silent:
                    continue
                if self.stale:
                    writer.write(self.stale)
                    self.stale = None
                answer = self._answer(command, rest[:-1])
                writer.write(self.reply(answer is not None, command, answer or b"\x01"))
                await writer.drain()
        except (asyncio.IncompleteReadError, ConnectionError):
            pass
        finally:
            writer.close()

    def _answer(self, command: int, data: bytes) -> bytes | None:
        if command == 0x11:
            if data:
                self.power = 1 if data[0] else 0
            return bytes((self.power,))
        if command == 0x00:
            v = self.values
            return bytes((self.power, v[0x12], v[0x13], v[0x14], v[0x15], 0, 0))
        if not self.power:
            return None
        if command == 0x1B:
            return b"\x81020000abcdef" if data == b"\x81" else None
        if command == 0xB0:
            self.keys.append(data[0])
            return data
        if command in self.fixed and not data:
            return self.fixed[command]
        if command not in self.values:
            return None
        if data:
            if command == 0x14 and data[0] not in INPUTS:
                return None
            if command == 0x71 and data[0] not in PICTURE_MODES:
                return None
            if command == 0x72:
                return None
            if command == 0x13 and data[0] and self.refuse_mute:
                self.refuse_mute -= 1
                return None
            self.values[command] = data[0]
            self.sets.append((command, data[0]))
            return data[:1]
        return bytes((self.values[command],))


@pytest.fixture
async def fake():
    display = FakeDisplay()
    await display.start()
    yield display
    await display.stop()


@pytest.fixture
def client(fake):
    return api.SamsungSignageClient("127.0.0.1", fake.port, 0)


def test_build_request() -> None:
    # The volume example from Samsung's protocol: AA 12 01 01 0A 1E.
    assert api.build_request(0x12, 1, b"\x0a").hex() == "aa1201010a1e"


async def test_info(client) -> None:
    assert await client.async_get_info() == {
        "serial": "0ABCDE000000A",
        "firmware": "T-TEST-1020.6",
        "model": "DM48E",
        "name": "Lobby",
        "mac": "02:00:00:ab:cd:ef",
    }


async def test_batch_marks_refused(client) -> None:
    assert await client.batch([(0x12, b""), (0x27, b""), (0x24, b"")]) == [
        b"\x33",
        None,
        b"\x46",
    ]


async def test_set_and_refusal(client, fake) -> None:
    assert await client.command(0x12, b"\x14") == b"\x14"
    assert fake.values[0x12] == 0x14
    with pytest.raises(api.SamsungSignageCommandError):
        await client.command(0x14, b"\x40")


async def test_skips_reply_to_another_command(client, fake) -> None:
    fake.stale = fake.reply(True, 0x11, b"\x01")
    assert await client.command(0x12) == b"\x33"


async def test_mute_is_retried(client, fake, monkeypatch) -> None:
    monkeypatch.setattr(api, "MUTE_RETRY_SECONDS", 0)
    fake.refuse_mute = 2
    assert await client.command(0x13, b"\x01") == b"\x01"


async def test_scan(client) -> None:
    assert await client.async_scan(0x14, [0x40, 0x21, 0x31, 0x25]) == [0x21, 0x25]


async def test_wrong_display_id_is_a_connection_error(fake, monkeypatch) -> None:
    monkeypatch.setattr(api, "REPLY_TIMEOUT", 0.1)
    client = api.SamsungSignageClient("127.0.0.1", fake.port, 7)
    with pytest.raises(api.SamsungSignageConnectionError):
        await client.command(0x11)


async def test_not_mdc() -> None:
    async def serve(reader, writer):
        writer.write(b"HTTP/1.1 400 Bad Request\r\n\r\n")
        await writer.drain()
        writer.close()

    server = await asyncio.start_server(serve, "127.0.0.1", 0)
    port = server.sockets[0].getsockname()[1]
    with pytest.raises(api.SamsungSignageProtocolError):
        await api.SamsungSignageClient("127.0.0.1", port).command(0x11)
    server.close()
