"""Main card renderer -- text + keyboard per mode + fire-and-forget."""

from __future__ import annotations

import asyncio
import html as _html
from typing import Literal

import structlog
from aiogram import Bot
from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup, WebAppInfo

from libs.i18n import _lang_var
from libs.telegram.edit_message import edit_message
from potential.features.potential_pipeline.callbacks import (
    CardAction,
    CardDrillDown,
    DrillAction,
    PotCard,
)
from potential.features.potential_pipeline.render.formatting import (
    format_card_header,
)
from potential.features.potential_pipeline.render.full_text_block import (
    format_full_text_block,
)
from potential.features.potential_pipeline.render.track_a_line import (
    build_track_a_line,
)
from potential.features.potential_pipeline.render.track_b_line import (
    build_track_b_line,
)
from potential.features.potential_pipeline.templates.main_card import (
    MainCardTemplates,
)
from potential.models.card_data import PotentialCardData
from potential.models.enums import CardMode

logger = structlog.get_logger(__name__)


def build_main_card_text(card: PotentialCardData, *, error_banner: str = "") -> str:
    """Phase S12 §1 — header + per-track <blockquote expandable> bodies (S13 §3.2).

    Mode banners (REJECTED / NOT_JOINED / OTHER_ACTIVE) gain the same
    `<blockquote expandable>` accordion when the source event has `full_*`.
    Phase S13 §8: `error_banner` is a non-empty leading-`\\n\\n` string when
    the LLM call failed; rendered after the body for category-scoped UX.
    """
    header = format_card_header(card.contact, card.phones)
    body = _build_mode_body(card)
    return f"{header}\n\n{body}{error_banner}"


def _final_reason(final: object) -> str:
    """Pick the bilingual reason from a FinalState, defaulting to ''."""
    if final is None:
        return ""
    lang = _lang_var.get()
    if lang == "uz":
        return getattr(final, "reason_uz", None) or ""
    return getattr(final, "reason_ru", None) or ""


def _final_full(final: object) -> tuple[str, str]:
    """Pick `(full_ru, full_uz)` from a FinalState; default ('', '')."""
    if final is None:
        return "", ""
    return getattr(final, "full_ru", "") or "", getattr(final, "full_uz", "") or ""


def _build_mode_body(card: PotentialCardData) -> str:
    """Phase S13 §3 — track-line + `<blockquote expandable>{full_*}</blockquote>`.

    Replaces the S12 per-track `<blockquote>{line}</blockquote>` wrap with the
    plain track-line followed by the expandable accordion. Mode banners
    (REJECTED / NOT_JOINED / OTHER_ACTIVE) gain the same accordion when the
    source event has `full_*`.
    HTML-escape happens at the embedding boundary on every untrusted string.
    """
    if card.mode == CardMode.IN_PROGRAM and card.final is not None:
        return MainCardTemplates.mode_in_program_banner(
            at_iso=card.final.at.isoformat(),
        )
    if card.mode == CardMode.REJECTED:
        at = card.final.at.isoformat() if card.final else ""
        reason = _html.escape(_final_reason(card.final))
        full_ru, full_uz = _final_full(card.final)
        banner = MainCardTemplates.mode_rejected_banner(at_iso=at, reason=reason)
        block = format_full_text_block(full_ru=full_ru, full_uz=full_uz)
        return f"{banner}\n{block}" if block else banner
    if card.mode == CardMode.NOT_JOINED:
        at = card.final.at.isoformat() if card.final else ""
        reason = _html.escape(_final_reason(card.final))
        full_ru, full_uz = _final_full(card.final)
        banner = MainCardTemplates.mode_not_joined_banner(at_iso=at, reason=reason)
        block = format_full_text_block(full_ru=full_ru, full_uz=full_uz)
        return f"{banner}\n{block}" if block else banner
    if card.mode == CardMode.OTHER_ACTIVE:
        # S6 Phase 10: track C active hides A/B per other-flow.md.
        track_c = card.track_c
        lang = _lang_var.get()
        description = track_c.description_uz if lang == "uz" else track_c.description_ru
        end_date_iso = (
            track_c.end_date.isoformat() if track_c.end_date is not None else ""
        )
        banner = MainCardTemplates.mode_other_active_banner(
            description=_html.escape(description or ""),
            end_date_iso=end_date_iso,
            overdue_days=track_c.overdue_days,
        )
        block = format_full_text_block(
            full_ru=track_c.full_ru,
            full_uz=track_c.full_uz,
        )
        return f"{banner}\n{block}" if block else banner
    # NORMAL: track-line followed by expandable block when full_* present.
    # S14 §7.6 — Track A line builder produces HTML-safe output (its own
    # `<b>` tags + escaped trainee data); do NOT double-escape here.
    parts: list[str] = []
    line_a = build_track_a_line(card.track_a)
    if line_a:
        parts.append(line_a)
    block_a = format_full_text_block(
        full_ru=card.track_a.full_ru,
        full_uz=card.track_a.full_uz,
    )
    if block_a:
        parts.append(block_a)
    # S14 §7.6 — Track B line builder produces HTML-safe output (own `<b>`
    # tags + escaped trainee data); do NOT double-escape here. EMPTY → "".
    line_b = build_track_b_line(card.track_b)
    if line_b:
        parts.append(line_b)
    block_b = format_full_text_block(
        full_ru=card.track_b.full_ru,
        full_uz=card.track_b.full_uz,
    )
    if block_b:
        parts.append(block_b)
    return "\n".join(parts)


