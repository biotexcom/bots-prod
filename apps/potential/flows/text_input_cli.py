"""CLI-based text normalization flow — process-per-question Claude.

Manager writes → a fresh Claude process normalizes behind a placeholder +
waiting animation → ONE final message → manager confirms/corrects → save.
Continuity across corrections is the SDK session's own memory (Redis
transcript + resume); the «ТЕКУЩИЙ ТЕКСТ» anchor remains as the
resume-fallback guard.
"""

from __future__ import annotations

import contextlib
import json
import re
import time
from dataclasses import dataclass
from typing import Any

import asyncpg
import structlog
from aiogram import Bot
from aiogram.exceptions import (
    TelegramBadRequest,
    TelegramForbiddenError,
    TelegramNotFound,
    TelegramRetryAfter,
)
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import (
    CallbackQuery,
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    Message,
)
from redis.exceptions import RedisError

from apps.potential.common.calendar_strip import calendar_strip
from apps.potential.flows.normalizer_templates import NormalizerBannerTemplates
from apps.potential.services.protocols import AdvisorContextSource
from libs.core.i18n import current_lang
from libs.flows.brain_markers import parse_reply_markers
from libs.flows.text_input_llm import FlowStepAction, FlowStepCb
from libs.llm.engine.claude_process_manager import ClaudeProcessManager
from libs.llm.engine.claude_runner import (
    fire_and_forget_stream,
    leave_claude_surface,
    run_once,
)
from libs.telegram.colored_button import styled_button
from libs.telegram.llm_message import send_llm_text
from libs.templates.claude_banners import (
    ClaudeBannerTemplates,
    ErrorCategory,
    log_claude_error,
)
from libs.templates.flows import FlowPrompts

logger = structlog.get_logger(__name__)

_CONFIRM_RE = re.compile(
    r"\s*\**\s*"
    r"(Подтверждаешь\?|Tasdiqlaysizmi\?|Добавил к лечению\.\s*Подтверждаешь\?)"
    r"\s*\**\s*$"
)


def _build_normalizer_prompt(
    *,
    action: str,
    advisor_block: str,
    existing_text: str | None,
    raw_text: str,
    last_normalized: str,
) -> str:
    """First input → ACTION / [CURRENT TREATMENT] / HISTORY+CURRENT STATE / INPUT
    (design §4.1, all labels English). Corrections → request + edit anchor ONLY
    (D11: the SDK session memory carries the chronology; the anchor stays as the
    one guard on the resume-failure fallback path)."""
    if last_normalized:
        return (
            f"MANAGER REQUEST: {raw_text}\nCURRENT TEXT (edit this): {last_normalized}"
        )
    lines = [f"ACTION: {action}"]
    if existing_text:
        lines.append(f"CURRENT TREATMENT: {existing_text}")
    if advisor_block:
        lines.append(advisor_block)
    lines.append(calendar_strip())
    lines.append(f"INPUT: {raw_text}")
    return "\n".join(lines)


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


# Categories where retry-in-place makes sense (design §2.4); fatal categories
# (credit_limit, auth) get Cancel only. `None` = unclassified crash → recoverable.
_FATAL_CATEGORIES: frozenset[ErrorCategory] = frozenset({"credit_limit", "auth"})


def _step_btn(action: FlowStepAction, label: str) -> InlineKeyboardButton:
    return styled_button(label, FlowStepCb(step=action).pack(), style="primary")


def _cancel_btn() -> InlineKeyboardButton:
    return _step_btn(FlowStepAction.CANCEL, FlowPrompts.flow_cancel_label())


def _banner_keyboard(category: ErrorCategory | None) -> InlineKeyboardMarkup:
    if category in _FATAL_CATEGORIES:
        return InlineKeyboardMarkup(inline_keyboard=[[_cancel_btn()]])
    # fix-5 T6b: ✏️ is gone — writing IS the correction here too.
    return InlineKeyboardMarkup(inline_keyboard=[[_cancel_btn()]])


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
    # fix-6 T5: the brain's materiality judgment for this reason. `None` = it
    # made none, and `extend_action_payload` keeps its legacy derivation.
    important: bool | None = None


@dataclass(frozen=True, slots=True)
class _NormalizerReply:
    """One model reply, split into what is stored, what the manager sees, and
    the brain's importance judgment (fix-6 T5)."""

    is_clarification: bool
    stored_text: str
    display_text: str
    important: bool | None


