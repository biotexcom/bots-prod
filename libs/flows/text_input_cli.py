"""CLI-based text normalization flow — interactive Claude session.

Manager writes → Claude normalizes + streams → manager confirms/corrects → save.
"""

from __future__ import annotations

import asyncio
import contextlib
import random
import re
import time
from dataclasses import dataclass

import structlog
from aiogram import Bot
from aiogram.exceptions import TelegramBadRequest, TelegramNotFound, TelegramRetryAfter
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import CallbackQuery, InlineKeyboardMarkup, Message

from libs.flows.text_input_llm import FlowStepAction, FlowStepCb
from libs.i18n import current_lang
from libs.services.claude_process_manager import ClaudeProcessManager
from libs.services.claude_streaming import (
    fire_and_forget_stream,
    stream_to_draft,
    waiting_animation,
)
from libs.telegram.colored_button import styled_button
from libs.telegram.llm_message import send_llm_text
from libs.templates.claude_streaming import ClaudeStreamingTemplates
from libs.templates.flows import FlowPrompts

logger = structlog.get_logger(__name__)

_CONFIRM_RE = re.compile(
    r"\s*\**\s*"
    r"(Подтверждаешь\?|Tasdiqlaysizmi\?|Добавил к лечению\.\s*Подтверждаешь\?)"
    r"\s*\**\s*$"
)


def strip_confirm_line(text: str) -> str:
    """Safety net: the normalizer prompt no longer appends a confirmation line,
    but if the model slips, drop a trailing «Подтверждаешь?» / «Tasdiqlaysizmi?» /
    «Добавил к лечению. Подтверждаешь?» (the inverse of FlowPrompts.confirm_question;
    keep _CONFIRM_RE in lockstep if that wording changes)."""
    return _CONFIRM_RE.sub("", text).rstrip()


def _translate_prompt(lang: str, text: str) -> str:
    """Translate the manager's note into the OTHER language: a UZ manager types
    Uzbek → translate to Russian; everyone else types Russian → translate to Uzbek
    Latin. (`lang` is the manager's UI language from `current_lang()`.)"""
    target = "RUSSIAN" if lang == "uz" else "UZBEK LATIN"
    return f"TRANSLATE TO {target}. Output ONLY the translation:\n{text}"


class NormalizerLockSG(StatesGroup):
    waiting_translation = State()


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
        ui_lang=current_lang(),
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
    else:
        # First input of this flow → kill any stale warm process so the new
        # normalization starts from a clean session (no context bleed between
        # contacts, design §3.2.1). send() inside the task auto-starts fresh.
        await process_manager.stop(tid, reason="fresh_start")
        if existing_text:
            prompt = (
                f"ДЕЙСТВИЕ: дополнение лечения\n"
                f"ТЕКУЩЕЕ ЛЕЧЕНИЕ: {existing_text}\n"
                f"НОВЫЙ ВВОД: {raw_text}"
            )
        else:
            prompt = f"КОНТЕКСТ: {event_context}\nВВОД: {raw_text}"

    # Normalizer must emit in the manager's UI language, NOT the typed language
    # (design 2026-06-04). ONE wrap covers ALL four prompt-build branches above —
    # dead-process correction, warm-process correction (`prompt = raw_text`),
    # treatment supplement, plain first input — so no branch can miss it. The
    # TRANSLATE turn in handle_confirm_callback is deliberately NOT wrapped (it
    # states its own target).
    prompt = f"OUTPUT-LANGUAGE: {current_lang()}\n{prompt}"

    current_state = await state.get_state()
    assert current_state is not None
    # Bug 8: while the model is streaming, sit in waiting_normalizing (busy) —
    # NOT waiting_llm_review. The streaming draft carries no reply_markup, so no
    # confirm/edit/cancel handler can fire; stray text gets «дождитесь ответа».
    # On success/error we transition to waiting_llm_review (the confirm card).
    busy_state = current_state.replace("waiting_input", "waiting_normalizing")
    await state.set_state(busy_state)
    await state.update_data(
        cli_msg_ids=cli_msg_ids,
        original_text=raw_text,
        event_context=event_context,
        correction_count=correction_count,
        cli_start_time=data.get("cli_start_time") or time.time(),
    )

    fire_and_forget_stream(
        _normalization_task(
            tid,
            bot,
            process_manager,
            state,
            prompt=prompt,
            entity_id=entity_id,
            cli_msg_ids=cli_msg_ids,
        ),
        name=f"normalizer-{tid}",
    )