def _btn(text: str, action: CardAction) -> InlineKeyboardButton:
    return InlineKeyboardButton(
        text=text,
        callback_data=PotCard(action=action).pack(),
    )


def _history_btn(card: PotentialCardData) -> InlineKeyboardButton:
    """[📜 История] button — coloured red (style="danger") when history is empty.

    Per `docs/potential/main-card.md` §"Кнопки главной карточки": empty
    history -> button red; click -> popup_history_empty (handled inline in
    handle_pot_card_action via real handle_pot_history_open which checks
    is_history_visible and pops the toast).
    """
    from libs.telegram.colored_button import ButtonStyle, styled_button
    from potential.services.history_view import is_history_visible

    style: ButtonStyle = "primary" if is_history_visible(card.events) else "danger"
    return styled_button(
        text=MainCardTemplates.btn_history(),
        callback_data=PotCard(action=CardAction.HISTORY).pack(),
        style=style,
    )


def _edit_button(
    contact_id: int,
    webapp_url: str,
) -> InlineKeyboardButton | None:
    """Return the ✏️ Изменить WebApp button, or None when webapp_url is unset.

    Mirrors call_bot's `render_card.build_card_keyboard` `if flags.show_edit
    and webapp_url:` pattern.
    """
    if not webapp_url:
        return None
    return InlineKeyboardButton(
        text=MainCardTemplates.btn_edit(),
        web_app=WebAppInfo(url=f"{webapp_url}/?contact_id={contact_id}"),
    )


def _row(*buttons: InlineKeyboardButton | None) -> list[InlineKeyboardButton]:
    """Drop None buttons so the keyboard stays valid when webapp_url is unset."""
    return [b for b in buttons if b is not None]


def _drill_btn(action: DrillAction, label: str) -> InlineKeyboardButton:
    return InlineKeyboardButton(
        text=label,
        callback_data=CardDrillDown(action=action).pack(),
    )


