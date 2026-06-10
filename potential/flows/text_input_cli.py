"""CLI-based text normalization flow — process-per-question Claude.

Manager writes → a fresh Claude process normalizes behind a placeholder +
waiting animation → ONE final message → manager confirms/corrects → save.
Continuity across corrections comes from the FSM-stored chronology fed into
each fresh prompt, not from a long-lived process.
"""

from __future__ import annotations

import contextlib
import re
import time
from dataclasses import dataclass

import structlog
from aiogram import Bot
from aiogram.exceptions import TelegramBadRequest, TelegramNotFound
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import CallbackQuery, InlineKeyboardMarkup, Message

from libs.common.trim import trim_oldest
from libs.flows.text_input_llm import FlowStepAction, FlowStepCb
from libs.i18n import current_lang
from libs.services.claude_process_manager import ClaudeProcessManager
from libs.services.claude_runner import (
    fire_and_forget_stream,
    leave_claude_surface,
    run_once,
)
from libs.telegram.colored_button import styled_button
from libs.telegram.llm_message import send_llm_text
from libs.templates.claude_banners import ClaudeBannerTemplates, log_claude_error
from libs.templates.flows import FlowPrompts
from potential.flows.normalizer_templates import NormalizerBannerTemplates

logger = structlog.get_logger(__name__)

# Soft cap on the correction chronology fed into each fresh prompt (design §2.2):
# drop whole OLDEST steps once over either bound so the fed history stays coherent.
_MAX_HISTORY_STEPS = 8
_MAX_HISTORY_CHARS = 3500

_CONFIRM_RE = re.compile(
    r"\s*\**\s*"
    r"(Подтверждаешь\?|Tasdiqlaysizmi\?|Добавил к лечению\.\s*Подтверждаешь\?)"
    r"\s*\**\s*$"
)


def _trim_history(history: list[dict[str, str]]) -> list[dict[str, str]]:
    """Drop the oldest WHOLE (in, out) steps until under both soft caps; never
    half a step (design §12.15) and never below one step."""
    return trim_oldest(
        history,
        max_items=_MAX_HISTORY_STEPS,
        max_chars=_MAX_HISTORY_CHARS,
        chars_of=lambda h: len(h["in"]) + len(h["out"]),
    )


def _build_normalizer_prompt(
    *,
    event_context: str,
    existing_text: str | None,
    raw_text: str,
    history: list[dict[str, str]],
    last_normalized: str,
) -> str:
    """First input → plain context / treatment-supplement body. Every later
    correction → the full chronology PLUS a «ТЕКУЩИЙ ТЕКСТ (правим его)» anchor
    (design §2.2/§8): the model edits THIS text, never resurrecting an old draft
    into a clinical record."""
    if not history:
        if existing_text:
            return (
                f"ДЕЙСТВИЕ: дополнение лечения\n"
                f"ТЕКУЩЕЕ ЛЕЧЕНИЕ: {existing_text}\n"
                f"НОВЫЙ ВВОД: {raw_text}"
            )
        return f"КОНТЕКСТ: {event_context}\nВВОД: {raw_text}"
    chrono = "\n".join(f"Менеджер: {h['in']}\nИтог: {h['out']}" for h in history)
    return (
        f"КОНТЕКСТ: {event_context}\n"
        f"ИСТОРИЯ ПРАВОК:\n{chrono}\n"
        f"Менеджер просит: {raw_text}\n"
        f"ТЕКУЩИЙ ТЕКСТ (правим его): {last_normalized}"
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
    history: list[dict[str, str]] = _trim_history(
        list(data.get("normalizer_history", []))
    )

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

    if not history:
        # Entry catch-all (design §4.1): a FRESH normalization starts clean even
        # if a previous one ended abnormally (crash / /start / un-intercepted
        # exit) — cancel any stray runner, reap an orphan process, reset history.
        await leave_claude_surface(
            tid,
            (process_manager,),
            after=lambda: state.update_data(
                normalizer_history=[], last_normalized_text="", correction_count=0
            ),
        )

    if last_normalized:
        correction_count += 1
    # Process-per-question: a correction needs no kill (the previous process
    # already exited) — it rebuilds the full chronology + a current-text anchor
    # into a fresh prompt (design §2.2).
    body = _build_normalizer_prompt(
        event_context=event_context,
        existing_text=existing_text,
        raw_text=raw_text,
        history=history,
        last_normalized=last_normalized,
    )

    # Normalizer must emit in the manager's UI language, NOT the typed language
    # (design 2026-06-04). ONE wrap covers every prompt-build branch so no branch
    # can miss it. The TRANSLATE turn in handle_confirm_callback is deliberately
    # NOT wrapped (it states its own target).
    prompt = f"OUTPUT-LANGUAGE: {current_lang()}\n{body}"

    current_state = await state.get_state()
    assert current_state is not None
    # Bug 8: while the model is answering, sit in waiting_normalizing (busy) —
    # NOT waiting_llm_review. run_once's transient placeholder carries no
    # reply_markup, so no confirm/edit/cancel handler can fire; stray text gets
    # «дождитесь ответа». On success/error we transition to waiting_llm_review
    # (the confirm card).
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
            raw_text=raw_text,
            history=history,
        ),
        tid=tid,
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
    raw_text: str,
    history: list[dict[str, str]],
) -> None:
    # Last-resort guard (logging.md §5 — no silent bot failure): run_once
    # converts known failures into error_text, but an unexpected raise inside
    # the body (Telegram send, Redis, a bug) would otherwise leave the manager
    # stuck in waiting_normalizing — a hard content block with no buttons —
    # in dead silence. Log once, leave the busy window, show the generic banner.
    try:
        await _normalization_task_body(
            tid,
            bot,
            process_manager,
            state,
            prompt=prompt,
            entity_id=entity_id,
            cli_msg_ids=cli_msg_ids,
            raw_text=raw_text,
            history=history,
        )
    except Exception:
        logger.exception("normalizer_task_failed", tid=tid, contact_id=entity_id)
        current = await state.get_state()
        if current is not None and "waiting_normalizing" in current:
            await state.set_state(
                current.replace("waiting_normalizing", "waiting_llm_review")
            )
        cancel_btn = styled_button(
            FlowPrompts.flow_cancel_label(),
            FlowStepCb(step=FlowStepAction.CANCEL).pack(),
            style="primary",
        )
        err_msg = await bot.send_message(
            chat_id=tid,
            text=NormalizerBannerTemplates.could_not_process(),
            reply_markup=InlineKeyboardMarkup(inline_keyboard=[[cancel_btn]]),
        )
        cli_msg_ids.append(err_msg.message_id)
        await state.update_data(cli_msg_ids=cli_msg_ids)


