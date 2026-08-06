"""Group single-confirm mechanics (F2-53): the ONE blue «Подтвердить» keyboard,
the confirm-with-files posting shapes (single file + caption + button; 2+ files
= album with the body under the LAST item and the button as its OWN trailing
message — Telegram drops reply_markup on albums, live ПРОБЫ 1-4/6/7), and the
button lift/restore pair the batch runners drive around every re-judged turn
(F2-53 §4: someone wrote after the button → it lifts; meaning unchanged → it
returns). Split out of `brain_dialog` (the 1000-line cap) — fix-2."""

from __future__ import annotations

from collections.abc import Awaitable, Callable
from typing import TYPE_CHECKING, Any

import structlog
from aiogram import Bot
from aiogram.exceptions import TelegramAPIError, TelegramBadRequest
from aiogram.types import (
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    ReplyParameters,
)

from libs.flows.observer_proposals import KEYBOARD_KINDS
from libs.flows.text_input_llm import FlowStepAction, FlowStepCb
from libs.flows.topic_turns import TurnOutcome
from libs.telegram.colored_button import styled_button
from libs.telegram.llm_message import send_llm_text
from libs.telegram.markdown_html import md_to_telegram_html
from libs.telegram.media_albums import FilePair, input_media_for, partition_for_albums
from libs.templates.flows import FlowPrompts

if TYPE_CHECKING:
    from aiogram.types import Message

    from libs.flows.observer_protocols import ProposalStateReader
    from libs.telegram.group_sender import GroupSender

logger = structlog.get_logger(__name__)

_CAPTION_MAX = 1024


def group_confirm_keyboard() -> InlineKeyboardMarkup:
    """The ONE blue «Подтвердить» (F2-53 §3) — no edit, no cancel; the press
    handlers keep filtering FlowStepCb.step == CONFIRM unchanged."""
    button: InlineKeyboardButton = styled_button(
        FlowPrompts.group_confirm_label(),
        FlowStepCb(step=FlowStepAction.CONFIRM).pack(),
        style="primary",
    )
    return InlineKeyboardMarkup(inline_keyboard=[[button]])


async def post_group_confirm(
    bot: Bot,
    sender: GroupSender | None,
    chat_id: int,
    thread_id: int | None,
    *,
    body_md: str,
    files: list[FilePair],
    keyboard: InlineKeyboardMarkup | None,
    reply_parameters: ReplyParameters | None = None,
) -> list[int]:
    """Post one group confirm in the owner's shapes; the keyboard carrier is
    ALWAYS the last returned id (pending_by_msg_id resolves by it)."""
    if not files:
        msgs = await send_llm_text(
            bot,
            chat_id,
            body_md,
            reply_markup=keyboard,
            message_thread_id=thread_id,
            sender=sender,
            reply_parameters=reply_parameters,
        )
        return [m.message_id for m in msgs]
    caption = md_to_telegram_html(body_md)
    if len(files) == 1 and len(caption) <= _CAPTION_MAX:
        msg = await _send_one_file(
            bot,
            sender,
            chat_id,
            thread_id,
            files[0],
            caption=caption,
            reply_markup=keyboard,
            reply_parameters=reply_parameters,
        )
        return [msg.message_id]
    ids: list[int] = []
    caption_fits = len(caption) <= _CAPTION_MAX
    parts = partition_for_albums(files)
    for pi, part in enumerate(parts):
        last_album = pi == len(parts) - 1
        if len(part) == 1:
            msg = await _send_one_file(
                bot,
                sender,
                chat_id,
                thread_id,
                part[0],
                caption=caption if (last_album and caption_fits) else None,
                reply_markup=None,
                reply_parameters=reply_parameters if pi == 0 else None,
            )
            ids.append(msg.message_id)
            continue
        media = [
            input_media_for(
                kind,
                fid,
                caption
                if (last_album and caption_fits and i == len(part) - 1)
                else None,
            )
            for i, (fid, kind) in enumerate(part)
        ]
        if sender is not None:
            assert thread_id is not None
            msgs = await sender.send_media_group(
                chat_id,
                media,
                message_thread_id=thread_id,
                reply_parameters=reply_parameters if pi == 0 else None,
            )
        else:
            msgs = await bot.send_media_group(
                chat_id=chat_id,
                media=media,
                message_thread_id=thread_id,
                reply_parameters=reply_parameters if pi == 0 else None,
            )
        ids.extend(m.message_id for m in msgs)
    carrier_md = FlowPrompts.confirm_question() if caption_fits else body_md
    msgs = await send_llm_text(
        bot,
        chat_id,
        carrier_md,
        reply_markup=keyboard,
        message_thread_id=thread_id,
        sender=sender,
    )
    ids.extend(m.message_id for m in msgs)
    return ids


