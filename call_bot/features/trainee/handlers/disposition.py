"""Disposition handler — on_disposition callback."""

from __future__ import annotations

import asyncio
from copy import replace

import gspread.exceptions
import structlog
from aiogram import F, Router
from aiogram.types import CallbackQuery
from dishka.integrations.aiogram import FromDishka, inject

from call_bot.errors import ContactNotFoundError
from call_bot.features.trainee.callbacks import TraineeAction
from call_bot.features.trainee.render import render_card
from call_bot.features.trainee.templates import (
    ContactCardTemplates,
    DispositionTemplates,
)
from call_bot.repositories.redis_session import RedisTraineeSession
from call_bot.services.protocols import CardDataFetcher, DispositionApplier
from libs.config import Settings
from libs.google_sheets import GoogleSheetsClient
from libs.google_sheets.call_report import build_row, headers, spreadsheet_title
from libs.repositories.protocols import ManagerAuthChecker, ManagerSpreadsheetWriter

logger = structlog.get_logger(__name__)

_pending: set[asyncio.Task[None]] = set()
_SHEETS_RETRY_ON = (ConnectionError, TimeoutError, gspread.exceptions.APIError)


def create_disposition_router() -> Router:
    """Create disposition handler router."""
    router = Router(name="trainee_disposition")

    @router.callback_query(TraineeAction.filter(F.action == "disposition"))
    @inject
    async def on_disposition(
        callback: CallbackQuery,
        callback_data: TraineeAction,
        disposition_service: FromDishka[DispositionApplier],
        card_fetcher: FromDishka[CardDataFetcher],
        session: FromDishka[RedisTraineeSession],
        sheets: FromDishka[GoogleSheetsClient],
        manager_reader: FromDishka[ManagerAuthChecker],
        manager_writer: FromDishka[ManagerSpreadsheetWriter],
        settings: FromDishka[Settings],
    ) -> None:
        """Handle disposition button click."""
        assert callback.bot is not None
        assert callback_data.contact_id is not None
        assert callback_data.value is not None

        telegram_id = callback.from_user.id
        contact_id = callback_data.contact_id
        disposition = callback_data.value

        # 1. Fetch card data BEFORE applying (contact may be trashed)
        try:
            data = await card_fetcher.get_card_data(telegram_id, contact_id)
        except ContactNotFoundError:
            await callback.answer(
                ContactCardTemplates.contact_not_found(),
                show_alert=True,
            )
            return

        state = data.call_state

        # 2. Apply disposition (may trash the contact)
        await disposition_service.apply_disposition(
            contact_id=contact_id,
            disposition=disposition,
            telegram_id=telegram_id,
            unitalk_state=state.result.value if state.result else "UNKNOWN",
            seconds_talk=state.seconds_talk,
            cause=state.cause,
        )

        logger.info(
            "disposition_selected",
            contact_id=contact_id,
            telegram_id=telegram_id,
            disposition=disposition,
        )

        # 3. Sheets sync (after disposition applied)
        manager = await manager_reader.get_by_telegram_id(telegram_id)
        if manager and not manager.email:
            await callback.answer(
                DispositionTemplates.no_email_alert(),
                show_alert=True,
            )
            logger.error(
                "sheets_no_email",
                manager_id=manager.id,
                telegram_id=telegram_id,
            )
        elif manager and manager.email:
            c = data.contact
            disposition_text = DispositionTemplates.selected_text(disposition)
            unitalk_text = ContactCardTemplates.call_result_text(
                unitalk_state=state.result.value if state.result else "UNKNOWN",
                seconds_talk=state.seconds_talk,
                cause=state.cause or 0,
            )
            result_val = state.result.value if state.result else "UNKNOWN"
            unitalk_code = f"{result_val}:{state.cause or ''}"

            row = build_row(
                phone=c.phone,
                name=c.name,
                city=c.city,
                age=c.age,
                height=c.height,
                weight=c.weight,
                children_count=c.children_count,
                cesarean_count=(
                    str(c.cesarean_count.value) if c.cesarean_count else None
                ),
                blood_type=c.blood_type,
                disposition_text=disposition_text,
                seconds_talk=state.seconds_talk,
                unitalk_code=unitalk_code,
                unitalk_text=unitalk_text,
            )

            sid = manager.spreadsheet_id

            # Create spreadsheet if first time (await — one-time, needs REQUEST scope)
            if not sid:
                try:
                    sid = await sheets.create_spreadsheet(
                        spreadsheet_title(manager.name),
                        folder_id=settings.sheets_folder_id,
                    )
                    await sheets.share(sid, manager.email, "reader")
                    owner_email = settings.sheets_manager_email
                    if owner_email:
                        await sheets.share(sid, owner_email, "reader")
                    await sheets.setup_header(sid, headers())
                    await manager_writer.update_spreadsheet_id(manager.id, sid)
                    logger.info(
                        "sheets_created_for_manager",
                        manager_id=manager.id,
                        spreadsheet_id=sid,
                    )
                except _SHEETS_RETRY_ON:
                    logger.error("sheets_create_failed", manager_id=manager.id)
                    sid = None

            # Append row — fire-and-forget (APP-scoped client only)
            if sid:
                task = asyncio.create_task(
                    sheets.append_row(sid, row),
                    name=f"sheets-{contact_id}",
                )
                _pending.add(task)
                task.add_done_callback(_pending.discard)

        # 4. Re-render card with disposition applied
        try:
            fresh_data = await card_fetcher.get_card_data(telegram_id, contact_id)
        except ContactNotFoundError:
            # Contact was trashed — render from pre-fetch data with disposition patched
            patched_contact = replace(data.contact, disposition=disposition)
            fresh_data = replace(data, contact=patched_contact)

        await render_card(callback.bot, telegram_id, fresh_data, session)
        await callback.answer()

    return router
