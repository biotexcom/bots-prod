"""Transfer contact to another manager."""

from __future__ import annotations

import structlog
from aiogram import Router, flags
from aiogram.types import (
    CallbackQuery,
    InlineKeyboardButton,
    InlineKeyboardMarkup,
)
from aiogram.utils.callback_answer import CallbackAnswer
from dishka.integrations.aiogram import FromDishka, inject

from call_bot.repositories.manager_repo import ManagerRepository
from call_bot.services.main_message_service import MainMessageService
from libs.config import Settings
from libs.models.enums import ManagerRole
from libs.telegram.colored_button import styled_button
from libs.telegram.edit_message import edit_message
from potential.features.potential_pipeline.callbacks import TransferCb
from potential.features.potential_pipeline.render.list_view import (
    fire_and_forget_list_render,
)
from potential.features.potential_pipeline.render.main_card import (
    build_main_card_text,
    fire_and_forget_card_render,
)
from potential.features.potential_pipeline.templates.transfer import (
    TransferTemplates,
)
from potential.models.card_data import PotentialCardData
from potential.repositories.redis_potential_session import RedisPotentialSession
from potential.services.protocols import CardFetcher, ContactReassigner, ListPageFetcher
from potential.services.track_state.filter_migration import parse_filter_or_default

logger = structlog.get_logger(__name__)


async def show_transfer_screen(
    callback: CallbackQuery,
    card: PotentialCardData,
    manager_repo: ManagerRepository,
    tid: int,
) -> None:
    assert callback.bot is not None
    assert callback.message is not None
    managers = await manager_repo.get_active_by_role(ManagerRole.TRAINEE)
    others = [m for m in managers if m.telegram_id != tid]

    if not others:
        await callback.answer(TransferTemplates.no_managers())
        return

    btns = [
        styled_button(
            m.pseudonym,
            TransferCb(manager_id=m.telegram_id).pack(),
            style="primary",
        )
        for m in others
    ]
    back = styled_button(
        TransferTemplates.btn_back(),
        TransferCb(manager_id=0).pack(),
        style="primary",
    )

    rows: list[list[InlineKeyboardButton]] = []
    for i in range(0, len(btns) - 1, 2):
        rows.append([btns[i], btns[i + 1]])
    if len(btns) % 2 == 1:
        rows.append([back, btns[-1]])
    else:
        rows.append([back])

    card_text = build_main_card_text(card)
    text = f"{card_text}\n\n{TransferTemplates.prompt()}"

    await edit_message(
        callback.bot,
        chat_id=tid,
        message_id=callback.message.message_id,
        text=text,
        reply_markup=InlineKeyboardMarkup(inline_keyboard=rows),
    )


def create_transfer_router() -> Router:
    router = Router(name="transfer_flow")

    @router.callback_query(TransferCb.filter())
    @flags.callback_answer(pre=False)
    @inject
    async def on_transfer_cb(
        callback: CallbackQuery,
        callback_data: TransferCb,
        callback_answer: CallbackAnswer,
        session: FromDishka[RedisPotentialSession],
        card_fetcher: FromDishka[CardFetcher],
        reassigner: FromDishka[ContactReassigner],
        list_fetcher: FromDishka[ListPageFetcher],
        main_msg: FromDishka[MainMessageService],
        settings: FromDishka[Settings],
    ) -> None:
        assert callback.from_user is not None
        assert callback.bot is not None
        assert callback.message is not None
        tid = callback.from_user.id
        msg_id = callback.message.message_id
        ui = await session.get_ui_state(tid)
        contact_id = ui["opened_contact_id"]
        if contact_id is None:
            logger.warning("pot_transfer_no_opened_contact", telegram_id=tid)
            callback_answer.text = TransferTemplates.no_managers()
            return

        if callback_data.manager_id == 0:
            card = await card_fetcher.fetch_card(
                contact_id=contact_id,
                telegram_id=tid,
            )
            fire_and_forget_card_render(
                callback.bot,
                tid,
                card,
                msg_id=msg_id,
                webapp_url=settings.call.webapp_url,
            )
            return

        try:
            manager_name = await reassigner.reassign(
                contact_id=contact_id,
                from_manager_id=tid,
                to_manager_id=callback_data.manager_id,
            )
        except Exception:
            logger.exception(
                "transfer_failed",
                contact_id=contact_id,
                to_manager_id=callback_data.manager_id,
            )
            callback_answer.text = TransferTemplates.no_managers()
            return

        page = ui["page"] or 1
        filter_key = ui["filter"]
        search_query = ui["search_query"]
        await session.save_ui_state(
            tid,
            page=page,
            filter_key=filter_key,
            opened_contact_id=None,
            search_query=search_query,
            sub_filter=None,
        )
        page_data = await list_fetcher.fetch_page(
            tid,
            filter_=parse_filter_or_default(filter_key),
            page=page,
            search_query=search_query,
        )
        fire_and_forget_list_render(
            callback.bot,
            tid,
            page_data,
            msg_id=msg_id,
        )
        await main_msg.set_anchor_block(
            tid,
            blocked_tabs=frozenset(),
        )
        callback_answer.text = TransferTemplates.success(manager_name)
        logger.info(
            "contact_transferred",
            contact_id=contact_id,
            from_tid=tid,
            to_tid=callback_data.manager_id,
            to_name=manager_name,
        )

    return router
