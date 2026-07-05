"""brain_dialog — the buttonless conductor engine (1c §4.1, foundation §3).

The manager (or, in 1d, a lab operator) types free text; the surface BRAIN
conducts the dialog via `ClaudeProcessManager.send(tool_context=…)`. CODE keeps
only the deterministic frame: the busy FSM window, the reply keyboards (C19),
the `[[CONFIRM]]` sentinel contract (C5) and the ✅ DB-outcome seatbelt (C7).

Six lab-ready seams (C6 — ALL project specifics enter as callbacks/values):
1. `DialogTarget` — where replies go (manager DM now; group+topic in 1d).
2. `dialog_key` — the process/session key (manager telegram_id; topic in 1d).
3. `output_language` — fixed, or None = the user's UI language.
4. `outcome_ok` — the ✅ DB-outcome verifier (C7), adapter-supplied.
5. `on_success` — the adapter's collapse+cleanup (see `dialog_collapse`).
6. input feed — the adapter's aiogram handlers call `feed_input`.

This module imports libs ONLY (drift-locked) — the aiogram router, DI and
renders live in the consumer adapter (`producer_dialog.py`).
"""

from __future__ import annotations

import contextlib
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from typing import Any

import structlog
from aiogram import Bot
from aiogram.exceptions import TelegramBadRequest
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup

from libs.core.i18n import current_lang
from libs.flows.text_input_llm import FlowStepAction, FlowStepCb
from libs.llm.engine.claude_process_manager import ClaudeProcessManager
from libs.llm.engine.claude_runner import fire_and_forget_stream, run_once
from libs.llm.mcp.registry import ToolContext
from libs.telegram.colored_button import styled_button
from libs.telegram.llm_message import send_llm_text
from libs.templates.claude_banners import (
    ClaudeBannerTemplates,
    ErrorCategory,
    log_claude_error,
)
from libs.templates.flows import FlowPrompts

logger = structlog.get_logger(__name__)

CONFIRM_SENTINEL = "[[CONFIRM]]"
# The brain pre-composes the ✅ toast ON the confirm turn (owner decision
# 2026-07-04): the callback answer-window is open only seconds after the
# press, while the outcome arrives a full model-turn later — so the intent
# text («Отправляю в лабораторию…») is prepared in advance and flashed the
# instant ✅ is pressed; the redrawn card is the "all done" signal.
TOAST_PREFIX = "[[TOAST:"
TOAST_SUFFIX = "]]"

# Fatal categories get Cancel only (retry-in-place is pointless); kept as a
# 1-line copy of the normalizer's split — the engine must not import apps.*.
_FATAL_CATEGORIES: frozenset[ErrorCategory] = frozenset({"credit_limit", "auth"})


class BrainDialogSG(StatesGroup):
    in_dialog = State()  # typed input OPEN
    normalizing = State()  # busy window (model streaming) — content-blocked
    committing = State()  # post-✅ window — content-blocked


_BRAIN_STATES = frozenset(
    s.state
    for s in (
        BrainDialogSG.in_dialog,
        BrainDialogSG.normalizing,
        BrainDialogSG.committing,
    )
)


def split_confirm_sentinel(text: str) -> tuple[str, bool]:
    """Strip the sentinel when the LAST non-empty line is exactly the marker.
    Returns (text_without_marker, is_confirm). Structural — never regex free
    text (C5): a mid-line `[[CONFIRM]]` is NOT a confirm."""
    lines = text.split("\n")
    for i in range(len(lines) - 1, -1, -1):
        if not lines[i].strip():
            continue
        if lines[i].strip() == CONFIRM_SENTINEL:
            return "\n".join(lines[:i]).rstrip(), True
        return text, False
    return text, False