async def _send_one_file(
    bot: Bot,
    sender: GroupSender | None,
    chat_id: int,
    thread_id: int | None,
    pair: FilePair,
    *,
    caption: str | None,
    reply_markup: InlineKeyboardMarkup | None,
    reply_parameters: ReplyParameters | None,
) -> Message:
    file_id, kind = pair
    parse_mode = "HTML" if caption is not None else None
    if sender is not None:
        assert thread_id is not None
        if kind == "photo":
            return await sender.send_photo(
                chat_id,
                file_id,
                message_thread_id=thread_id,
                caption=caption,
                parse_mode=parse_mode,
                reply_markup=reply_markup,
                reply_parameters=reply_parameters,
            )
        if kind == "video":
            return await sender.send_video(
                chat_id,
                file_id,
                message_thread_id=thread_id,
                caption=caption,
                parse_mode=parse_mode,
                reply_markup=reply_markup,
                reply_parameters=reply_parameters,
            )
        return await sender.send_document(
            chat_id,
            file_id,
            message_thread_id=thread_id,
            caption=caption,
            parse_mode=parse_mode,
            reply_markup=reply_markup,
            reply_parameters=reply_parameters,
        )
    common: dict[str, object] = {
        "chat_id": chat_id,
        "caption": caption,
        "parse_mode": parse_mode,
        "reply_markup": reply_markup,
        "reply_parameters": reply_parameters,
        "message_thread_id": thread_id,
    }
    if kind == "photo":
        return await bot.send_photo(photo=file_id, **common)  # type: ignore[arg-type]
    if kind == "video":
        return await bot.send_video(video=file_id, **common)  # type: ignore[arg-type]
    return await bot.send_document(document=file_id, **common)  # type: ignore[arg-type]


def reply_marker_params(
    reply_to_id: int | None,
    reply_targets: frozenset[int],
    log_extra: dict[str, Any],
    *,
    default_reply_to: int | None = None,
) -> ReplyParameters | None:
    """Which message this reply hangs under.

    F2-12: honor `[[REPLY:#id]]` ONLY for an id the topic's INPUT exposed — the
    authorized_by_message_id precedent; foreign/invented → ignore + WARN.

    Queue №9 (owner «почему реплай не делает — он должен»): anchoring is
    MECHANICS, so the SURFACE supplies `default_reply_to` — the subject this turn
    is about — and the marker becomes an OVERRIDE rather than the only channel.
    Order: a valid marker wins · an invalid marker still warns and then falls
    back (a fabricated id must not cost the anchor) · no marker → the default ·
    neither → None. `default_reply_to=None` is the default, so every DM surface
    that passes nothing behaves exactly as before."""
    if reply_to_id is not None and reply_to_id in reply_targets:
        return ReplyParameters(message_id=reply_to_id, allow_sending_without_reply=True)
    if reply_to_id is not None:
        logger.warning(
            "brain_dialog_reply_rejected", reply_to_id=reply_to_id, **log_extra
        )
    if default_reply_to is None:
        return None
    return ReplyParameters(
        message_id=default_reply_to, allow_sending_without_reply=True
    )


async def resolve_confirm_files(
    resolver: Callable[[str | None], Awaitable[list[FilePair]]] | None,
    facts: str | None,
    log_extra: dict[str, Any],
) -> list[FilePair]:
    """The confirm's subject files via the seam's resolver ([] = text-only
    confirm). A resolver failure never blocks the confirm — human-first."""
    if resolver is None:
        return []
    try:
        return await resolver(facts)
    except Exception:
        logger.exception("brain_dialog_confirm_files_failed", **log_extra)
        return []