async def _normalization_task_body(
    tid: int,
    bot: Bot,
    process_manager: ClaudeProcessManager,
    state: FSMContext,
    *,
    prompt: str,
    entity_id: int,
    cli_msg_ids: list[int],
    raw_text: str,
    history: list[dict[str, str]],
) -> None:
    final_text, error_text = await run_once(bot, tid, process_manager, prompt)

    current = await state.get_state()
    if current is None or "waiting_normalizing" not in current:
        # The manager left the flow mid-answer (/start, cancel race): the
        # computed answer is deliberately discarded — log it so the behavioural
        # trail has no unexplained hole.
        logger.info("normalizer_answer_discarded_stale_state", tid=tid, state=current)
        return

    if error_text or not final_text:
        # Classify → route by severity (design §5): serious → logger.error
        # (→ Telegram error topic); transient → logger.warning (banner only).
        # The generic catch-all (#6 unknown) shows the surface banner with «Отмена»;
        # specific infra categories keep their shared банер. (Process-per-question
        # already reaped the process in run_once's finally — no explicit kill here.)
        classified = ClaudeBannerTemplates.classify_error(error_text or "")
        log_claude_error(
            classified,
            "normalizer_claude_error",
            tid=tid,
            error=error_text or "empty_response",
        )
        banner = classified.banner_or(NormalizerBannerTemplates.could_not_process())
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
            text=banner,
            reply_markup=InlineKeyboardMarkup(
                inline_keyboard=[[cancel_btn]],
            ),
        )
        # APPEND the banner id, don't overwrite — keep the manager's original
        # input ids so a later Cancel deletes them too.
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

    # Append this (input, output) step to the correction chronology fed into the
    # next fresh prompt; trim to the soft cap (design §2.2).
    new_history = _trim_history([*history, {"in": raw_text, "out": normalized}])
    await state.update_data(
        cli_msg_ids=cli_msg_ids,
        last_normalized_text=normalized,
        normalizer_history=new_history,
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
    if not entity_id:
        # FSM data wiped mid-flow (handlers.md §35) — without this guard the
        # save would crash later on the contacts FK, deep inside the consumer.
        # Surface it as ONE loud, attributable event instead.
        logger.error("normalizer_confirm_missing_contact", tid=tid)
        return None
    cli_msg_ids: list[int] = list(data.get("cli_msg_ids", []))
    last_text = str(data.get("last_normalized_text", ""))
    start_time = float(data.get("cli_start_time", time.time()))
    correction_count = int(data.get("correction_count", 0))

    lang = current_lang()
    final_ru = "" if lang == "uz" else last_text
    final_uz = last_text if lang == "uz" else ""
    # Remember the flow's own state (its waiting_llm_review) so the error branch
    # can restore it: waiting_translation has NO cancel handler and a hard
    # content block — staying there on failure would strand the manager with a
    # dead Cancel button until /start.
    pre_confirm_state = await state.get_state()
    await state.set_state(NormalizerLockSG.waiting_translation)

    # The translate turn is its own fresh process behind the placeholder +
    # animation (run_once owns that transient message); it is deliberately NOT
    # OUTPUT-LANGUAGE-prefixed — `_translate_prompt` states its own target.
    translated, translate_error_text = await run_once(
        bot, tid, process_manager, _translate_prompt(lang, last_text)
    )

    if translate_error_text is not None or not translated:
        # Empty translation (process crash / blank output) is a #6 crash → serious
        # → error topic, exactly like the normalization branch's `not final_text`
        # guard (design §5 row #6). Without this, a blank translated field (Russian
        # for a UZ manager, Uzbek for a RU manager) would be saved to a clinical
        # record silently. `classify_error("")` → unknown.
        classified = ClaudeBannerTemplates.classify_error(translate_error_text or "")
        log_claude_error(
            classified,
            "normalizer_translation_error",
            tid=tid,
            contact_id=entity_id,
            error=translate_error_text or "empty_translation",
        )
        # Process-per-question already reaped the translate process in run_once's
        # finally — no explicit kill here.
        # Leave waiting_translation BEFORE sending the banner (the same
        # transition-before-send pattern as _normalization_task): the restored
        # flow state is the one whose CANCEL handler makes the banner's Cancel
        # button actually work.
        await state.set_state(pre_confirm_state)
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
        # (unlike the first-input error path, which appends).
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

    # Both full_ru (normalization) and full_uz (translation) are captured in the
    # returned context; the remaining steps (calendar + DB write) use no LLM.
    # Process-per-question already reaped both processes — no explicit kill.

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
