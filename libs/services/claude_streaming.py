"""Shared Claude streaming — animation, draft, fire-and-forget."""

from __future__ import annotations

import asyncio
import contextlib
import random
from collections.abc import Coroutine
from typing import Any

import structlog
from aiogram import Bot
from aiogram.exceptions import TelegramBadRequest, TelegramRetryAfter

from libs.services.claude_process_manager import ClaudeProcessManager
from libs.templates.claude_streaming import ClaudeStreamingTemplates
from libs.templates.waiting_phrases import get_random_phrase

logger = structlog.get_logger(__name__)

_DRAFT_INTERVAL: float = 0.25
_DRAFT_MIN_CHARS: int = 10
_pending: set[asyncio.Task[None]] = set()


def _on_done(task: asyncio.Task[None]) -> None:
    _pending.discard(task)
    if not task.cancelled() and (exc := task.exception()) is not None:
        logger.error("claude_stream_error", task_name=task.get_name(), exc_info=exc)


async def waiting_animation(bot: Bot, chat_id: int, draft_id: int) -> None:
    dots = [".", "..", "..."]
    while True:
        phrase = get_random_phrase()
        for dot in dots:
            with contextlib.suppress(TelegramBadRequest, TelegramRetryAfter):
                await bot.send_message_draft(
                    chat_id=chat_id,
                    draft_id=draft_id,
                    text=f"{phrase}{dot}",
                    parse_mode=None,
                )
            await asyncio.sleep(0.5)


async def stream_to_draft(
    bot: Bot,
    chat_id: int,
    process_manager: ClaudeProcessManager,
    prompt: str,
) -> tuple[str, str | None]:
    """Stream Claude response with waiting animation. Returns (final_text, error)."""
    draft_id = random.randint(1, 2**31 - 1)
    waiting_task = asyncio.create_task(waiting_animation(bot, chat_id, draft_id))
    accumulated = ""
    last_draft_len = 0
    last_draft_time = 0.0
    animation_stopped = False
    loop = asyncio.get_running_loop()
    error_text: str | None = None

    try:
        async for event in process_manager.send(chat_id, prompt):
            if event.kind == "end":
                accumulated = event.text or accumulated
                break
            if event.kind == "error":
                error_text = event.text
                break
            if not animation_stopped and event.kind in ("text", "thinking"):
                waiting_task.cancel()
                animation_stopped = True
            if event.kind == "thinking":
                draft_text = f"{ClaudeStreamingTemplates.thinking_prefix()}{event.text}"
            elif event.kind == "text":
                draft_text = event.text
                accumulated = event.text
            elif event.kind == "retry":
                draft_text = ClaudeStreamingTemplates.retry_message(event.text)
            elif event.kind == "compacting":
                draft_text = ClaudeStreamingTemplates.compacting_message()
            else:
                continue
            if not draft_text.strip():
                continue
            now = loop.time()
            since_last = now - last_draft_time
            chars_since = len(draft_text) - last_draft_len
            if since_last < _DRAFT_INTERVAL and chars_since < _DRAFT_MIN_CHARS:
                continue
            try:
                await bot.send_message_draft(
                    chat_id=chat_id,
                    draft_id=draft_id,
                    text=draft_text,
                    parse_mode=None,
                )
            except TelegramBadRequest:
                pass
            except TelegramRetryAfter as e:
                await asyncio.sleep(e.retry_after)
            last_draft_time = now
            last_draft_len = len(draft_text)
    except OSError as e:
        # Spawning the `claude` subprocess (or its stdio pipes) failed — missing
        # binary, missing cwd, permissions, broken pipe. Surface it as an error
        # so the caller renders the standard error banner instead of letting the
        # task die silently (no-silent-failure rule). classify_error maps an
        # unrecognised message to #6 unknown → serious → Telegram error topic.
        error_text = f"process spawn/stream failed: {e}"
    finally:
        if not animation_stopped:
            waiting_task.cancel()
        try:
            await bot.send_message_draft(
                chat_id=chat_id,
                draft_id=draft_id,
                text="​",
                parse_mode=None,
            )
        except TelegramBadRequest:
            pass
        except TelegramRetryAfter as e:
            await asyncio.sleep(e.retry_after)
            with contextlib.suppress(TelegramBadRequest, TelegramRetryAfter):
                await bot.send_message_draft(
                    chat_id=chat_id,
                    draft_id=draft_id,
                    text="​",
                    parse_mode=None,
                )

    return accumulated, error_text


def fire_and_forget_stream(coro: Coroutine[Any, Any, None], *, name: str) -> None:
    task = asyncio.create_task(coro, name=name)
    _pending.add(task)
    task.add_done_callback(_on_done)


async def drain_pending_streams() -> None:
    if _pending:
        await asyncio.gather(*_pending, return_exceptions=True)