def _important_from_facts(facts_raw: str | None) -> bool | None:
    """Read `important` off the reply's `[[FACTS: …]]` json.

    A malformed marker degrades to `None` (the shipped legacy derivation) and
    logs — the flag is cosmetic, and a bad json must never cost the manager her
    note. The catch is narrow on purpose: json shape errors only.
    """
    if not facts_raw:
        return None
    try:
        value = json.loads(facts_raw).get("important")
    except (ValueError, TypeError, AttributeError):
        logger.warning("normalizer_important_facts_invalid", facts=facts_raw)
        return None
    return None if value is None else bool(value)


def _parse_normalizer_reply(final_text: str) -> _NormalizerReply:
    """Split the model's raw reply for storage, display and the flag.

    Precedence is FIXED and pinned by tests: the ❓ clarification detection
    reads the RAW reply first — the icon is this surface's machine protocol
    (`text_input_cli` keys the review flow off it) — and only the DISPLAY drops
    it (F2-37 п.5). Marker lines go through the ONE shared grammar
    (`parse_reply_markers`), never a second regex.
    """
    is_clarification = final_text.lstrip().startswith("❓")
    parsed = parse_reply_markers(final_text)
    body = parsed.body
    stored = body if is_clarification else strip_confirm_line(body)
    display = (
        body.lstrip().removeprefix("❓").lstrip() if is_clarification else stored
    )
    return _NormalizerReply(
        is_clarification=is_clarification,
        stored_text=stored,
        display_text=display,
        important=_important_from_facts(parsed.facts),
    )


