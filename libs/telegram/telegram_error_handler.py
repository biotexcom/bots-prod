"""Logging handler — sends ERROR+ logs to Telegram error topic."""

import asyncio
import logging
import traceback
from datetime import UTC, datetime

from aiogram import Bot
from aiogram.exceptions import TelegramAPIError


class TelegramErrorHandler(logging.Handler):
    """Sends ERROR/CRITICAL logs to a Telegram forum topic via Bot."""

    __slots__ = ("_bot", "_chat_id", "_last_error", "_pending", "_topic_id")

    def __init__(self, bot: Bot, chat_id: int, topic_id: int) -> None:
        super().__init__(level=logging.ERROR)
        self._bot = bot
        self._chat_id = chat_id
        self._topic_id = topic_id
        self._last_error: str | None = None
        self._pending: set[asyncio.Task[None]] = set()

    def emit(self, record: logging.LogRecord) -> None:
        try:
            task = asyncio.create_task(self._send(record), name="tg-error-send")
            self._pending.add(task)
            task.add_done_callback(self._pending.discard)
        except RuntimeError:
            pass  # no event loop

    async def _send(self, record: logging.LogRecord) -> None:
        try:
            text = self._format_record(record)
            if text == self._last_error:
                return
            self._last_error = text
            await self._bot.send_message(
                chat_id=self._chat_id,
                message_thread_id=self._topic_id,
                text=text,
                parse_mode="HTML",
            )
        except TelegramAPIError:
            pass

    @staticmethod
    def _format_record(record: logging.LogRecord) -> str:
        ts = datetime.now(tz=UTC).strftime("%H:%M:%S")
        loc = f"{record.filename}:{record.lineno}"

        # structlog via wrap_for_formatter stores event_dict as record.msg
        if isinstance(record.msg, dict):
            event_dict: dict[str, object] = record.msg
            event = str(event_dict.get("event", ""))
            skip = {"event", "level", "timestamp"}
            ctx = {k: v for k, v in event_dict.items() if k not in skip}
            ctx_str = "\n".join(f"{k}={v}" for k, v in ctx.items())
            body = f"{event}\n{ctx_str}" if ctx_str else event
        else:
            body = record.getMessage()

        parts = [
            f"<b>{record.levelname}</b> {ts}",
            f"<code>{loc}</code>",
            f"<code>{_escape_html(body)}</code>",
        ]
        if record.exc_info and record.exc_info[0] is not None:
            tb = "".join(traceback.format_exception(*record.exc_info))
            if len(tb) > 2000:
                tb = tb[:1000] + "\n...\n" + tb[-1000:]
            parts.append(f"<pre>{_escape_html(tb)}</pre>")
        msg = "\n".join(parts)
        return msg[:4000] if len(msg) > 4000 else msg


def _escape_html(text: str) -> str:
    """Escape HTML special chars for Telegram."""
    return text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def setup_telegram_error_handler(
    bot: Bot,
    chat_id: int,
    topic_id: int,
) -> None:
    """Attach TelegramErrorHandler to root logger. No-op if chat_id=0."""
    if not chat_id or not topic_id:
        return
    logging.getLogger().addHandler(
        TelegramErrorHandler(bot, chat_id, topic_id),
    )
