"""The daemon entrypoint: a unix socket, one MTProto client, a heartbeat.

Runs OUTSIDE the bot process, which is why it attaches the Telegram error handler
to its OWN aiogram Bot: nothing else would forward its failures to the error
topic, and an estate tool nobody hears from is an estate tool nobody trusts.
"""

from __future__ import annotations

import asyncio
import signal
from collections.abc import Awaitable, Callable

import structlog
from aiogram import Bot

from libs.core.logging_config import setup_logging
from libs.telegram.telegram_error_handler import setup_telegram_error_handler
from tooling.mcp.tg_rooms.daemon.commands import UserbotPort, handle_line
from tooling.mcp.tg_rooms.daemon.config import (
    HEARTBEAT_SECONDS,
    DaemonConfig,
    load_config,
)

logger = structlog.get_logger(__name__)

# Strong refs: a bare create_task can be garbage-collected mid-flight.
_TASKS: set[asyncio.Task[None]] = set()


def _reap(task: asyncio.Task[None]) -> None:
    """Drop the strong ref AND say if the task died (post-work review: the one
    task spawned here is the heartbeat, whose whole job is telling a silent
    death from a quiet day — a reaper that discards without looking would let
    the watchman itself die silently). The `group_sender_worker_died` shape."""
    _TASKS.discard(task)
    if task.cancelled():
        return
    exc = task.exception()
    if exc is not None:
        logger.error("room_daemon_task_died", task=task.get_name(), exc_info=exc)


def spawn(coro: Awaitable[None], *, name: str) -> None:
    """Fire a supervised background task (async-safety rule §7)."""
    task = asyncio.ensure_future(coro)
    task.set_name(name)
    _TASKS.add(task)
    task.add_done_callback(_reap)


async def serve(
    config: DaemonConfig,
    port: UserbotPort,
    *,
    ready: asyncio.Event | None = None,
) -> None:
    """Accept newline-delimited commands on the unix socket until cancelled."""

    async def _on_client(
        reader: asyncio.StreamReader, writer: asyncio.StreamWriter
    ) -> None:
        try:
            while line := await reader.readline():
                reply = await handle_line(line, port)
                writer.write((reply.encode() + "\n").encode())
                await writer.drain()
        finally:
            writer.close()

    config.socket_path.parent.mkdir(parents=True, exist_ok=True)
    config.socket_path.unlink(missing_ok=True)
    server = await asyncio.start_unix_server(_on_client, path=str(config.socket_path))
    await logger.ainfo("room_daemon_started", profile=config.profile)
    if ready is not None:
        ready.set()
    try:
        async with server:
            await server.serve_forever()
    finally:
        config.socket_path.unlink(missing_ok=True)
        await logger.ainfo("room_daemon_completed", profile=config.profile)


async def heartbeat(
    is_connected: Callable[[], bool], *, every: int = HEARTBEAT_SECONDS
) -> None:
    """Say we are alive; page loudly the moment the client is not connected.

    A userbot that silently lost its connection looks exactly like a quiet day —
    this is what tells the difference.
    """
    while True:
        if is_connected():
            await logger.ainfo("room_daemon_heartbeat")
        else:
            await logger.aerror("room_daemon_silent")
        await asyncio.sleep(every)


def install_signal_handlers(stop: asyncio.Event) -> None:
    """SIGTERM/SIGINT set the stop event — the client gets to close cleanly."""
    loop = asyncio.get_running_loop()
    for sig in (signal.SIGTERM, signal.SIGINT):
        loop.add_signal_handler(sig, stop.set)


async def main() -> None:  # pragma: no cover — the live wiring, probed at T20
    config = load_config()
    setup_logging(json_logs=True)
    if config.bot_token and config.error_topic_group_id:
        setup_telegram_error_handler(
            Bot(token=config.bot_token),
            config.error_topic_group_id,
            config.error_topic_id,
        )

    import asyncpg

    from tooling.mcp.tg_rooms.daemon.deletion_feed import PostgresDeletionFeed
    from tooling.mcp.tg_rooms.daemon.observer import mirror_deletion
    from tooling.mcp.tg_rooms.daemon.userbot import PyrogramUserbot

    userbot = PyrogramUserbot(config)
    await userbot.start()
    # T37: a bot cannot see a human delete a message; the userbot can, and it
    # holds the creator rights that let it remove the twin. Its own small pool —
    # the daemon runs outside the bot process and shares nothing with it.
    pool = await asyncpg.create_pool(config.dsn, min_size=1, max_size=2)
    assert pool is not None
    feed = PostgresDeletionFeed(pool)

    async def _on_deleted(channel_id: int, message_ids: tuple[int, ...]) -> None:
        await mirror_deletion(
            channel_id=channel_id,
            message_ids=message_ids,
            feed=feed,
            deleter=userbot,
        )

    userbot.watch_deletions(_on_deleted)
    stop = asyncio.Event()
    install_signal_handlers(stop)
    spawn(heartbeat(userbot.is_connected), name="tg_rooms_heartbeat")
    serving = asyncio.ensure_future(serve(config, userbot))
    try:
        await stop.wait()
    finally:
        serving.cancel()
        await userbot.stop()
        await pool.close()


if __name__ == "__main__":  # pragma: no cover
    asyncio.run(main())
