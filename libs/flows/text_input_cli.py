"""CLI-based text normalization flow — interactive Claude session.

Manager writes → Claude normalizes + streams → manager confirms/corrects → save.
"""

from __future__ import annotations

import contextlib
import time
from dataclasses import dataclass

import structlog
from aiogram import Bot
from aiogram.exceptions import TelegramBadRequest, TelegramNotFound
from aiogram.fsm.context import FSMContext
from aiogram.types import Message

from libs.services.claude_process_manager import ClaudeProcessManager
from libs.templates.waiting_phrases import get_random_phrase

logger = structlog.get_logger(__name__)

_CONFIRM_WORDS: frozenset[str] = frozenset(
    {"да", "подтверждаю", "подходит", "ок", "ok", "ha", "yes"}
)

_TG_ERRORS = (TelegramBadRequest, TelegramNotFound)


def is_confirmation(text: str) -> bool:
    return text.strip().lower() in _CONFIRM_WORDS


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

    logger.info(
        "normalizer_input_received",
        tid=tid,
        contact_id=entity_id,
        event_context=event_context,
        raw_text=raw_text,
    )

    cli_msg_ids: list[int] = [msg.message_id]

    draft_msg = await bot.send_message(tid, f"✍️ {get_random_phrase()}")
    cli_msg_ids.append(draft_msg.message_id)

    if existing_text:
        prompt = (
            f"ДЕЙСТВИЕ: дополнение лечения\n"
            f"ТЕКУЩЕЕ ЛЕЧЕНИЕ: {existing_text}\n"
            f"НОВЫЙ ВВОД: {raw_text}"
        )
    else:
        prompt = raw_text

    final_text = ""

    async for event in process_manager.send(tid, prompt):
        if event.kind == "text":
            final_text = event.text
            with contextlib.suppress(*_TG_ERRORS):
                await bot.edit_message_text(
                    text=final_text,
                    chat_id=tid,
                    message_id=draft_msg.message_id,
                )
        elif event.kind == "end":
            final_text = event.text or final_text
            break
        elif event.kind == "error":
            logger.warning("normalizer_claude_error", tid=tid, error=event.text)
            with contextlib.suppress(*_TG_ERRORS):
                await bot.delete_message(tid, draft_msg.message_id)
            cli_msg_ids.remove(draft_msg.message_id)
            return

    if not final_text:
        with contextlib.suppress(*_TG_ERRORS):
            await bot.delete_message(tid, draft_msg.message_id)
        cli_msg_ids.remove(draft_msg.message_id)
        return

    with contextlib.suppress(*_TG_ERRORS):
        await bot.edit_message_text(
            text=final_text,
            chat_id=tid,
            message_id=draft_msg.message_id,
            parse_mode="HTML",
        )

    is_clarification = "<b>" not in final_text
    logger.info(
        "normalizer_claude_response",
        tid=tid,
        contact_id=entity_id,
        response_text=final_text,
        is_clarification=is_clarification,
    )

    current_state = await state.get_state()
    assert current_state is not None
    review_state = current_state.replace("waiting_input", "waiting_llm_review")
    await state.set_state(review_state)
    await state.update_data(
        cli_msg_ids=cli_msg_ids,
        last_normalized_text=final_text,
        original_text=raw_text,
        event_context=event_context,
        correction_count=0,
        cli_start_time=time.time(),
    )


async def handle_llm_review(
    msg: Message,
    state: FSMContext,
    bot: Bot,
    process_manager: ClaudeProcessManager,
) -> CliSaveContext | None:
    assert msg.from_user is not None
    tid = msg.from_user.id
    text = msg.text or ""
    data = await state.get_data()
    entity_id = int(data.get("contact_id", 0))
    cli_msg_ids: list[int] = list(data.get("cli_msg_ids", []))
    correction_count = int(data.get("correction_count", 0))
    start_time = float(data.get("cli_start_time", time.time()))

    cli_msg_ids.append(msg.message_id)

    if is_confirmation(text):
        last_text = str(data.get("last_normalized_text", ""))
        final_ru = _strip_confirmation_prompt(last_text)

        translate_prompt = f"Переведи на узбекский (Latin): {final_ru}"
        final_uz = ""
        async for event in process_manager.send(tid, translate_prompt):
            if event.kind == "text":
                final_uz = event.text
            elif event.kind == "end":
                final_uz = event.text or final_uz
                break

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

        return CliSaveContext(
            telegram_id=tid,
            entity_id=entity_id,
            entry_msg_id=int(data.get("entry_msg_id", 0)),
            full_ru=final_ru,
            full_uz=final_uz,
            cli_msg_ids=cli_msg_ids,
            correction_count=correction_count,
            duration_sec=round(duration, 1),
        )

    correction_count += 1
    logger.info(
        "normalizer_correction",
        tid=tid,
        contact_id=entity_id,
        correction_text=text,
    )

    draft_msg = await bot.send_message(tid, f"✍️ {get_random_phrase()}")
    cli_msg_ids.append(draft_msg.message_id)

    if not process_manager.is_alive(tid):
        last_text = str(data.get("last_normalized_text", ""))
        prompt = f"Предыдущий текст: {_strip_confirmation_prompt(last_text)}. Менеджер просит: {text}"
    else:
        prompt = text

    final_text = ""
    async for event in process_manager.send(tid, prompt):
        if event.kind == "text":
            final_text = event.text
            with contextlib.suppress(*_TG_ERRORS):
                await bot.edit_message_text(
                    text=final_text,
                    chat_id=tid,
                    message_id=draft_msg.message_id,
                )
        elif event.kind == "end":
            final_text = event.text or final_text
            break
        elif event.kind == "error":
            logger.warning("normalizer_correction_error", tid=tid, error=event.text)
            break

    if final_text:
        with contextlib.suppress(*_TG_ERRORS):
            await bot.edit_message_text(
                text=final_text,
                chat_id=tid,
                message_id=draft_msg.message_id,
                parse_mode="HTML",
            )

        is_clarification = "<b>" not in final_text
        logger.info(
            "normalizer_claude_response",
            tid=tid,
            contact_id=entity_id,
            response_text=final_text,
            is_clarification=is_clarification,
        )

    await state.update_data(
        cli_msg_ids=cli_msg_ids,
        last_normalized_text=final_text or data.get("last_normalized_text", ""),
        correction_count=correction_count,
    )
    return None


def _strip_confirmation_prompt(text: str) -> str:
    lines = text.strip().split("\n")
    while lines and lines[-1].strip().startswith("<b>") and lines[-1].strip().endswith("</b>"):
        lines.pop()
    while lines and not lines[-1].strip():
        lines.pop()
    return "\n".join(lines).strip()
