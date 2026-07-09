"""Transfer contact to another manager."""

from __future__ import annotations

import structlog
from aiogram import Bot, Router, flags
from aiogram.types import (
    CallbackQuery,
    InlineKeyboardButton,
    InlineKeyboardMarkup,
)
from aiogram.utils.callback_answer import CallbackAnswer
from dishka.integrations.aiogram import FromDishka, inject

from apps.call_bot.services.main_message_service import MainMessageService
from apps.potential.errors import ReassignTargetMissingError, ReassignWriteError
from apps.potential.features.potential_pipeline.callbacks import TransferCb
from apps.potential.features.potential_pipeline.handlers.navigate_to_list import (
    fetch_list_preserving_ui,
)
from apps.potential.features.potential_pipeline.render.list_view import (
    render_list,
)
from apps.potential.features.potential_pipeline.render.main_card import (
    build_main_card_text,
    fire_and_forget_card_render,
)
from apps.potential.features.potential_pipeline.templates.transfer import (
    TransferTemplates,
)
from apps.potential.models.card_data import PotentialCardData
from apps.potential.repositories.redis_potential_session import RedisPotentialSession
from apps.potential.services.protocols import (
    CardFetcher,
    ContactReassigner,
    ListPageFetcher,
)
from libs.core.config import Settings
from libs.models.enums import ManagerRole
from libs.repositories.protocols import ManagerRoleReader
from libs.telegram.colored_button import styled_button
from libs.telegram.edit_message import edit_message

logger = structlog.get_logger(__name__)


async def show_transfer_screen(
    callback: CallbackQuery,
    card: PotentialCardData,
    manager_repo: ManagerRoleReader,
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


async def _rerender_main_card(
    bot: Bot,
    *,
    tid: int,
    contact_id: int,
    msg_id: int,
    card_fetcher: CardFetcher,
    webapp_url: str,
) -> None:
    card = await card_fetcher.fetch_card(contact_id=contact_id, telegram_id=tid)
    fire_and_forget_card_render(
        bot,
        tid,
        card,
        msg_id=msg_id,
        webapp_url=webapp_url,
    )


async def handle_transfer_cb(  # noqa: PLR0913
    callback: CallbackQuery,
    callback_data: TransferCb,
    callback_answer: CallbackAnswer,
    *,
    session: RedisPotentialSession,
    card_fetcher: CardFetcher,
    reassigner: ContactReassigner,
    list_fetcher: ListPageFetcher,
    main_msg: MainMessageService,
    settings: Settings,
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
        callback_answer.text = TransferTemplates.transfer_failed()
        return

    if callback_data.manager_id == 0:
        await _rerender_main_card(
            callback.bot,
            tid=tid,
            contact_id=contact_id,
            msg_id=msg_id,
            card_fetcher=card_fetcher,
            webapp_url=settings.call.webapp_url,
        )
        return

    try:
        manager_name = await reassigner.reassign(
            contact_id=contact_id,
            from_manager_id=tid,
            to_manager_id=callback_data.manager_id,
        )
    except ReassignTargetMissingError:
        # UserError — the target manager row vanished (deleted) between render and
        # tap. Recoverable; warn (not error topic), show the honest popup, return
        # to a clean card.
        logger.warning(
            "transfer_target_missing",
            contact_id=contact_id,
            to_manager_id=callback_data.manager_id,
        )
        callback_answer.text = TransferTemplates.transfer_failed()
        await _rerender_main_card(
            callback.bot,
            tid=tid,
            contact_id=contact_id,
            msg_id=msg_id,
            card_fetcher=card_fetcher,
            webapp_url=settings.call.webapp_url,
        )
        return
    except ReassignWriteError:
        # InfraError — DB/infra write failed. logger.exception → error topic.
        logger.exception(
            "transfer_failed",
            contact_id=contact_id,
            to_manager_id=callback_data.manager_id,
        )
        callback_answer.text = TransferTemplates.transfer_failed()
        await _rerender_main_card(
            callback.bot,
            tid=tid,
            contact_id=contact_id,
            msg_id=msg_id,
            card_fetcher=card_fetcher,
            webapp_url=settings.call.webapp_url,
        )
        return

    page_data = await fetch_list_preserving_ui(session, list_fetcher, tid, ui)
    await render_list(callback.bot, tid, page_data, msg_id=msg_id)
    await main_msg.set_anchor_block(tid, blocked_tabs=frozenset())
    callback_answer.text = TransferTemplates.success(manager_name)
    logger.info(
        "contact_transferred",
        contact_id=contact_id,
        from_tid=tid,
        to_tid=callback_data.manager_id,
        to_name=manager_name,
    )


def create_transfer_router() -> Router:
    router = Router(name="transfer_flow")

    @router.callback_query(TransferCb.filter())
    @flags.callback_answer(pre=False)
    @inject
    async def on_transfer_cb(  # noqa: PLR0913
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
        await handle_transfer_cb(
            callback,
            callback_data,
            callback_answer,
            session=session,
            card_fetcher=card_fetcher,
            reassigner=reassigner,
            list_fetcher=list_fetcher,
            main_msg=main_msg,
            settings=settings,
        )

    return router