def split_toast_line(text: str) -> tuple[str, str | None]:
    """Strip the FIRST whole `[[TOAST: …]]` line; return (text, toast|None).
    Structural like the confirm sentinel — the line must be exactly the
    marker (never mid-line); the raw marker must never reach the manager."""
    lines = text.split("\n")
    for i, line in enumerate(lines):
        stripped = line.strip()
        if stripped.startswith(TOAST_PREFIX) and stripped.endswith(TOAST_SUFFIX):
            toast = stripped[len(TOAST_PREFIX) : -len(TOAST_SUFFIX)].strip()
            rest = "\n".join(lines[:i] + lines[i + 1 :]).strip("\n")
            return rest, toast or None
    return text, None


@dataclass(frozen=True, slots=True)
class DialogTarget:  # seam 1
    chat_id: int
    # Group-topic placement (the 1d lab dialogs): forwarded as
    # message_thread_id by every send path — run_once placeholder, engine
    # replies, banners, saved-screen note. None = plain DM (manager surface).
    thread_id: int | None = None


@dataclass(frozen=True, slots=True)
class BrainTurnDeps:
    bot: Bot
    manager: ClaudeProcessManager
    state: FSMContext
    target: DialogTarget
    dialog_key: int  # seam 2 (manager = telegram_id)
    output_language: str | None  # seam 3 (None = OUTPUT-LANGUAGE per UI lang)


def _step_btn(action: FlowStepAction, label: str) -> InlineKeyboardButton:
    return styled_button(label, FlowStepCb(step=action).pack(), style="primary")


def _cancel_btn() -> InlineKeyboardButton:
    return _step_btn(FlowStepAction.CANCEL, FlowPrompts.flow_cancel_label())


def _edit_btn() -> InlineKeyboardButton:
    return _step_btn(FlowStepAction.EDIT, FlowPrompts.edit_label())


def _confirm_keyboard() -> InlineKeyboardMarkup:
    confirm = _step_btn(FlowStepAction.CONFIRM, FlowPrompts.confirm_label())
    return InlineKeyboardMarkup(
        inline_keyboard=[[confirm, _edit_btn()], [_cancel_btn()]]
    )


def _cancel_keyboard() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[[_cancel_btn()]])


def _banner_keyboard(category: ErrorCategory | None) -> InlineKeyboardMarkup:
    if category in _FATAL_CATEGORIES:
        return InlineKeyboardMarkup(inline_keyboard=[[_cancel_btn()]])
    return InlineKeyboardMarkup(inline_keyboard=[[_edit_btn(), _cancel_btn()]])


async def append_dialog_msgs(state: FSMContext, msg_ids: list[int]) -> None:
    """Track BOT messages for the eventual collapse; the LAST bot message is
    the collapse's edit-into-anchor candidate. PUBLIC — adapters must append
    their own bot replies through THIS (never raw `update_data`) so the
    `last_bot_msg_id` invariant has exactly one writer."""
    if not msg_ids:
        return
    data = await state.get_data()
    ids = list(data.get("dialog_msg_ids", []))
    ids.extend(msg_ids)
    await state.update_data(dialog_msg_ids=ids, last_bot_msg_id=msg_ids[-1])


async def _send_banner(
    deps: BrainTurnDeps, text: str, category: ErrorCategory | None
) -> None:
    msg = await deps.bot.send_message(
        chat_id=deps.target.chat_id,
        text=text,
        reply_markup=_banner_keyboard(category),
        message_thread_id=deps.target.thread_id,
    )
    await append_dialog_msgs(deps.state, [msg.message_id])


