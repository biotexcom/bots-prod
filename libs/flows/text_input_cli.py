"""CLI-based text normalization flow — interactive Claude session.

Manager writes → Claude normalizes + streams → manager confirms/corrects → save.
"""

from __future__ import annotations

import asyncio
import contextlib
import random
import time
from dataclasses import dataclass

import structlog
from aiogram import Bot
from aiogram.exceptions import TelegramBadRequest, TelegramRetryAfter
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import CallbackQuery, InlineKeyboardMarkup, Message

from libs.flows.text_input_llm import FlowStepAction, FlowStepCb
from libs.services.claude_process_manager import ClaudeProcessManager
from libs.telegram.colored_button import styled_button
from libs.templates.claude_streaming import ClaudeStreamingTemplates
from libs.templates.flows import FlowPrompts
from libs.templates.waiting_phrases import get_random_phrase

logger = structlog.get_logger(__name__)


class NormalizerLockSG(StatesGroup):
    waiting_translation = State()


_DRAFT_INTERVAL: float = 0.25
_DRAFT_MIN_CHARS: int = 10


@dataclass(frozen=True, slots=True)
class CliSaveContext:
    telegram_id: int
    entity_id: int
    entry_msg_id: int
    full_ru: str
    full_uz: str
    cli_msg_ids: list[int]
    correction_count: int
    duration_sec: float


async def _waiting_animation(bot: Bot, chat_id: int, draft_id: int) -> None:
    dots = [".", "..", "..."]
    while True:
        phrase = get_random_phrase()
        for dot in dots:
            with contextlib.suppress(TelegramBadRequest, TelegramRetryAfter):
                await bot.send_message_draft(
                    chat_id=chat_id,
                    draft_id=draft_id,
                    text=f"{phrase}{dot}",
                )
            await asyncio.sleep(0.5)


async def _stream_to_draft(
    bot: Bot,
    tid: int,
    draft_id: int,
    process_manager: ClaudeProcessManager,
    prompt: str,
    waiting_task: asyncio.Task[None],
) -> tuple[str, str | None]:
    """Stream Claude response via send_message_draft. Returns (final_text, error)."""
    accumulated = ""
    last_draft_len = 0
    last_draft_time = 0.0
    animation_stopped = False
    loop = asyncio.get_event_loop()
    error_text: str | None = None

    async for event in process_manager.send(tid, prompt):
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
            draft_text = (
                f"{ClaudeStreamingTemplates.thinking_prefix()}{event.text}"
            )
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
                chat_id=tid,
                draft_id=draft_id,
                text=draft_text,
            )
        except TelegramBadRequest:
            pass
        except TelegramRetryAfter as e:
            await asyncio.sleep(e.retry_after)

        last_draft_time = now
        last_draft_len = len(draft_text)

    if not animation_stopped:
        waiting_task.cancel()

    return accumulated, error_text


async def start_cli_normalization(
    msg: Message,
    state: FSMContext,
    bot: Bot,
    process_manager: ClaudeProcessManager,
    *,
    event_context: str,
    existing_text: str | None = None,
) -> None:
    assert msg.from_user is not None
    tid = msg.from_user.id
    raw_text = msg.text or ""
    data = await state.get_data()
    entity_id = int(data.get("contact_id", 0))

    last_normalized = str(data.get("last_normalized_text", ""))
    correction_count = int(data.get("correction_count", 0))

    logger.info(
        "normalizer_input_received",
        tid=tid,
        contact_id=entity_id,
        event_context=event_context,
        raw_text=raw_text,
        is_correction=bool(last_normalized),
    )

    cli_msg_ids: list[int] = list(data.get("cli_msg_ids", []))
    cli_msg_ids.append(msg.message_id)

    entry_msg_id = int(data.get("entry_msg_id", 0))
    if entry_msg_id:
        with contextlib.suppress(TelegramBadRequest):
            await bot.edit_message_reply_markup(
                chat_id=tid,
                message_id=entry_msg_id,
                reply_markup=None,
            )
    for mid in cli_msg_ids[:-1]:
        with contextlib.suppress(TelegramBadRequest):
            await bot.edit_message_reply_markup(
                chat_id=tid,
                message_id=mid,
                reply_markup=None,
            )

    draft_id = random.randint(1, 2**31 - 1)
    waiting_task = asyncio.create_task(
        _waiting_animation(bot, tid, draft_id),
    )

    if last_normalized:
        correction_count += 1
        if not process_manager.is_alive(tid):
            prompt = (
                f"КОНТЕКСТ: {event_context}\n"
                f"Предыдущий текст: {last_normalized}.\n"
                f"Менеджер просит: {raw_text}"
            )
        else:
            prompt = raw_text
    elif existing_text:
        prompt = (
            f"ДЕЙСТВИЕ: дополнение лечения\n"
            f"ТЕКУЩЕЕ ЛЕЧЕНИЕ: {existing_text}\n"
            f"НОВЫЙ ВВОД: {raw_text}"
        )
    else:
        prompt = f"КОНТЕКСТ: {event_context}\nВВОД: {raw_text}"

    final_text, error_text = await _stream_to_draft(
        bot,
        tid,
        draft_id,
        process_manager,
        prompt,
        waiting_task,
    )

    if error_text or not final_text:
        logger.warning(
            "normalizer_claude_error",
            tid=tid,
            error=error_text or "empty_response",
        )
        with contextlib.suppress(TelegramBadRequest):
            await bot.delete_message(tid, msg.message_id)
        cancel_btn = styled_button(
            FlowPrompts.flow_cancel_label(),
            FlowStepCb(step=FlowStepAction.CANCEL).pack(),
            style="primary",
        )
        err_msg = await bot.send_message(
            chat_id=tid,
            text=ClaudeStreamingTemplates.classify_error(error_text or ""),
            reply_markup=InlineKeyboardMarkup(
                inline_keyboard=[[cancel_btn]],
            ),
        )
        await state.update_data(cli_msg_ids=[err_msg.message_id])
        return

    is_clarification = final_text.lstrip().startswith("❓")
    cancel_btn = styled_button(
        FlowPrompts.flow_cancel_label(),
        FlowStepCb(step=FlowStepAction.CANCEL).pack(),
        style="primary",
    )

    if is_clarification:
        reply_markup = InlineKeyboardMarkup(
            inline_keyboard=[[cancel_btn]],
        )
    else:
        confirm_btn = styled_button(
            FlowPrompts.confirm_label(),
            FlowStepCb(step=FlowStepAction.CONFIRM).pack(),
            style="primary",
        )
        edit_btn = styled_button(
            FlowPrompts.edit_label(),
            FlowStepCb(step=FlowStepAction.EDIT).pack(),
            style="primary",
        )
        reply_markup = InlineKeyboardMarkup(
            inline_keyboard=[[confirm_btn, edit_btn], [cancel_btn]],
        )

    final_msg = await bot.send_message(
        chat_id=tid,
        text=final_text,
        parse_mode="HTML",
        reply_markup=reply_markup,
    )
    cli_msg_ids.append(final_msg.message_id)

    logger.info(
        "normalizer_claude_response",
        tid=tid,
        contact_id=entity_id,
        response_text=final_text,
        is_clarification=is_clarification,
    )

    if not is_clarification:
        current_state = await state.get_state()
        assert current_state is not None
        review_state = current_state.replace("waiting_input", "waiting_llm_review")
        await state.set_state(review_state)

    await state.update_data(
        cli_msg_ids=cli_msg_ids,
        last_normalized_text=final_text,
        original_text=raw_text,
        event_context=event_context,
        correction_count=correction_count,
        cli_start_time=data.get("cli_start_time") or time.time(),
    )