async def _normalization_task(
    tid: int,
    bot: Bot,
    process_manager: ClaudeProcessManager,
    state: FSMContext,
    *,
    prompt: str,
    entity_id: int,
    cli_msg_ids: list[int],
) -> None:
    final_text, error_text = await stream_to_draft(bot, tid, process_manager, prompt)

    current = await state.get_state()
    if current is None or "waiting_normalizing" not in current:
        return

    if error_text or not final_text:
        # Classify → route by severity (design §5): serious → logger.error
        # (→ Telegram error topic); transient → logger.warning (banner only).
        classified = ClaudeStreamingTemplates.classify_error(error_text or "")
        log = logger.error if classified.severity == "serious" else logger.warning
        log(
            "normalizer_claude_error",
            tid=tid,
            error=error_text or "empty_response",
            category=classified.category,
            severity=classified.severity,
        )
        # Kill the failed process so the next attempt starts from a clean session.
        process_manager.stop_background(tid, reason="error")
        cancel_btn = styled_button(
            FlowPrompts.flow_cancel_label(),
            FlowStepCb(step=FlowStepAction.CANCEL).pack(),
            style="primary",
        )
        # Bug 8 (+ C1): leave the busy window BEFORE sending the banner so a
        # transient Telegram send failure can never strand the manager in
        # waiting_normalizing (a hard content block with no buttons). The banner
        # carries a Cancel button; waiting_llm_review's card content-rule
        # («используйте кнопки меню») and the flow's CANCEL handler then apply.
        review_state = current.replace("waiting_normalizing", "waiting_llm_review")
        await state.set_state(review_state)
        err_msg = await bot.send_message(
            chat_id=tid,
            text=classified.text,
            reply_markup=InlineKeyboardMarkup(
                inline_keyboard=[[cancel_btn]],
            ),
        )
        # Fix :194 — APPEND the banner id (keep the manager's original input ids)
        # so a later Cancel removes the input too (design §3.4).
        cli_msg_ids.append(err_msg.message_id)
        await state.update_data(cli_msg_ids=cli_msg_ids)
        return

    is_clarification = final_text.lstrip().startswith("❓")
    # display_text = what the manager sees. Non-clarification: `normalized` is the
    # pure stored DATA (confirm line stripped); the clarification «❓…» is stored
    # verbatim (it is a question, not a normalized note).
    normalized = final_text if is_clarification else strip_confirm_line(final_text)
    cancel_btn = styled_button(
        FlowPrompts.flow_cancel_label(),
        FlowStepCb(step=FlowStepAction.CANCEL).pack(),
        style="primary",
    )

    if is_clarification:
        reply_markup = InlineKeyboardMarkup(
            inline_keyboard=[[cancel_btn]],
        )
        display_text = final_text  # a question — show as-is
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
        display_text = f"{normalized}\n\n{FlowPrompts.confirm_question()}"

    # Bug 8 (+ C1): leave the busy window BEFORE sending the card. A
    # clarification «❓…» returns to waiting_input (the manager answers); a
    # normalized result goes to waiting_llm_review (the ✅/✏️/◀ confirm card).
    # Transitioning first guarantees a transient Telegram send failure can never
    # strand the manager in waiting_normalizing (a hard content block with no
    # buttons) — they fall back to the soft review/input state instead.
    target = "waiting_input" if is_clarification else "waiting_llm_review"
    await state.set_state(current.replace("waiting_normalizing", target))

    final_msgs = await send_llm_text(bot, tid, display_text, reply_markup=reply_markup)
    cli_msg_ids.extend(msg.message_id for msg in final_msgs)

    logger.info(
        "normalizer_claude_response",
        tid=tid,
        contact_id=entity_id,
        response_text=final_text,
        is_clarification=is_clarification,
    )

    await state.update_data(
        cli_msg_ids=cli_msg_ids,
        last_normalized_text=normalized,
    )