async def start_cli_normalization(
    msg: Message,
    state: FSMContext,
    bot: Bot,
    process_manager: ClaudeProcessManager,
    *,
    event_context: str,
    advisor: AdvisorContextSource,
    existing_text: str | None = None,
) -> None:
    assert msg.from_user is not None
    tid = msg.from_user.id
    raw_text = msg.text or ""
    data = await state.get_data()
    entity_id = int(data.get("contact_id", 0))

    last_normalized = str(data.get("last_normalized_text", ""))
    correction_count = int(data.get("correction_count", 0))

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

    if not last_normalized:
        # Entry catch-all (design §4.1/§2.3): a FRESH normalization starts clean
        # even if a previous one ended abnormally (crash / /start / un-intercepted
        # exit) — cancel any stray runner, reap an orphan process, delete the
        # previous SDK session memory, reset the FSM scratch.
        await leave_claude_surface(
            tid,
            (process_manager,),
            operator_id=tid,  # CLI normalizer: dialog_key == initiator == tid
            after=lambda: state.update_data(
                last_normalized_text="", correction_count=0
            ),
        )

    if last_normalized:
        correction_count += 1

    advisor_block = ""
    if not last_normalized and entity_id:
        try:
            advisor_block = await advisor.build_advisor_context(
                contact_id=entity_id, telegram_id=tid
            )
        except* (asyncpg.PostgresError, asyncpg.InterfaceError):
            # Degrade, don't dead-end: the curator context is an enhancement —
            # a DB blip falls back to today's history-less normalization.
            # except* is REQUIRED: fetch_card runs its DB reads in a TaskGroup,
            # so asyncpg errors arrive wrapped in an ExceptionGroup which a
            # plain except never matches (error-handling.md §8); non-matching
            # group members (real bugs) still propagate.
            logger.exception("advisor_context_failed", tid=tid, contact_id=entity_id)

    # Process-per-question: a correction needs no kill (the previous process
    # already exited) — the SDK session memory carries the chronology; the
    # prompt adds only the request + the current-text anchor (design §2.1).
    body = _build_normalizer_prompt(
        action=event_context,
        advisor_block=advisor_block,
        existing_text=existing_text,
        raw_text=raw_text,
        last_normalized=last_normalized,
    )

    # Normalizer must emit in the manager's UI language, NOT the typed language
    # (design 2026-06-04). ONE wrap covers every prompt-build branch so no branch
    # can miss it. The TRANSLATE turn in handle_confirm_callback is deliberately
    # NOT wrapped (it states its own target).
    prompt = f"OUTPUT-LANGUAGE: {current_lang()}\n{body}"

    logger.info(
        "normalizer_input_received",
        tid=tid,
        contact_id=entity_id,
        event_context=event_context,
        raw_text=raw_text,
        is_correction=bool(last_normalized),
        ui_lang=current_lang(),
        # FULL prompt incl. the HISTORY block — untruncated (logging.md §2).
        prompt=prompt,
    )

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
        )
    except Exception:
        logger.exception("normalizer_task_failed", tid=tid, contact_id=entity_id)
        current = await state.get_state()
        if current is not None and "waiting_normalizing" in current:
            await state.set_state(
                current.replace("waiting_normalizing", "waiting_llm_review")
            )
        err_msg = await bot.send_message(
            chat_id=tid,
            text=NormalizerBannerTemplates.could_not_process(),
            reply_markup=_banner_keyboard(None),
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
        # Classify → log: EVERY category routes to logger.error → the Telegram
        # error topic (design §2.5; the transient/serious split is deleted).
        # The generic catch-all (#6 unknown) shows the surface banner;
        # specific infra categories keep their shared banner. (Process-per-question
        # already reaped the process — run_once's aclosing drives send()'s
        # finally — no explicit kill here.)
        classified = ClaudeBannerTemplates.classify_error(error_text or "")
        log_claude_error(
            classified,
            "normalizer_claude_error",
            tid=tid,
            error=error_text or "empty_response",
        )
        banner = classified.banner_or(NormalizerBannerTemplates.could_not_process())
        # Bug 8 (+ C1): leave the busy window BEFORE sending the banner so a
        # transient Telegram send failure can never strand the manager in
        # waiting_normalizing (a hard content block with no buttons). Every
        # category carries [◀ Отмена] only (fix-5 T6b) — the manager retries by
        # WRITING (the review state accepts text); session memory stays intact.
        review_state = current.replace("waiting_normalizing", "waiting_llm_review")
        await state.set_state(review_state)
        err_msg = await bot.send_message(
            chat_id=tid,
            text=banner,
            reply_markup=_banner_keyboard(classified.category),
        )
        # APPEND the banner id, don't overwrite — keep the manager's original
        # input ids so a later Cancel deletes them too.
        cli_msg_ids.append(err_msg.message_id)
        await state.update_data(cli_msg_ids=cli_msg_ids)
        return

    # fix-6 T5: ONE split for storage, display and the brain's importance flag.
    # `display_text` is what the manager sees — marker lines and the ❓ machine
    # icon are already gone; `normalized` is the pure stored DATA.
    reply = _parse_normalizer_reply(final_text)
    is_clarification = reply.is_clarification
    normalized = reply.stored_text

    if is_clarification:
        # fix-5 T6b: the ❓ screen carries [◀ Отмена] only — the manager answers
        # by WRITING (waiting_llm_review accepts text); the ❓ turn itself is in
        # session memory.
        reply_markup = _banner_keyboard(None)
        display_text = reply.display_text  # the icon is machine-only (F2-37 п.5)
    else:
        confirm_btn = _step_btn(FlowStepAction.CONFIRM, FlowPrompts.confirm_label())
        reply_markup = InlineKeyboardMarkup(
            # fix-5 T6b: ✅ + ◀ only — the manager corrects by writing.
            inline_keyboard=[[confirm_btn], [_cancel_btn()]],
        )
        display_text = f"{reply.display_text}\n\n{FlowPrompts.confirm_question()}"

    # Bug 8 (+ C1): leave the busy window BEFORE sending the card. BOTH a
    # clarification «❓…» and a normalized result land in waiting_llm_review
    # (typed text ACCEPTED — writing is the correction, fix-5 T6b). Transitioning
    # first guarantees a transient Telegram send failure can never strand the
    # manager in waiting_normalizing (a hard content block with no buttons).
    await state.set_state(current.replace("waiting_normalizing", "waiting_llm_review"))

    final_msgs = await send_llm_text(bot, tid, display_text, reply_markup=reply_markup)
    cli_msg_ids.extend(msg.message_id for msg in final_msgs)

    logger.info(
        "normalizer_claude_response",
        tid=tid,
        contact_id=entity_id,
        response_text=final_text,
        is_clarification=is_clarification,
    )
    if reply.important is not None:
        logger.info(
            "reason_importance_judged",
            tid=tid,
            contact_id=entity_id,
            important=reply.important,
        )

    await state.update_data(
        cli_msg_ids=cli_msg_ids,
        last_normalized_text=normalized,
        reason_important=reply.important,
    )


async def _send_session_expired_notice(bot: Bot, tid: int) -> None:
    """Session-expired notice for a dead flow screen — the manager pressed a
    button and must not be left in dead silence (logging.md §5's no-dead-end
    principle; the stale click itself is expected behaviour, hence INFO at the
    call sites, not ERROR). Lazy import: initializing ``templates.main_card``
    runs the feature package ``__init__``, which imports ``handlers``, which
    imports back into this module (cycle at import time)."""
    from apps.potential.features.potential_pipeline.templates.main_card import (
        MainCardTemplates,
    )

    await bot.send_message(chat_id=tid, text=MainCardTemplates.popup_session_expired())


async def handle_edit_callback(
    cb: CallbackQuery,
    state: FSMContext,
) -> None:
    assert cb.from_user is not None
    assert cb.bot is not None
    # Strip is best-effort via the bot-level call — a stale button's message
    # may arrive as InaccessibleMessage (no ``edit_reply_markup`` attribute);
    # only ``message_id`` is needed. Skipped when the message is absent; a
    # strip failure must never abort the stale-notice below.
    if cb.message is not None:
        with contextlib.suppress(
            TelegramBadRequest, TelegramNotFound, TelegramForbiddenError
        ):
            await cb.bot.edit_message_reply_markup(
                chat_id=cb.from_user.id,
                message_id=cb.message.message_id,
                reply_markup=None,
            )
    current = await state.get_state()
    if current is None or "waiting_llm_review" not in current:
        # Stale screen — the flow behind this button is dead (FSM TTL, /start
        # mid-dialog, restart). The strip above already removed the keyboard.
        logger.info(
            "normalizer_stale_flow_button",
            tid=cb.from_user.id,
            step="edit",
            fsm_state=current,
        )
        await _send_session_expired_notice(cb.bot, cb.from_user.id)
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

    data = await state.get_data()
    entity_id = int(data.get("contact_id", 0))
    if not entity_id:
        # FSM data wiped mid-flow (handlers-potential.md §35) — without this guard the
        # save would crash later on the contacts FK, deep inside the consumer.
        # ONE loud, attributable event + a reply (logging.md §5: the manager
        # pressed a button — silence here would be a dead screen). The card's
        # buttons stay (markup is stripped only after this guard), so a repeat
        # tap gets the same answer.
        logger.error("normalizer_confirm_missing_contact", tid=tid)
        await _send_session_expired_notice(bot, tid)
        return None

    with contextlib.suppress(TelegramBadRequest):
        await cb.message.edit_reply_markup(reply_markup=None)  # type: ignore[union-attr]

    cli_msg_ids: list[int] = list(data.get("cli_msg_ids", []))
    # Remember the flow's own state (its waiting_llm_review) so every failure
    # branch can restore it: waiting_translation has NO cancel handler and a
    # hard content block — staying there on failure would strand the manager
    # with a dead screen until /start.
    pre_confirm_state = await state.get_state()
    await state.set_state(NormalizerLockSG.waiting_translation)
    try:
        return await _confirm_callback_body(
            tid,
            bot,
            process_manager,
            state,
            data=data,
            entity_id=entity_id,
            cli_msg_ids=cli_msg_ids,
            pre_confirm_state=pre_confirm_state,
        )
    except Exception:
        # Last-resort guard (logging.md §5 — no silent bot failure): run_once
        # converts known failures into error_text, but anything that RAISES out
        # of the translate window (Telegram flood on the placeholder, Redis
        # blip in the engine) would otherwise leave the manager stranded in
        # waiting_translation in dead silence. Mirror of _normalization_task's
        # guard: log once, restore the flow state, show the recoverable banner.
        logger.exception("normalizer_confirm_failed", tid=tid, contact_id=entity_id)
        with contextlib.suppress(Exception):
            await state.set_state(pre_confirm_state)
        with contextlib.suppress(Exception):
            err_msg = await bot.send_message(
                chat_id=tid,
                text=NormalizerBannerTemplates.could_not_process(),
                reply_markup=_banner_keyboard(None),
            )
            await state.update_data(cli_msg_ids=[*cli_msg_ids, err_msg.message_id])
        return None


async def _confirm_callback_body(
    tid: int,
    bot: Bot,
    process_manager: ClaudeProcessManager,
    state: FSMContext,
    *,
    data: dict[str, Any],
    entity_id: int,
    cli_msg_ids: list[int],
    pre_confirm_state: str | None,
) -> CliSaveContext | None:
    last_text = str(data.get("last_normalized_text", ""))
    start_time = float(data.get("cli_start_time", time.time()))
    correction_count = int(data.get("correction_count", 0))

    lang = current_lang()
    final_ru = "" if lang == "uz" else last_text
    final_uz = last_text if lang == "uz" else ""

    # The translate turn is its own fresh process behind the placeholder +
    # animation (run_once owns that transient message); it is deliberately NOT
    # OUTPUT-LANGUAGE-prefixed — `_translate_prompt` states its own target —
    # and runs memory-less (design edge 7/12: a self-contained one-shot needs
    # no resume and must leave no garbage transcripts).
    translated, translate_error_text = await run_once(
        bot, tid, process_manager, _translate_prompt(lang, last_text), remember=False
    )

    if translate_error_text is not None or not translated:
        # Empty translation (process crash / blank output) routes like every
        # category to logger.error → error topic (design §2.5: the transient/
        # serious split is deleted), exactly like the normalization branch's
        # `not final_text` guard. Without this, a blank translated field
        # (Russian for a UZ manager, Uzbek for a RU manager) would be saved to
        # a clinical record silently. `classify_error("")` → unknown.
        classified = ClaudeBannerTemplates.classify_error(translate_error_text or "")
        log_claude_error(
            classified,
            "normalizer_translation_error",
            tid=tid,
            contact_id=entity_id,
            error=translate_error_text or "empty_translation",
        )
        # Process-per-question already reaped the translate process (run_once's
        # aclosing drives send()'s finally) — no explicit kill here.
        # Leave waiting_translation BEFORE sending the banner (the same
        # transition-before-send pattern as _normalization_task): the restored
        # flow state is the one whose CANCEL handler makes the banner's Cancel
        # button actually work.
        await state.set_state(pre_confirm_state)
        # RetryAfter is the LIKELY error under flood — exactly the conditions
        # that produce banners; it must not kill the recovery banner below.
        with contextlib.suppress(
            TelegramBadRequest, TelegramNotFound, TelegramRetryAfter
        ):
            if cli_msg_ids:
                await bot.delete_messages(tid, cli_msg_ids)
        # The restored pre_confirm_state is the flow's waiting_llm_review, which
        # accepts typed text (fix-5 T6b) — the manager recovers by writing; the
        # session memory survives for the retry. (Old messages' ✏️ buttons still
        # route via the parent on_edit handler — stale-click tolerance.) Unknown
        # crashes show the surface's own wording (banner_or, design §5 row #6).
        err_msg = await bot.send_message(
            chat_id=tid,
            text=classified.banner_or(NormalizerBannerTemplates.could_not_process()),
            reply_markup=_banner_keyboard(classified.category),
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
    # Claude's role ends HERE (design §2.3 confirm boundary): delete the session
    # memory (transcript + pointer) so the next note starts on a clean slate.
    # Housekeeping must never fail a CONFIRMED save: leftover keys expire by
    # TTL and the next entry catch-all clears them anyway.
    try:
        await process_manager.clear_memory(tid)
    except (ConnectionError, TimeoutError, RedisError):
        logger.exception("normalizer_confirm_memory_clear_failed", tid=tid)

    entry_msg_id = int(data.get("entry_msg_id", 0))
    important = data.get("reason_important")
    return CliSaveContext(
        telegram_id=tid,
        entity_id=entity_id,
        entry_msg_id=entry_msg_id,
        full_ru=final_ru,
        full_uz=final_uz,
        cli_msg_ids=cli_msg_ids,
        correction_count=correction_count,
        duration_sec=round(duration, 1),
        # fix-6 T5: the brain judged materiality on the normalization turn; the
        # flag rides the save context to the ONE payload builder.
        important=None if important is None else bool(important),
    )


async def delete_cli_messages(
    bot: Bot,
    chat_id: int,
    cli_msg_ids: list[int],
) -> None:
    if cli_msg_ids:
        try:
            await bot.delete_messages(chat_id, cli_msg_ids)
        except (TelegramBadRequest, TelegramNotFound, TelegramRetryAfter):
            # warning, not debug: prod runs at INFO — a failed cleanup leaves
            # stale LLM messages on screen and must be visible. RetryAfter is
            # caught so a flood blip can't crash the consumer's SAVE handler
            # mid-render over cosmetic cleanup.
            logger.warning(
                "delete_cli_messages_failed",
                chat_id=chat_id,
                count=len(cli_msg_ids),
            )