async def lift_pending_confirm_keyboards(
    proposals: ProposalStateReader,
    sender: GroupSender,
    chat_id: int,
    thread_id: int | None,
) -> None:
    """F2-53 §4 first half: a new batch is being judged — lift every pending
    confirm's button (context may have changed). Covers tool-raised previews the
    handler-side dialog_msg_ids strip cannot see. Races are routine (DEBUG);
    only KEYBOARD_KINDS rows are touched — a CLARIFY question never carried a
    button, and restoring one onto it would create a pressable confirm that
    never existed (post-work fix 2026-07-25)."""
    for row in await proposals.pending_for_topic(chat_id, thread_id):
        if row.proposal_msg_id is None or row.kind not in KEYBOARD_KINDS:
            continue
        try:
            await sender.edit_message_reply_markup(chat_id, row.proposal_msg_id, None)
        except TelegramBadRequest as exc:
            logger.debug(
                "observer_confirm_lift_skipped",
                chat_id=chat_id,
                message_id=row.proposal_msg_id,
                error=str(exc),
            )
        except TelegramAPIError as exc:
            # Forbidden / server / network — not the routine race the DEBUG
            # branch covers; a failed lift leaves a working button (benign),
            # so WARN, don't page.
            logger.warning(
                "observer_confirm_lift_failed",
                chat_id=chat_id,
                message_id=row.proposal_msg_id,
                error=str(exc),
            )


async def run_turn_with_confirm_lift(
    proposals: ProposalStateReader,
    sender: GroupSender,
    chat_id: int,
    thread_id: int | None,
    *,
    log_extra: dict[str, object],
    run: Callable[[], Awaitable[TurnOutcome]],
) -> TurnOutcome:
    """F2-53 §4: the shared group-runner protocol — lift every pending confirm's
    button before re-judging, run the turn, and restore the buttons only when the
    turn changed nothing (POSTED / SILENT). A FAILED turn leaves them lifted for
    the conductor's retry; both group runners (doctor + lab) drive this."""
    await lift_pending_confirm_keyboards(proposals, sender, chat_id, thread_id)
    outcome = await run()
    if outcome in (TurnOutcome.POSTED, TurnOutcome.SILENT):
        await restore_pending_confirm_keyboards(
            proposals, sender, chat_id, thread_id, log_extra=log_extra
        )
    return outcome


async def restore_pending_confirm_keyboards(
    proposals: ProposalStateReader,
    sender: GroupSender,
    chat_id: int,
    thread_id: int | None,
    *,
    log_extra: dict[str, object],
) -> int:
    """F2-53 §4 second half: the re-judged turn changed nothing (SILENT / a
    non-confirm reply) — the button RETURNS to every still-pending confirm.
    A row raised by the turn itself re-edits to the same markup — Telegram's
    «message is not modified» is routine (DEBUG). Only KEYBOARD_KINDS rows are
    touched — a CLARIFY question is buttonless by design (f8b §4.10) and must
    never gain a confirm here (post-work fix 2026-07-25). Returns how many
    restored."""
    restored = 0
    for row in await proposals.pending_for_topic(chat_id, thread_id):
        if row.proposal_msg_id is None or row.kind not in KEYBOARD_KINDS:
            continue
        try:
            await sender.edit_message_reply_markup(
                chat_id, row.proposal_msg_id, group_confirm_keyboard()
            )
            restored += 1
        except TelegramBadRequest as exc:
            logger.debug(
                "observer_confirm_restore_noop",
                message_id=row.proposal_msg_id,
                error=str(exc),
                **log_extra,
            )
        except TelegramAPIError as exc:
            # A missing button is a manager-facing degradation that self-heals
            # only on the topic's NEXT turn — page it (error-handling.md §3);
            # rare by construction (the turn itself just posted fine).
            logger.error(
                "observer_confirm_restore_failed",
                message_id=row.proposal_msg_id,
                error=str(exc),
                **log_extra,
            )
    if restored:
        logger.info("observer_confirm_keyboard_restored", count=restored, **log_extra)
    return restored
