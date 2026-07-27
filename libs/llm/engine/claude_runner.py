"""Shared Claude runner: placeholder + waiting animation + run-once, fire-and-forget.

The placeholder + animation are a DM-only affordance. In a GROUP the engine
thinks silently under the hood (fix-1 F2-47): the group turn's ONLY messages
are the engine's replies via GroupSender.
"""

from __future__ import annotations

import asyncio
import contextlib
from collections.abc import Awaitable, Callable, Coroutine
from dataclasses import dataclass
from typing import TYPE_CHECKING, Any

import structlog
from aiogram import Bot
from aiogram.exceptions import (
    TelegramAPIError,
    TelegramBadRequest,
    TelegramForbiddenError,
    TelegramNotFound,
    TelegramRetryAfter,
)

from libs.llm.capture.model import DialogOutcome
from libs.templates.claude_banners import ClaudeBannerTemplates
from libs.templates.waiting_phrases import (
    get_launch_phrase,
    get_random_phrase,
    with_dots,
)

if TYPE_CHECKING:
    from aiogram.types import InlineKeyboardMarkup, Message

    from libs.llm.capture.recorder import DialogHandle
    from libs.llm.engine.claude_process_manager import ClaudeProcessManager, StreamEvent
    from libs.llm.mcp import ToolContext

logger = structlog.get_logger(__name__)

# editMessageText is flood-safe at ~1 edit/s/message; 1.5 s leaves margin
# (2026-06-09 claude-cli-rework design §2.4).
_ANIM_INTERVAL: float = 1.5
_TG_EDIT_ERRORS = (TelegramBadRequest, TelegramNotFound, TelegramRetryAfter)

# Per-tid in-flight runner tasks (2026-06-09 design §2.10/§4.1): a dict (not a
# set) so cleanup
# can cancel exactly one trainee's task. drain_pending_streams() is still called by
# the mock client _drain_all_renders (tests/mock_server, testing.md §21).
_pending: dict[int, asyncio.Task[None]] = {}


def _on_done(task: asyncio.Task[None]) -> None:
    for tid, t in list(_pending.items()):
        if t is task:
            del _pending[tid]
            break
    if not task.cancelled() and (exc := task.exception()) is not None:
        logger.error("claude_stream_error", task_name=task.get_name(), exc_info=exc)


def fire_and_forget_stream(
    coro: Coroutine[Any, Any, None], *, tid: int, name: str
) -> None:
    # One in-flight runner per tid is guaranteed by the busy FSM states; if that
    # invariant ever breaks, the displaced task would lose its strong reference
    # AND become unreachable by cancel_pending — make the breakage loud.
    if (old := _pending.get(tid)) is not None and not old.done():
        logger.warning("claude_stream_overwritten", tid=tid, old_task=old.get_name())
    task = asyncio.create_task(coro, name=name)
    _pending[tid] = task
    task.add_done_callback(_on_done)


def cancel_pending(tid: int) -> None:
    """Cancel a trainee's in-flight runner task (its send() finally reaps the proc)."""
    task = _pending.get(tid)
    if task is not None and not task.done():
        task.cancel()


async def drain_pending_streams() -> None:
    if _pending:
        await asyncio.gather(*_pending.values(), return_exceptions=True)


async def _animate(
    bot: Bot, chat_id: int, message_id: int, started: asyncio.Event
) -> None:
    """Two-phase waiting animation (design §2.7). Phase 1 (until the SDK `init`
    arrives → `started` set by run_once's on_init): «⏳ Запускаюсь» + walking
    dots. Phase 2: the bilingual thinking phrases; dots walk every 1.5 s tick,
    the phrase advances every 4th tick. Cosmetic task — on any non-suppressed
    TelegramAPIError it stops animating and returns (never a stored exception
    that destroys a received answer)."""
    tick = 0
    phrase = get_random_phrase()
    while True:
        await asyncio.sleep(_ANIM_INTERVAL)
        tick += 1
        if not started.is_set():
            text = with_dots(get_launch_phrase(), tick)
        else:
            if tick % 4 == 0:
                phrase = get_random_phrase()
            text = with_dots(phrase, tick)
        try:
            await bot.edit_message_text(
                chat_id=chat_id, message_id=message_id, text=text, parse_mode=None
            )
        except _TG_EDIT_ERRORS:
            continue
        except TelegramAPIError as e:
            # Purely cosmetic task: a network blip / 5xx here must NEVER become
            # a stored exception that re-raises at the finally's `await anim`
            # and destroys a successfully received answer. Stop animating; the
            # placeholder stays static until run_once deletes it.
            logger.warning("claude_anim_edit_failed", tid=chat_id, error=str(e))
            return