async def handle_edit_callback(
    cb: CallbackQuery,
    state: FSMContext,
) -> None:
    assert cb.message is not None
    await cb.message.edit_reply_markup(reply_markup=None)
    current = await state.get_state()
    assert current is not None
    input_state = current.replace("waiting_llm_review", "waiting_input")
    await state.set_state(input_state)


async def handle_confirm_callback(
    cb: CallbackQuery,
    state: FSMContext,
    bot: Bot,
    process_manager: ClaudeProcessManager,
) -> CliSaveContext | None:
    assert cb.from_user is not None
    assert cb.message is not None
    tid = cb.from_user.id

    with contextlib.suppress(TelegramBadRequest):
        await cb.message.edit_reply_markup(reply_markup=None)

    data = await state.get_data()
    entity_id = int(data.get("contact_id", 0))
    cli_msg_ids: list[int] = list(data.get("cli_msg_ids", []))
    last_text = str(data.get("last_normalized_text", ""))
    start_time = float(data.get("cli_start_time", time.time()))
    correction_count = int(data.get("correction_count", 0))

    final_ru = last_text
    await state.set_state(NormalizerLockSG.waiting_translation)

    draft_id = random.randint(1, 2**31 - 1)
    translate_wait = asyncio.create_task(
        _waiting_animation(bot, tid, draft_id),
    )
    translate_prompt = (
        "TRANSLATE TO UZBEK LATIN. Output ONLY the translation:\n"
        + final_ru
    )
    final_uz = ""
    translate_error = False
    try:
        async for event in process_manager.send(tid, translate_prompt):
            if event.kind == "text":
                final_uz = event.text
            elif event.kind == "end":
                final_uz = event.text or final_uz
                break
            elif event.kind == "error":
                logger.warning(
                    "normalizer_translation_error",
                    tid=tid,
                    contact_id=entity_id,
                    error=event.text,
                )
                translate_error = True
                break
    finally:
        translate_wait.cancel()
        with contextlib.suppress(TelegramBadRequest):
            await bot.send_message_draft(chat_id=tid, draft_id=draft_id, text="​")

    if translate_error:
        with contextlib.suppress(TelegramBadRequest):
            if cli_msg_ids:
                await bot.delete_messages(tid, cli_msg_ids)
        cancel_btn = styled_button(
            FlowPrompts.flow_cancel_label(),
            FlowStepCb(step=FlowStepAction.CANCEL).pack(),
            style="primary",
        )
        err_msg = await bot.send_message(
            chat_id=tid,
            text=ClaudeStreamingTemplates.classify_error(""),
            reply_markup=InlineKeyboardMarkup(
                inline_keyboard=[[cancel_btn]],
            ),
        )
        await state.update_data(cli_msg_ids=[err_msg.message_id])
        return None

    duration = time.time() - start_time
    logger.info(
        "normalizer_confirmed",
        tid=tid,
        contact_id=entity_id,
        final_ru=final_ru,
        final_uz=final_uz,
        correction_count=correction_count,
        duration_sec=round(duration, 1),
    )

    await state.update_data(cli_msg_ids=cli_msg_ids)

    entry_msg_id = int(data.get("entry_msg_id", 0))
    return CliSaveContext(
        telegram_id=tid,
        entity_id=entity_id,
        entry_msg_id=entry_msg_id,
        full_ru=final_ru,
        full_uz=final_uz,
        cli_msg_ids=cli_msg_ids,
        correction_count=correction_count,
        duration_sec=round(duration, 1),
    )


