"""Tab-switch render orchestrator (Phase S5c).

The inline-tab callback delivers a single TabSwitch CallbackData with
target="obzvon"|"potential". This coordinator decides:
- already-active → return SwitchResult with popup text, no edits
- different tab + obzvon, but potential card open → popup, no edits
- different tab + obzvon → fetch card OR fetch batch (depends on
  current_contact_id) and tell MainMessageService to edit main + flip anchor
- different tab + potential → fetch candidate list and edit main + flip anchor

Then delegates the actual edits to MainMessageService.

Why a coordinator: the alternative (inline branching in the handler) would
require 7 DI deps on the handler — exceeds the project's 5-deps cap
(handlers.md §2). Coordinator is a Facade keeping the handler at one DI dep.
"""

from __future__ import annotations

import asyncio
import time
from dataclasses import dataclass, field
from typing import TYPE_CHECKING

import structlog
from aiogram import Bot
from aiogram.types import InlineKeyboardMarkup

from apps.call_bot.errors import ContactNotFoundError
from apps.call_bot.features.trainee.gate_recompute import fire_and_forget_recompute
from apps.call_bot.features.trainee.render_batch import (
    build_batch_content,
    empty_batch_content,
)
from apps.call_bot.features.trainee.render_card import build_card_content
from apps.call_bot.repositories.redis_call_state import RedisCallState
from apps.call_bot.repositories.redis_session import RedisTraineeSession
from apps.call_bot.services.lock_sweep import make_obzvon_rerender
from apps.call_bot.services.main_message_service import MainMessageService
from apps.call_bot.services.protocols import CardDataFetcher
from apps.potential.features.potential_pipeline.handlers.navigate_to_list import (
    fetch_list_preserving_ui,
)
from apps.potential.features.potential_pipeline.render.list_view import (
    build_list_keyboard,
    build_list_text,
)
from apps.potential.repositories.redis_potential_session import RedisPotentialSession
from apps.potential.services.protocols import ListPageFetcher
from libs.core.config import Settings
from libs.repositories.protocols import ObzvonGateReader
from libs.templates.main_keyboard import (
    ActiveTab,
    qa_unavailable_popup,
    tab_already_active_popup,
    tab_blocked_from_card_popup,
)

if TYPE_CHECKING:
    from apps.call_bot.models.card_data import CardData
    from apps.call_bot.services.protocols import QATabHandler

logger = structlog.get_logger(__name__)

# Strong-ref set for the fire-and-forget потенциальные tab render (Bug #4):
# the Telegram edit is ~100-300ms and the spinner is already stopped by
# CallbackAnswerMiddleware(pre=True), so the handler returns immediately and the
# edit lands in the background. Mirrors fire_and_forget_card_render.
_pending_potential_tab_renders: set[asyncio.Task[int]] = set()


def _on_potential_tab_render_done(task: asyncio.Task[int]) -> None:
    _pending_potential_tab_renders.discard(task)
    if not task.cancelled() and task.exception() is not None:
        logger.error("potential_tab_render_failed", exc_info=task.exception())


async def drain_pending_potential_tab_renders() -> None:
    """Await all in-flight потенциальные tab renders. For tests only."""
    if _pending_potential_tab_renders:
        await asyncio.gather(*_pending_potential_tab_renders, return_exceptions=True)


@dataclass(frozen=True, slots=True)
class SwitchResult:
    """Outcome of a tab-switch click."""

    already_active: bool
    popup_text: str | None  # set when switch is blocked (toast only, no edits)
    entering_qa: bool = False
    leaving_qa: bool = False
    cleanup_msg_ids: list[int] = field(default_factory=list)