async def feed_input(
    deps: BrainTurnDeps,
    *,
    prompt: str,
    tool_context: ToolContext,
    log_extra: dict[str, Any],
) -> None:
    """in_dialog → normalizing, then fire_and_forget_stream(_turn_task). The
    adapter builds `prompt` (C16 blocks) and `tool_context` (surface, file_id)."""
    # New input retires every EARLIER keyboard (the normalizer's pattern,
    # text_input_cli: strip-then-think): a typed correction must kill the
    # previous confirm's live [✅] — pressing it later would confirm a stale
    # intent. User-message ids in the ledger just 400 → suppressed.
    data = await deps.state.get_data()
    for mid in data.get("dialog_msg_ids", []):
        with contextlib.suppress(TelegramBadRequest):
            await deps.bot.edit_message_reply_markup(
                chat_id=deps.target.chat_id,
                message_id=int(mid),
                reply_markup=None,
            )
    lang = deps.output_language or current_lang()
    full_prompt = f"OUTPUT-LANGUAGE: {lang}\n{prompt}"
    await deps.state.set_state(BrainDialogSG.normalizing)
    fire_and_forget_stream(
        _turn_task(
            deps,
            prompt=full_prompt,
            tool_context=tool_context,
            log_extra=log_extra,
        ),
        tid=deps.dialog_key,
        name=f"brain-dialog-{deps.dialog_key}",
    )


async def _turn_task(
    deps: BrainTurnDeps,
    *,
    prompt: str,
    tool_context: ToolContext,
    log_extra: dict[str, Any],
) -> None:
    # Last-resort guard (logging.md §5 — no silent bot failure): an unexpected
    # raise would strand the manager in `normalizing` (content-blocked, no
    # buttons) in dead silence. Log once, reopen input, show the generic banner.
    try:
        await _turn_task_body(
            deps, prompt=prompt, tool_context=tool_context, log_extra=log_extra
        )
    except Exception:
        logger.exception("brain_dialog_turn_failed", **log_extra)
        if await deps.state.get_state() == BrainDialogSG.normalizing.state:
            await deps.state.set_state(BrainDialogSG.in_dialog)
        with contextlib.suppress(Exception):
            await _send_banner(deps, FlowPrompts.brain_could_not_process(), None)


async def _turn_task_body(
    deps: BrainTurnDeps,
    *,
    prompt: str,
    tool_context: ToolContext,
    log_extra: dict[str, Any],
) -> None:
    final_text, error_text = await run_once(
        deps.bot,
        deps.target.chat_id,
        deps.manager,
        prompt,
        tool_context=tool_context,
        message_thread_id=deps.target.thread_id,
    )

    current = await deps.state.get_state()
    if current not in _BRAIN_STATES:
        # The manager left the dialog mid-answer (/start, cancel race): the
        # computed answer is deliberately discarded — log the hole.
        logger.info(
            "brain_dialog_answer_discarded_stale_state",
            state=current,
            **log_extra,
        )
        return

    if error_text or not final_text:
        classified = ClaudeBannerTemplates.classify_error(error_text or "")
        log_claude_error(
            classified,
            "brain_dialog_claude_error",
            error=error_text or "empty_response",
            **log_extra,
        )
        banner = classified.banner_or(FlowPrompts.brain_could_not_process())
        # Banner + id-append happen while still content-blocked (review [9]);
        # a send failure is caught by _turn_task's guard which reopens input —
        # the manager is never stranded in the busy window.
        await _send_banner(deps, banner, classified.category)
        await deps.state.set_state(BrainDialogSG.in_dialog)
        return

    body, is_confirm = split_confirm_sentinel(final_text)
    body, toast = split_toast_line(body)
    if is_confirm:
        # Stash the brain-composed ✅ toast (None overwrites a stale one from
        # an earlier confirm on the same dialog) — the adapter answers the
        # press with it INSTANTLY, inside Telegram's answer window.
        await deps.state.update_data(confirm_toast=toast)
    if not body.strip():
        # A marker-only reply (review [7]): an empty message would 400 —
        # fall back to the bare confirm question.
        body = FlowPrompts.confirm_question()
    keyboard = _confirm_keyboard() if is_confirm else _cancel_keyboard()
    # Send + record ids BEFORE reopening input (review [9]): while the state is
    # still `normalizing` the manager is content-blocked, so the id append
    # cannot race a new-message handler's own read-modify-write. A send failure
    # here is caught by _turn_task's last-resort guard, which reopens input —
    # the never-stranded invariant that transition-before-send used to carry.
    msgs = await send_llm_text(
        deps.bot,
        deps.target.chat_id,
        body,
        reply_markup=keyboard,
        message_thread_id=deps.target.thread_id,
    )
    await append_dialog_msgs(deps.state, [m.message_id for m in msgs])
    await deps.state.set_state(BrainDialogSG.in_dialog)
    logger.info(
        "brain_dialog_turn",
        prompt=prompt,
        reply=final_text,
        is_confirm=is_confirm,
        **log_extra,
    )


