"""Main card renderer -- text + keyboard per mode + fire-and-forget."""

from __future__ import annotations

import asyncio

import structlog
from aiogram import Bot
from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup, WebAppInfo

from libs.telegram.edit_message import edit_message
from potential.features.potential_pipeline.callbacks import CardAction, PotCard
from potential.features.potential_pipeline.render.formatting import (
    format_card_header,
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

_SEPARATOR = "━━━━━━━━━━━━━━━━━━━━"


def build_main_card_text(card: PotentialCardData) -> str:
    header = format_card_header(card.contact, card.phones)
    body = _build_mode_body(card)
    return f"{header}\n\n{_SEPARATOR}\n\n{body}"


def _final_reason(final: object) -> str:
    """Pick the bilingual reason from a FinalState, defaulting to ''."""
    if final is None:
        return ""
    from libs.i18n import _lang_var

    lang = _lang_var.get()
    if lang == "uz":
        return getattr(final, "reason_uz", None) or ""
    return getattr(final, "reason_ru", None) or ""


def _build_mode_body(card: PotentialCardData) -> str:
    if card.mode == CardMode.IN_PROGRAM and card.final is not None:
        return MainCardTemplates.mode_in_program_banner(
            at_iso=card.final.at.isoformat(),
        )
    if card.mode == CardMode.REJECTED:
        at = card.final.at.isoformat() if card.final else ""
        reason = _final_reason(card.final)
        return MainCardTemplates.mode_rejected_banner(at_iso=at, reason=reason)
    if card.mode == CardMode.NOT_JOINED:
        at = card.final.at.isoformat() if card.final else ""
        reason = _final_reason(card.final)
        return MainCardTemplates.mode_not_joined_banner(at_iso=at, reason=reason)
    if card.mode == CardMode.OTHER_ACTIVE:
        # S6 Phase 10: track C active hides A/B per other-flow.md "Главная
        # карточка когда 'Другое' активно". Show only the C line.
        from libs.i18n import _lang_var

        track_c = card.track_c
        lang = _lang_var.get()
        description = track_c.description_uz if lang == "uz" else track_c.description_ru
        end_date_iso = (
            track_c.end_date.isoformat() if track_c.end_date is not None else ""
        )
        return MainCardTemplates.mode_other_active_banner(
            description=description or "",
            end_date_iso=end_date_iso,
            overdue_days=track_c.overdue_days,
        )
    # NORMAL: render Track A + Track B lines.
    return "\n".join(
        [build_track_a_line(card.track_a), build_track_b_line(card.track_b)],
    )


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


def build_main_card_keyboard(
    card: PotentialCardData,
    *,
    webapp_url: str = "",
) -> InlineKeyboardMarkup:
    edit_btn = _edit_button(card.contact.id, webapp_url)
    rows: list[list[InlineKeyboardButton]]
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
) -> None:
    text = build_main_card_text(card)
    kb = build_main_card_keyboard(card, webapp_url=webapp_url)
    await edit_message(
        bot,
        chat_id=telegram_id,
        message_id=msg_id,
        text=text,
        reply_markup=kb,
        parse_mode=None,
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
) -> None:
    task = asyncio.create_task(
        render_main_card(
            bot,
            telegram_id,
            card,
            msg_id=msg_id,
            webapp_url=webapp_url,
        ),
        name=f"pot-card-render-{telegram_id}-{card.contact.id}",
    )
    _pending_card_renders.add(task)
    task.add_done_callback(_on_card_render_done)


async def drain_pending_card_renders() -> None:
    if _pending_card_renders:
        await asyncio.gather(*_pending_card_renders, return_exceptions=True)