async def handle_edit_callback(
    cb: CallbackQuery,
    state: FSMContext,
) -> None:
    assert cb.message is not None
    with contextlib.suppress(TelegramBadRequest):
        await cb.message.edit_reply_markup(reply_markup=None)  # type: ignore[union-attr]
    current = await state.get_state()
    if current is None or "waiting_llm_review" not in current:
        return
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
        await cb.message.edit_reply_markup(reply_markup=None)  # type: ignore[union-attr]

    data = await state.get_data()
    entity_id = int(data.get("contact_id", 0))
    cli_msg_ids: list[int] = list(data.get("cli_msg_ids", []))
    last_text = str(data.get("last_normalized_text", ""))
    start_time = float(data.get("cli_start_time", time.time()))
    correction_count = int(data.get("correction_count", 0))

    lang = current_lang()
    final_ru = "" if lang == "uz" else last_text
    final_uz = last_text if lang == "uz" else ""
    await state.set_state(NormalizerLockSG.waiting_translation)

    draft_id = random.randint(1, 2**31 - 1)
    translate_wait = asyncio.create_task(
        waiting_animation(bot, tid, draft_id),
    )
    translate_prompt = _translate_prompt(lang, last_text)
    translated = ""
    translate_error_text: str | None = None
    try:
        async for event in process_manager.send(tid, translate_prompt):
            if event.kind == "text":
                translated = event.text
            elif event.kind == "end":
                translated = event.text or translated
                break
            elif event.kind == "error":
                translate_error_text = event.text
                break
    finally:
        translate_wait.cancel()
        # Blank the translation waiting-animation draft immediately so its last
        # visible frame ("Настраиваю ответ.") does not linger until the draft's
        # server-side TTL (~10s) under the freshly re-rendered card. Writing the
        # zero-width frame to the SAME draft_id is what hides it — mirrors
        # stream_to_draft's finally. A plain send_message would only create an
        # unrelated bubble and leave the draft visible.
        with contextlib.suppress(TelegramBadRequest, TelegramRetryAfter):
            await bot.send_message_draft(chat_id=tid, draft_id=draft_id, text="​")

    if translate_error_text is not None or not translated:
        # Empty translation (process crash / blank output) is a #6 crash → serious
        # → error topic, exactly like the normalization branch's `not final_text`
        # guard (design §5 row #6). Without this, a blank translated field (Russian
        # for a UZ manager, Uzbek for a RU manager) would be saved to a clinical
        # record silently. `classify_error("")` → unknown.
        classified = ClaudeStreamingTemplates.classify_error(translate_error_text or "")
        log = logger.error if classified.severity == "serious" else logger.warning
        log(
            "normalizer_translation_error",
            tid=tid,
            contact_id=entity_id,
            error=translate_error_text or "empty_translation",
            category=classified.category,
            severity=classified.severity,
        )
        process_manager.stop_background(tid, reason="error")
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
            text=classified.text,
            reply_markup=InlineKeyboardMarkup(
                inline_keyboard=[[cancel_btn]],
            ),
        )
        # Overwrite is correct here — old messages were already deleted above
        # (unlike the first-input error path, which appends; design §3.4).
        await state.update_data(cli_msg_ids=[err_msg.message_id])
        return None

    if lang == "uz":
        final_ru = translated
    else:
        final_uz = translated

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

    # Kill ONLY now — both full_ru (normalization) and full_uz (translation) are
    # produced and captured in the returned context; the remaining steps
    # (calendar + DB write) use no LLM (design §3.2.2).
    process_manager.stop_background(tid, reason="confirm")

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


async def delete_cli_messages(
    bot: Bot,
    chat_id: int,
    cli_msg_ids: list[int],
) -> None:
    if cli_msg_ids:
        try:
            await bot.delete_messages(chat_id, cli_msg_ids)
        except (TelegramBadRequest, TelegramNotFound):
            logger.debug(
                "delete_cli_messages_failed",
                chat_id=chat_id,
                count=len(cli_msg_ids),
            )