@dataclass(frozen=True, slots=True, kw_only=True)
class SessionRoute:
    """How a `run_once` turn is placed — beyond the bare `chat_id` (ф5а).
    `thread_id` is the placeholder's group topic; `session_tid` keys the manager
    SESSION (`send()`'s first arg; None → chat_id). A group dialog keys the
    session by the DIALOG (case/send id), never the shared group chat id —
    otherwise every topic of one group would share one session (§4.4). DM callers
    pass no route (thread None, session keyed by chat_id). kw_only: two
    same-typed optional ints — a positional swap would misroute a session into
    the wrong dialog's memory and type-check clean (post-work type review).

    `placeholder_markup` (fix-5 F2-44) rides here rather than as a ninth
    `run_once` argument: it belongs to the same «where/how this turn appears»
    bundle, and the one caller that needs it already builds a route."""

    thread_id: int | None = None
    session_tid: int | None = None
    placeholder_markup: InlineKeyboardMarkup | None = None


async def _open_placeholder(
    bot: Bot,
    chat_id: int,
    message_thread_id: int | None,
    markup: InlineKeyboardMarkup | None = None,
) -> tuple[Message | None, str | None]:
    """Post the DM thinking placeholder. Returns (placeholder, fatal_error).

    A GROUP (negative chat id) thinks silently — no placeholder is posted and
    both values are None (fix-1 F2-47, owner «думает тихо под капотом»).

    `markup` (fix-5 F2-44) lets a caller keep a way OUT on screen while the model
    thinks — the potential brain dialog passes its ◀ so the manager is never
    locked in. Callers that pass nothing behave exactly as before."""
    if chat_id < 0:
        return None, None
    try:
        return (
            await bot.send_message(
                chat_id,
                with_dots(get_launch_phrase(), 0),
                parse_mode=None,
                message_thread_id=message_thread_id,
                reply_markup=markup,
            ),
            None,
        )
    except TelegramForbiddenError as e:
        # Bot blocked before we could even show a placeholder — never silently die.
        logger.error("claude_placeholder_send_failed", tid=chat_id, error=str(e))
        return None, f"placeholder send failed: {e}"


def _progress_banner(event: StreamEvent) -> str | None:
    """The placeholder text for an in-flight progress event, or None when the
    event carries no visible progress (DM-only affordance — see run_once)."""
    if event.kind == "retry":
        return ClaudeBannerTemplates.retry_message(event.text)
    if event.kind == "compacting":
        return ClaudeBannerTemplates.compacting_message()
    return None