async def confirm_turn(
    deps: BrainTurnDeps,
    *,
    tool_context: ToolContext,
    outcome_ok: Callable[[], Awaitable[bool]],  # C7 — DB-outcome seatbelt (seam 4)
    on_success: Callable[[], Awaitable[None]],  # adapter: collapse (seam 5) + toast
    log_extra: dict[str, Any],
) -> None:
    """✅: state → committing FIRST (handlers.md §33), send one `CONFIRMED`
    turn, then verify the DB outcome; absent → logger.error + banner + back to
    in_dialog. On a transport error `outcome_ok()` still runs FIRST — a tool
    may have committed before the stream died (design §4.1: no false banner
    after a real dispatch)."""
    await deps.state.set_state(BrainDialogSG.committing)
    try:
        await _confirm_turn_body(
            deps,
            tool_context=tool_context,
            outcome_ok=outcome_ok,
            on_success=on_success,
            log_extra=log_extra,
        )
    except Exception:
        # Mirror of _turn_task's guard: never leave the manager stuck in the
        # committing window in silence.
        logger.exception("brain_dialog_confirm_failed", **log_extra)
        if await deps.state.get_state() == BrainDialogSG.committing.state:
            await deps.state.set_state(BrainDialogSG.in_dialog)
        with contextlib.suppress(Exception):
            await _send_banner(deps, FlowPrompts.brain_could_not_process(), None)


async def _confirm_turn_body(
    deps: BrainTurnDeps,
    *,
    tool_context: ToolContext,
    outcome_ok: Callable[[], Awaitable[bool]],
    on_success: Callable[[], Awaitable[None]],
    log_extra: dict[str, Any],
) -> None:
    final_text, error_text = await run_once(
        deps.bot,
        deps.target.chat_id,
        deps.manager,
        "CONFIRMED",
        tool_context=tool_context,
        message_thread_id=deps.target.thread_id,
    )

    # C7: the DB outcome is the truth — ToolSignals/reply text never are.
    if await outcome_ok():
        logger.info(
            "brain_dialog_confirmed",
            reply=final_text,
            had_transport_error=bool(error_text),
            **log_extra,
        )
        try:
            await on_success()
        except Exception:
            # The outcome IS committed — the generic failure banner would read
            # as "the send failed" and invite a DUPLICATING retry (a passport
            # re-✅ has no idempotency seatbelt). Tell the truth and end the
            # dialog instead (silent-failure review: no false banner after a
            # real dispatch holds for render failures too, not just transport).
            logger.exception("brain_dialog_success_render_failed", **log_extra)
            with contextlib.suppress(Exception):
                await deps.bot.send_message(
                    chat_id=deps.target.chat_id,
                    text=FlowPrompts.brain_saved_screen_stale(),
                    message_thread_id=deps.target.thread_id,
                )
            await deps.state.clear()
            return
        logger.info("brain_dialog_completed", **log_extra)
        return

    if error_text:
        classified = ClaudeBannerTemplates.classify_error(error_text)
        log_claude_error(
            classified,
            "brain_dialog_claude_error",
            error=error_text,
            **log_extra,
        )
        banner = classified.banner_or(FlowPrompts.brain_could_not_process())
        category: ErrorCategory | None = classified.category
    else:
        logger.error("brain_dialog_outcome_missing", reply=final_text, **log_extra)
        banner = FlowPrompts.brain_could_not_process()
        category = None

    await deps.state.set_state(BrainDialogSG.in_dialog)
    await _send_banner(deps, banner, category)
