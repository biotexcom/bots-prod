"""Tab-switch render orchestrator (Phase S5c).

The inline-tab callback delivers a single TabSwitch CallbackData with
target="obzvon"|"potential". This coordinator decides:
- already-active → return SwitchResult with popup text, no edits
- different tab + obzvon → fetch card OR fetch batch (depends on
  current_contact_id) and tell MainMessageService to edit main + flip anchor
- different tab + potential → fetch candidate list and edit main + flip anchor

Then delegates the actual edits to MainMessageService.

Why a coordinator: the alternative (inline branching in the handler) would
require 7 DI deps on the handler — exceeds the project's 5-deps cap
(handlers.md §2). Coordinator is a Facade keeping the handler at one DI dep.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING

import structlog
from aiogram.types import InlineKeyboardMarkup

from call_bot.errors import ContactNotFoundError
from call_bot.features.trainee.render_batch import (
    build_batch_content,
    empty_batch_content,
)
from call_bot.features.trainee.render_card import build_card_content
from call_bot.repositories.redis_call_state import RedisCallState
from call_bot.repositories.redis_session import RedisTraineeSession
from call_bot.services.main_message_service import MainMessageService
from call_bot.services.protocols import CardDataFetcher
from libs.config import Settings
from libs.i18n import _lang_var
from libs.templates.main_keyboard import ActiveTab, tab_already_active_popup
from potential.features.potential_pipeline.render.list_view import (
    build_list_keyboard,
    build_list_text,
)
from potential.repositories.redis_potential_session import RedisPotentialSession
from potential.services.protocols import ListPageFetcher
from potential.services.track_state.filter_migration import parse_filter_or_default

if TYPE_CHECKING:
    from call_bot.models.card_data import CardData

logger = structlog.get_logger(__name__)


@dataclass(frozen=True, slots=True)
class SwitchResult:
    """Outcome of a tab-switch click."""

    already_active: bool
    popup_text: str | None  # set iff already_active OR no main_msg


class TabRenderCoordinator:
    __slots__ = (
        "_call_state",
        "_card_fetcher",
        "_list_fetcher",
        "_main_msg",
        "_pot_session",
        "_session",
        "_settings",
    )

    def __init__(
        self,
        *,
        card_fetcher: CardDataFetcher,
        list_fetcher: ListPageFetcher,
        main_msg: MainMessageService,
        session: RedisTraineeSession,
        pot_session: RedisPotentialSession,
        call_state: RedisCallState,
        settings: Settings,
    ) -> None:
        self._card_fetcher = card_fetcher
        self._list_fetcher = list_fetcher
        self._main_msg = main_msg
        self._session = session
        self._pot_session = pot_session
        self._call_state = call_state
        self._settings = settings

    async def switch_tab(
        self,
        telegram_id: int,
        *,
        target: ActiveTab,
    ) -> SwitchResult:
        current = await self._session.get_active_tab(telegram_id)
        if current == target:
            return SwitchResult(
                already_active=True,
                popup_text=tab_already_active_popup(),
            )

        main_msg_id = await self._session.get_main_msg_id(telegram_id)
        if main_msg_id is None:
            logger.warning(
                "tab_switch_no_main_msg",
                telegram_id=telegram_id,
                target=target,
            )
            return SwitchResult(already_active=False, popup_text=None)

        if target == "obzvon":
            text, kb = await self._render_obzvon(telegram_id)
        else:
            text, kb = await self._render_potential(telegram_id)

        await self._main_msg.render_main(
            telegram_id,
            active_tab=target,
            main_msg_id=main_msg_id,
            content_text=text,
            content_kb=kb,
        )
        logger.info(
            "tab_switched",
            telegram_id=telegram_id,
            from_tab=current,
            to_tab=target,
        )
        return SwitchResult(already_active=False, popup_text=None)

    async def _render_obzvon(
        self,
        telegram_id: int,
    ) -> tuple[str, InlineKeyboardMarkup]:
        current = await self._session.get_current_contact_id(telegram_id)
        if current is not None:
            content = await self._fetch_card(telegram_id, current)
            if content is not None:
                return content
            # Card vanished — clear the contact pointer; fall through to batch.
            await self._session.save_current_contact_id(telegram_id, None)
        return await self._fetch_batch(telegram_id)

    async def _fetch_card(
        self,
        telegram_id: int,
        contact_id: int,
    ) -> tuple[str, InlineKeyboardMarkup] | None:
        # `except*` unwraps ExceptionGroup from CardDataFetcher's TaskGroup.
        # `return` is forbidden inside `except*` — use a sentinel and return below.
        data: CardData | None = None
        try:
            data = await self._card_fetcher.get_card_data(telegram_id, contact_id)
        except* ContactNotFoundError:
            data = None
        if data is None:
            logger.warning(
                "tab_switch_card_vanished",
                telegram_id=telegram_id,
                contact_id=contact_id,
            )
            return None
        _lang_var.set(data.call_state.lang)
        return build_card_content(
            data,
            webapp_url=self._settings.call.webapp_url,
        )

    async def _fetch_batch(
        self,
        telegram_id: int,
    ) -> tuple[str, InlineKeyboardMarkup]:
        batch = await self._session.get_batch(telegram_id)
        if not batch:
            # Same placeholder + 🔄 Обновить button as /start uses on
            # BatchExhaustedError — trainee always has a way to retry.
            return empty_batch_content()
        states = await self._call_state.get_batch_states(telegram_id, batch)
        return build_batch_content(
            batch,
            states,
            webapp_url=self._settings.call.webapp_url,
        )

    async def _render_potential(
        self,
        telegram_id: int,
    ) -> tuple[str, InlineKeyboardMarkup]:
        from potential.models.enums import FilterCategory

        ui = await self._pot_session.get_ui_state(telegram_id)
        page = max(ui["page"], 1)
        filter_key = ui["filter"]
        # Phase S11 (spec §3.2): default to TODAY_INBOX on first render
        # (no persisted filter yet). Existing filter values pass through
        # parse_filter_or_default for migration.
        active: FilterCategory | None
        if filter_key is None:
            active = FilterCategory.TODAY_INBOX
            filter_key = active.value
        else:
            active = parse_filter_or_default(filter_key)
            if active is None:
                active = FilterCategory.TODAY_INBOX
                filter_key = active.value
        page_data = await self._list_fetcher.fetch_page(
            telegram_id,
            filter_=active,
            page=page,
        )
        # Tab switch always shows LIST — clear opened_contact_id.
        await self._pot_session.save_ui_state(
            telegram_id,
            page=page_data.page,
            filter_key=filter_key,
            opened_contact_id=None,
        )
        return build_list_text(page_data), build_list_keyboard(page_data)