async def run_once(  # noqa: C901
    bot: Bot,
    chat_id: int,
    process_manager: ClaudeProcessManager,
    prompt: str,
    *,
    remember: bool = True,
    tool_context: ToolContext | None = None,
    capture: DialogHandle | None = None,
    route: SessionRoute | None = None,
) -> tuple[str, str | None]:
    """Run one fresh Claude process behind a placeholder + waiting animation.

    Returns (final_text, error). The caller renders the final answer/banner and
    tracks message ids; this helper owns ONLY the transient placeholder.
    `remember=False` runs a memory-less one-shot (the translate turn). `capture`
    (ф2) is the brain dialog handle the engine records this turn on. `route`
    (ф5а) carries a group dialog's topic thread + session key; DM callers omit
    it. The placeholder/animation/deletes always address `chat_id` (the CHAT).

    GROUPS THINK SILENTLY (fix-1 F2-47, owner «в группе… думает тихо под
    капотом»): a negative `chat_id` gets NO placeholder, no animation, no
    retry/compacting edits and no delete — the group turn's ONLY messages are
    the engine's replies via GroupSender. The DM path is unchanged.
    """
    message_thread_id = route.thread_id if route is not None else None
    session_tid = (
        route.session_tid
        if route is not None and route.session_tid is not None
        else chat_id
    )
    started = asyncio.Event()
    placeholder, placeholder_error = await _open_placeholder(
        bot,
        chat_id,
        message_thread_id,
        route.placeholder_markup if route is not None else None,
    )
    if placeholder_error is not None:
        return "", placeholder_error

    # The animation only exists where a placeholder does (DM). A group's
    # ~20-actions/min budget is shared by sends+edits, so tick edits are banned
    # there anyway (fix-2 §4.11A, owner #10.2a).
    anim: asyncio.Task[None] | None = None
    if placeholder is not None:
        anim = asyncio.create_task(
            _animate(bot, chat_id, placeholder.message_id, started),
            name=f"claude-anim-{chat_id}",
        )
    answer = ""
    error_text: str | None = None
    try:
        # aclosing → send()'s finally (process reap) runs even if WE are cancelled.
        async with contextlib.aclosing(
            process_manager.send(
                session_tid,
                prompt,
                remember=remember,
                on_init=started.set,
                tool_context=tool_context,
                capture=capture,
            )
        ) as stream:
            async for event in stream:
                if event.kind == "end":
                    answer = event.text or answer
                    break
                if event.kind == "error":
                    error_text = event.text
                    break
                # A progress banner exists only where a placeholder does — a
                # GROUP thinks silently and has nothing to edit (F2-47).
                banner = _progress_banner(event)
                if banner is not None and placeholder is not None:
                    with contextlib.suppress(*_TG_EDIT_ERRORS):
                        await bot.edit_message_text(
                            chat_id=chat_id,
                            message_id=placeholder.message_id,
                            text=banner,
                            parse_mode=None,
                        )
    except (OSError, ValueError) as e:
        # OSError: spawn/pipe failure escaping the SDK transport. ValueError:
        # defensive only — the SDK's own decode errors are ClaudeSDKError
        # subclasses that send() converts to `error` events itself. Either way
        # the standard error banner upstream, never a stranded user.
        error_text = f"process spawn/stream failed: {e}"
    finally:
        # Ordering (2026-06-09 design §12.16): cancel the animation FIRST,
        # await it, THEN
        # delete the placeholder — a late animation edit racing the delete only
        # hits a suppressed TelegramBadRequest. The await must swallow ANY
        # stored exception (not just CancelledError): a failed cosmetic edit
        # must never skip the delete or discard the received answer.
        if anim is not None:
            anim.cancel()
            try:
                await anim
            except asyncio.CancelledError:
                pass
            except Exception:
                logger.exception("claude_anim_task_error", tid=chat_id)
        if placeholder is not None:
            with contextlib.suppress(TelegramBadRequest, TelegramNotFound):
                await bot.delete_message(chat_id, placeholder.message_id)

    return answer, error_text


async def leave_claude_surface(
    tid: int,
    managers: tuple[ClaudeProcessManager, ...],
    *,
    operator_id: int,
    after: Callable[[], Awaitable[Any]] | None = None,
    capture_outcome: DialogOutcome = DialogOutcome.CANCELLED,
) -> None:
    """Unified catch-all cleanup (design §4.1/§2.3): cancel the in-flight runner
    task, stop every given manager's process for this tid (free if none), delete
    each manager's transcript+pointer memory, close the framed brain dialog (ф2,
    keyed by the Variant-A triple `(surface, tid, operator_id)`), then run the
    surface-specific state-reset (`after`). Safe to over-call: stop_background /
    clear_memory / close_for on an absent process/memory/dialog are no-ops.
    `tid` is the dialog_key (the topic for the lab surface); `operator_id` is the
    initiator who opened the dialog (for manager surfaces they are equal —
    dialog_key == initiator_id). The REQUIRED `operator_id` makes a missed close
    site a type error, not a silent leak. `capture_outcome` is the dialog's
    terminal verdict — default `cancelled`; the lab confirm passes `confirmed`."""
    cancel_pending(tid)
    for manager in managers:
        manager.stop_background(tid)
    for manager in managers:
        await manager.clear_memory(tid)
    for manager in managers:
        recorder = manager.recorder
        if recorder is not None and manager.surface is not None:
            recorder.close_for(manager.surface, tid, operator_id, capture_outcome)
    if after is not None:
        await after()
    logger.info("claude_surface_left", tid=tid)