def build_main_card_keyboard(
    card: PotentialCardData,
    *,
    webapp_url: str = "",
    drill: Literal["main", "drill"] = "main",
) -> InlineKeyboardMarkup:
    """Phase S12 T17 — `drill="drill"` swaps in the 4-track keyboard.

    When `drill="drill"` and the card mode allows track interaction
    (NORMAL / OTHER_ACTIVE), the 4 track buttons + back button are returned
    instead of the regular keyboard. The card text stays unchanged — the
    handler only edits `reply_markup` (PM-S12-8 + PM-S12-15).
    """
    edit_btn = _edit_button(card.contact.id, webapp_url)
    rows: list[list[InlineKeyboardButton]]
    if drill == "drill" and card.mode in (CardMode.NORMAL, CardMode.OTHER_ACTIVE):
        rows = [
            _row(
                _btn(MainCardTemplates.btn_period(), CardAction.PERIOD),
                _btn(MainCardTemplates.btn_analyses(), CardAction.ANALYSES),
            ),
            _row(
                _btn(MainCardTemplates.btn_other(), CardAction.OTHER),
                _btn(MainCardTemplates.btn_final(), CardAction.FINAL),
            ),
            _row(
                _drill_btn(DrillAction.CLOSE, MainCardTemplates.btn_drill_back()),
            ),
        ]
        rows = [r for r in rows if r]
        return InlineKeyboardMarkup(inline_keyboard=rows)

    if card.mode == CardMode.IN_PROGRAM:
        rows = [
            _row(edit_btn, _history_btn(card)),
            _row(_btn(MainCardTemplates.btn_back_to_list(), CardAction.BACK_TO_LIST)),
        ]
    elif card.mode == CardMode.REJECTED:
        rows = [
            _row(edit_btn, _btn(MainCardTemplates.btn_archive(), CardAction.ARCHIVE)),
            _row(_history_btn(card)),
            _row(_btn(MainCardTemplates.btn_back_to_list(), CardAction.BACK_TO_LIST)),
        ]
    elif card.mode == CardMode.NOT_JOINED:
        rows = [
            _row(
                edit_btn,
                _btn(
                    MainCardTemplates.btn_return_to_queue(),
                    CardAction.RETURN_TO_QUEUE,
                ),
            ),
            _row(_history_btn(card)),
            _row(_btn(MainCardTemplates.btn_back_to_list(), CardAction.BACK_TO_LIST)),
        ]
    else:
        # NORMAL and OTHER_ACTIVE share the 8-button layout + BACK_TO_LIST row.
        rows = [
            _row(
                _btn(MainCardTemplates.btn_period(), CardAction.PERIOD),
                _btn(MainCardTemplates.btn_analyses(), CardAction.ANALYSES),
            ),
            _row(
                _btn(MainCardTemplates.btn_other(), CardAction.OTHER),
                _btn(MainCardTemplates.btn_final(), CardAction.FINAL),
            ),
            _row(
                _history_btn(card),
                edit_btn,
            ),
            _row(
                _btn(
                    MainCardTemplates.btn_return_to_queue(),
                    CardAction.RETURN_TO_QUEUE,
                ),
                _btn(MainCardTemplates.btn_archive(), CardAction.ARCHIVE),
            ),
            _row(
                _btn(MainCardTemplates.btn_back_to_list(), CardAction.BACK_TO_LIST),
            ),
        ]
    # Drop any fully-empty rows (webapp_url unset could leave a solitary empty row).
    rows = [r for r in rows if r]
    return InlineKeyboardMarkup(inline_keyboard=rows)


async def render_main_card(
    bot: Bot,
    telegram_id: int,
    card: PotentialCardData,
    *,
    msg_id: int,
    webapp_url: str = "",
    error_banner: str = "",
) -> None:
    """Phase S12 §1 — render with `parse_mode=HTML` for `<blockquote>` support.

    Phase S13 §8: `error_banner` appended after the body for the LLM-failure
    surface; default empty string preserves the happy-path render.
    """
    text = build_main_card_text(card, error_banner=error_banner)
    kb = build_main_card_keyboard(card, webapp_url=webapp_url)
    await edit_message(
        bot,
        chat_id=telegram_id,
        message_id=msg_id,
        text=text,
        reply_markup=kb,
        parse_mode="HTML",
    )


_pending_card_renders: set[asyncio.Task[None]] = set()


def _on_card_render_done(task: asyncio.Task[None]) -> None:
    _pending_card_renders.discard(task)
    if not task.cancelled() and task.exception() is not None:
        logger.error(
            "background_card_render_failed",
            task_name=task.get_name(),
            exc_info=task.exception(),
        )


def fire_and_forget_card_render(
    bot: Bot,
    telegram_id: int,
    card: PotentialCardData,
    *,
    msg_id: int,
    webapp_url: str = "",
    error_banner: str = "",
) -> None:
    task = asyncio.create_task(
        render_main_card(
            bot,
            telegram_id,
            card,
            msg_id=msg_id,
            webapp_url=webapp_url,
            error_banner=error_banner,
        ),
        name=f"pot-card-render-{telegram_id}-{card.contact.id}",
    )
    _pending_card_renders.add(task)
    task.add_done_callback(_on_card_render_done)


async def drain_pending_card_renders() -> None:
    if _pending_card_renders:
        await asyncio.gather(*_pending_card_renders, return_exceptions=True)
