"""Dialog-collapse — the standing shared ending of EVERY brain dialog
(1c §4.2, owner-locked): edit the last bot message into a fresh anchor card,
bulk-delete the remaining dialog messages, persist the anchor msg-id. A dead
edit target (message deleted / chat gone) falls back to reposting the anchor
and deleting the dead message with the rest."""

from __future__ import annotations

from collections.abc import Awaitable, Callable
from dataclasses import dataclass

import structlog
from aiogram import Bot
from aiogram.exceptions import (
    TelegramBadRequest,
    TelegramForbiddenError,
    TelegramNotFound,
)

from libs.telegram.delete_messages import delete_messages_chunked

logger = structlog.get_logger(__name__)


@dataclass(frozen=True, slots=True)
class CollapsePolicy:
    """The two project-owned seams (design §4.1 seam 5): how the fresh anchor
    is rendered and where its msg-id is persisted."""

    edit_into_anchor: Callable[[int], Awaitable[None]]  # edit msg_id → fresh card
    repost_anchor: Callable[[], Awaitable[int]]  # send fresh card → new msg_id
    save_anchor_msg_id: Callable[[int], Awaitable[None]]


async def collapse_dialog(
    bot: Bot,
    *,
    chat_id: int,
    dialog_msg_ids: list[int],
    last_bot_msg_id: int | None,
    policy: CollapsePolicy,
) -> None:
    logger.info(
        "dialog_collapse_started",
        chat_id=chat_id,
        dialog_len=len(dialog_msg_ids),
        last_bot_msg_id=last_bot_msg_id,
    )
    anchor_id: int | None = None
    if last_bot_msg_id is not None:
        try:
            await policy.edit_into_anchor(last_bot_msg_id)
            anchor_id = last_bot_msg_id
        except (TelegramBadRequest, TelegramNotFound, TelegramForbiddenError) as e:
            logger.info(
                "dialog_collapse_edit_dead",
                chat_id=chat_id,
                msg_id=last_bot_msg_id,
                error=str(e),
            )
    if anchor_id is None:
        anchor_id = await policy.repost_anchor()
    await policy.save_anchor_msg_id(anchor_id)
    to_delete = [mid for mid in dialog_msg_ids if mid != anchor_id]
    if to_delete:
        await delete_messages_chunked(bot, chat_id, to_delete)
    logger.info(
        "dialog_collapse_completed",
        chat_id=chat_id,
        mode="edited" if anchor_id == last_bot_msg_id else "reposted",
        deleted=len(to_delete),
    )
