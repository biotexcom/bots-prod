"""The unix socket server (plan T17 test 4)."""

from __future__ import annotations

import asyncio
from pathlib import Path

import pytest

from tests.tooling.mcp.tg_rooms.fakes import FakeUserbot
from tooling.mcp.tg_rooms.daemon.config import DaemonConfig
from tooling.mcp.tg_rooms.daemon.main import serve
from tooling.mcp.tg_rooms.daemon.protocol import Command, decode_reply

pytestmark = pytest.mark.timeout(30)


def _config(tmp_path: Path) -> DaemonConfig:
    return DaemonConfig(
        profile="dev",
        api_id=1,
        api_hash="x",
        session_dir=tmp_path,
        socket_path=tmp_path / "tg_rooms.sock",
        dsn="postgresql://localhost/none",
        bot_token="",
        error_topic_group_id=0,
        error_topic_id=0,
    )


async def _ask(socket_path: Path, line: str) -> str:
    reader, writer = await asyncio.open_unix_connection(str(socket_path))
    writer.write((line + "\n").encode())
    await writer.drain()
    answer = await reader.readline()
    writer.close()
    await writer.wait_closed()
    return answer.decode()


async def test_a_ping_is_answered_and_the_server_survives_a_bad_line(
    tmp_path: Path,
) -> None:
    config = _config(tmp_path)
    ready = asyncio.Event()
    serving = asyncio.ensure_future(serve(config, FakeUserbot(), ready=ready))
    await asyncio.wait_for(ready.wait(), timeout=5)
    try:
        ok = decode_reply(await _ask(config.socket_path, Command("ping", {}).encode()))
        assert ok.ok and ok.result == {"pong": True}

        bad = decode_reply(await _ask(config.socket_path, "{not json"))
        assert bad.ok is False

        # The point of the previous line: the server is STILL up after it.
        again = decode_reply(
            await _ask(config.socket_path, Command("ping", {}).encode())
        )
        assert again.ok
    finally:
        serving.cancel()
        with pytest.raises(asyncio.CancelledError):
            await serving


async def test_the_socket_file_is_removed_when_the_server_stops(
    tmp_path: Path,
) -> None:
    config = _config(tmp_path)
    ready = asyncio.Event()
    serving = asyncio.ensure_future(serve(config, FakeUserbot(), ready=ready))
    await asyncio.wait_for(ready.wait(), timeout=5)
    assert config.socket_path.exists()
    serving.cancel()
    with pytest.raises(asyncio.CancelledError):
        await serving
    # A stale socket file would make the next start fail with EADDRINUSE.
    assert not config.socket_path.exists()


async def test_a_stale_socket_file_does_not_block_a_restart(tmp_path: Path) -> None:
    config = _config(tmp_path)
    config.socket_path.write_text("leftover from a killed process")
    ready = asyncio.Event()
    serving = asyncio.ensure_future(serve(config, FakeUserbot(), ready=ready))
    await asyncio.wait_for(ready.wait(), timeout=5)
    try:
        reply = decode_reply(
            await _ask(config.socket_path, Command("ping", {}).encode())
        )
        assert reply.ok
    finally:
        serving.cancel()
        with pytest.raises(asyncio.CancelledError):
            await serving
