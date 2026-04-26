"""History sub-card render — chronological events + per-trainee session separators.

Phase S7. PM-S7-4: text capped at ~3500 chars (under Telegram's 4096 limit).
When over budget, oldest sessions are trimmed first; truncation hint inserted.
PM-S7-6: at most one `← ты` marker (last session containing current_telegram_id).
"""

from __future__ import annotations

import asyncio
from html import escape
from typing import Final, Literal

import structlog
from aiogram import Bot
from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup

from libs.i18n import _lang_var
from libs.telegram.edit_message import edit_message
from potential.features.potential_pipeline.callbacks import CardAction, PotCard
from potential.features.potential_pipeline.templates.history import (
    HistoryTemplates,
)
from potential.models.card_data import PotentialCardData
from potential.models.history import HistorySession
from potential.services.history_view import (
    build_session_segments,
    format_event_line,
)

logger = structlog.get_logger(__name__)

_TEXT_BUDGET: Final[int] = 3500
_DD_MM_YYYY = "%d.%m.%Y"


def _now_label() -> str:
    """Bilingual 'now' label for an open session (no end_at)."""
    from libs.i18n import _t

    return _t(ru="сейчас", uz="hozir")


def _render_session(
    sess: HistorySession,
    *,
    name: str,
    you: bool,
    lang: Literal["ru", "uz"],
) -> list[str]:
    """Returns list of lines for one session: separator + events."""
    end_label = sess.end_at.strftime(_DD_MM_YYYY) if sess.end_at else _now_label()
    lines: list[str] = [
        HistoryTemplates.session_separator(
            name=name,
            start=sess.start_at.strftime(_DD_MM_YYYY),
            end=end_label,
            you=you,
        ),
        "",
    ]
    for ev in sess.events:
        lines.append(format_event_line(ev, lang=lang))
    return lines


def _build_text_from_segments(
    sessions: list[HistorySession],
    *,
    you_idx: int | None,
    trainee_names: dict[int, str],
    contact_name: str,
    lang: Literal["ru", "uz"],
) -> tuple[str, int]:
    """Build full history text. Returns (text, length)."""
    blocks: list[str] = [HistoryTemplates.title(), "", contact_name, ""]
    for idx, sess in enumerate(sessions):
        you = idx == you_idx
        name = trainee_names.get(
            sess.trainee_telegram_id,
            f"#{sess.trainee_telegram_id}",
        )
        blocks.extend(_render_session(sess, name=name, you=you, lang=lang))
        blocks.append("")
    text = "\n".join(blocks)
    return text, len(text)


def build_history_text(
    card: PotentialCardData,
    *,
    current_telegram_id: int,
    trainee_names: dict[int, str],
) -> str:
    """Render full bilingual history text with per-trainee session separators.

    PM-S7-4: oldest sessions trimmed first when budget exceeded; the trimmed
    block is replaced with `truncated_older_hint(hidden=...)`.
    PM-S7-6: at most one `← ты` marker (LAST session containing current_tid).
    """
    lang_raw = _lang_var.get()
    lang: Literal["ru", "uz"] = "uz" if lang_raw == "uz" else "ru"
    sessions = build_session_segments(
        list(card.events),
        current_telegram_id=current_telegram_id,
    )

    # Find LAST session matching current_telegram_id (PM-S7-6).
    you_idx: int | None = None
    for idx, s in enumerate(sessions):
        if s.trainee_telegram_id == current_telegram_id:
            you_idx = idx

    # parse_mode=HTML — escape user-controlled contact name to prevent
    # editMessageText "can't parse entities" failures.
    contact_name = escape(card.contact.name or "")
    text, length = _build_text_from_segments(
        sessions,
        you_idx=you_idx,
        trainee_names=trainee_names,
        contact_name=contact_name,
        lang=lang,
    )
    if length <= _TEXT_BUDGET:
        return text

    # PM-S7-4: trim oldest sessions until we fit. Recompute you_idx as we
    # remove from the front so the marker stays attached to the right session.
    hidden = 0
    while sessions and length > _TEXT_BUDGET:
        removed = sessions.pop(0)
        hidden += len(removed.events)
        if you_idx is not None:
            you_idx = max(0, you_idx - 1) if you_idx > 0 else None

        prelude: list[str] = [
            HistoryTemplates.title(),
            "",
            contact_name,
            "",
            HistoryTemplates.truncated_older_hint(hidden=hidden),
            "",
        ]
        for idx, sess in enumerate(sessions):
            you = idx == you_idx
            name = trainee_names.get(
                sess.trainee_telegram_id,
                f"#{sess.trainee_telegram_id}",
            )
            prelude.extend(_render_session(sess, name=name, you=you, lang=lang))
            prelude.append("")
        text = "\n".join(prelude)
        length = len(text)

    return text


def build_history_keyboard(*, contact_id: int) -> InlineKeyboardMarkup:
    """Single [◀ Назад] button — returns to main card via HISTORY_BACK action.

    contact_id is encoded in the parent card.py dispatcher's contact-id
    resolution (via RedisTraineeSession.current_contact_id), not in this
    callback; HISTORY_BACK is a PotCard action with no extra fields.
    """
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(
                    text=HistoryTemplates.btn_back(),
                    callback_data=PotCard(action=CardAction.HISTORY_BACK).pack(),
                ),
            ],
        ],
    )


_pending_renders: set[asyncio.Task[None]] = set()


def _on_render_done(task: asyncio.Task[None]) -> None:
    _pending_renders.discard(task)
    if task.cancelled():
        return
    if (exc := task.exception()) is not None:
        logger.error("history_render_failed", exc_info=exc)


async def render_history(
    *,
    bot: Bot,
    chat_id: int,
    message_id: int,
    card: PotentialCardData,
    current_telegram_id: int,
    trainee_names: dict[int, str],
    contact_id: int,
) -> None:
    text = build_history_text(
        card,
        current_telegram_id=current_telegram_id,
        trainee_names=trainee_names,
    )
    kb = build_history_keyboard(contact_id=contact_id)
    await edit_message(
        bot,
        chat_id=chat_id,
        message_id=message_id,
        text=text,
        reply_markup=kb,
    )


def fire_and_forget_history_render(
    *,
    bot: Bot,
    chat_id: int,
    message_id: int,
    card: PotentialCardData,
    current_telegram_id: int,
    trainee_names: dict[int, str],
) -> None:
    """Per .claude/rules/async.md #1: track in module set + add_done_callback."""
    task = asyncio.create_task(
        render_history(
            bot=bot,
            chat_id=chat_id,
            message_id=message_id,
            card=card,
            current_telegram_id=current_telegram_id,
            trainee_names=trainee_names,
            contact_id=card.contact.id,
        ),
        name=f"pot-history-render-{chat_id}-{message_id}",
    )
    _pending_renders.add(task)
    task.add_done_callback(_on_render_done)


async def drain_pending_history_renders() -> None:
    if _pending_renders:
        await asyncio.gather(*_pending_renders, return_exceptions=True)