class TabRenderCoordinator:
    __slots__ = (
        "_bot",
        "_call_state",
        "_card_fetcher",
        "_gate",
        "_list_fetcher",
        "_main_msg",
        "_pot_session",
        "_qa",
        "_session",
        "_settings",
    )

    def __init__(  # noqa: PLR0913
        self,
        *,
        card_fetcher: CardDataFetcher,
        list_fetcher: ListPageFetcher,
        main_msg: MainMessageService,
        session: RedisTraineeSession,
        pot_session: RedisPotentialSession,
        call_state: RedisCallState,
        settings: Settings,
        gate: ObzvonGateReader,
        bot: Bot,
        qa: QATabHandler | None = None,
    ) -> None:
        self._card_fetcher = card_fetcher
        self._list_fetcher = list_fetcher
        self._main_msg = main_msg
        self._session = session
        self._pot_session = pot_session
        self._call_state = call_state
        self._settings = settings
        self._gate = gate
        self._bot = bot
        self._qa = qa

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

        blocked = await self._card_open_block(
            telegram_id, current=current, target=target
        )
        if blocked is not None:
            return blocked

        cleanup_msg_ids: list[int] = []
        leaving_qa = current == "qa"
        if leaving_qa and self._qa:
            cleanup_msg_ids = await self._qa.cleanup(telegram_id)

        main_msg_id = await self._session.get_main_msg_id(telegram_id)
        if main_msg_id is None:
            logger.warning(
                "tab_switch_no_main_msg",
                telegram_id=telegram_id,
                target=target,
            )
            return SwitchResult(already_active=False, popup_text=None)

        if target == "qa":
            if not self._qa:
                return SwitchResult(
                    already_active=False,
                    popup_text=qa_unavailable_popup(),
                )
            try:
                qa_surface = await self._qa.enter(telegram_id)
            except FileNotFoundError:
                return SwitchResult(
                    already_active=False,
                    popup_text=qa_unavailable_popup(),
                )
            await self._main_msg.render_main(
                telegram_id,
                active_tab=target,
                main_msg_id=main_msg_id,
                content_text=qa_surface.text,
                content_kb=qa_surface.keyboard,
            )
        elif target == "obzvon":
            text, kb = await self._render_obzvon(telegram_id)
            blocked_tabs = await self._main_msg.obzvon_blocked_tabs(telegram_id)
            await self._main_msg.render_main(
                telegram_id,
                active_tab=target,
                main_msg_id=main_msg_id,
                content_text=text,
                content_kb=kb,
                blocked_tabs=blocked_tabs,
            )
            # Self-heal + repaint-on-flip AFTER the render is awaited: active_tab
            # ("obzvon") + main_msg_id are now persisted, so the rerender guard
            # reads the post-render session (ordering matters — Part B).
            rerender = make_obzvon_rerender(
                bot=self._bot,
                session=self._session,
                call_state=self._call_state,
                settings=self._settings,
            )
            fire_and_forget_recompute(self._gate, telegram_id, rerender)
        else:
            text, kb = await self._render_potential(telegram_id)
            # Persist the active tab SYNCHRONOUSLY before firing the background
            # repost: the repost (delete + send + anchor-colour flip) is slow and
            # also writes active_tab, but state coherency must not wait for it —
            # a rapid follow-up tab tap reads get_active_tab and would otherwise
            # see the stale tab (wrong "already active" toast + anchor mismatch).
            await self._session.save_active_tab(telegram_id, target)
            # Bug #1 + #4: re-post the list as a fresh bottom message (so it
            # never sinks under leftover clutter), fire-and-forget (the spinner
            # is already stopped by CallbackAnswer pre=True).
            task = asyncio.create_task(
                self._main_msg.repost_main(
                    telegram_id,
                    active_tab=target,
                    old_main_msg_id=main_msg_id,
                    content_text=text,
                    content_kb=kb,
                ),
                name=f"potential-tab-repost-{telegram_id}",
            )
            _pending_potential_tab_renders.add(task)
            task.add_done_callback(_on_potential_tab_render_done)

        logger.info(
            "tab_switched",
            telegram_id=telegram_id,
            from_tab=current,
            to_tab=target,
        )
        return SwitchResult(
            already_active=False,
            popup_text=None,
            entering_qa=target == "qa",
            leaving_qa=leaving_qa,
            cleanup_msg_ids=cleanup_msg_ids,
        )

    async def _card_open_block(
        self,
        telegram_id: int,
        *,
        current: ActiveTab | None,
        target: ActiveTab,
    ) -> SwitchResult | None:
        """Block a tab switch while a card / add-contact flow is open on the source.

        Leaving потенциальные with an open contact card, or leaving обзвон with an
        open contact card or an in-progress add-contact flow, is blocked — the
        trainee must return to the list first. Returns the block result, or None
        when the switch is allowed to proceed.
        """
        if current == "potential" and target in ("obzvon", "qa"):
            ui = await self._pot_session.get_ui_state(telegram_id)
            if ui["opened_contact_id"] is not None:
                return SwitchResult(
                    already_active=False,
                    popup_text=tab_blocked_from_card_popup(),
                )

        if current == "obzvon" and target in ("potential", "qa"):
            contact_open = await self._session.get_current_contact_id(telegram_id)
            adding = await self._session.get_adding_contact(telegram_id)
            if contact_open is not None or adding:
                logger.info(
                    "obzvon_tab_switch_blocked",
                    telegram_id=telegram_id,
                    target=target,
                    reason="card_open"
                    if contact_open is not None
                    else "adding_contact",
                )
                return SwitchResult(
                    already_active=False,
                    popup_text=tab_blocked_from_card_popup(),
                )

        return None

    async def _render_obzvon(
        self,
        telegram_id: int,
    ) -> tuple[str, InlineKeyboardMarkup]:
        # The self-heal recompute is fired by switch_tab AFTER the obzvon render
        # is awaited (so the rerender guard reads the post-render session) — see
        # the obzvon branch of switch_tab. Do NOT fire it here (ordering — Part B).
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
        return build_card_content(
            data,
            webapp_url=self._settings.call.webapp_url,
        )

    async def _fetch_batch(
        self,
        telegram_id: int,
    ) -> tuple[str, InlineKeyboardMarkup]:
        locked = await self._gate.is_obzvon_locked(telegram_id)
        batch = await self._session.get_batch(telegram_id)
        if not batch:
            # Same placeholder + single 🔄 Новый список button as /start uses on
            # BatchExhaustedError — trainee always has a way to retry.
            return empty_batch_content(locked=locked)
        states = await self._call_state.get_batch_states(telegram_id, batch)
        fresh = await self._session.get_batch_ad_fresh(telegram_id)
        return build_batch_content(
            batch,
            states,
            webapp_url=self._settings.call.webapp_url,
            fresh_ad_ids=frozenset(fresh),
            locked=locked,
        )

    async def _render_potential(
        self,
        telegram_id: int,
    ) -> tuple[str, InlineKeyboardMarkup]:
        _t0 = time.perf_counter()
        ui = await self._pot_session.get_ui_state(telegram_id)
        page_data = await fetch_list_preserving_ui(
            self._pot_session,
            self._list_fetcher,
            telegram_id,
            ui,
        )
        result = build_list_text(page_data), build_list_keyboard(page_data)
        logger.info(
            "potential_render_timing",
            telegram_id=telegram_id,
            build_ms=round((time.perf_counter() - _t0) * 1000, 1),
        )
        return result
