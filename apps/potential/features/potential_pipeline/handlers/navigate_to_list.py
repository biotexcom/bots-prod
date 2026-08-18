"""Shared helpers: list navigation for flows that finish on the list."""

from __future__ import annotations

import contextlib
from dataclasses import dataclass
from typing import TYPE_CHECKING

import asyncpg
import structlog
from aiogram.exceptions import TelegramAPIError, TelegramBadRequest, TelegramNotFound
from redis.exceptions import RedisError

from apps.potential.features.potential_pipeline.render.list_view import (
    build_list_keyboard,
    build_list_text,
)
from apps.potential.features.potential_pipeline.render.repost import repost_list_fresh
from apps.potential.models.list_page import ListPageData
from apps.potential.repositories.redis_potential_session import (
    SCREEN_LIST,
    PotentialUIState,
    RedisPotentialSession,
)
from apps.potential.services.protocols import ListPageFetcher
from apps.potential.services.track_state.filter_migration import (
    parse_filter_or_default,
    parse_sub_filter_or_default,
)
from libs.repositories.batch_cleanup import remove_contact_from_all_batches

if TYPE_CHECKING:
    from aiogram import Bot
    from redis.asyncio import Redis

    from apps.call_bot.services.main_message_service import MainMessageService

logger = structlog.get_logger(__name__)

_TG_DELETE_ERRORS = (TelegramBadRequest, TelegramNotFound)


@dataclass(frozen=True, slots=True)
class FinalizedNav:
    """What ONE committed finalization's screen tail needs to know."""

    telegram_id: int
    contact_id: int
    entry_msg_id: int
    delete_ids: list[int]


async def fetch_list_preserving_ui(
    session: RedisPotentialSession,
    list_fetcher: ListPageFetcher,
    telegram_id: int,
    ui: PotentialUIState,
) -> ListPageData:
    # Every list-return / tab-return boundary may follow a write since the cache
    # was populated → force a fresh fold + `now` refresh. Rapid in-list reads
    # (pagination/filter/search) hit fetch_page directly and stay cached.
    await list_fetcher.invalidate(telegram_id)
    page = ui["page"] or 1
    filter_key = ui["filter"]
    active_filter = parse_filter_or_default(filter_key)
    search_query = ui["search_query"]
    sub_filter = parse_sub_filter_or_default(ui["sub_filter"])

    page_data = await list_fetcher.fetch_page(
        telegram_id,
        filter_=active_filter,
        page=page,
        search_query=search_query if not active_filter else None,
        sub_filter=sub_filter,
    )

    if not page_data.rows and (active_filter is not None or search_query):
        structlog.get_logger().info(
            "list_filter_fallback_empty_results",
            telegram_id=telegram_id,
            filter=active_filter.value if active_filter else None,
            search_query=search_query,
            sub_filter=sub_filter.value if sub_filter else None,
            page=page,
        )
        active_filter = None
        filter_key = None
        search_query = None
        sub_filter = None
        page_data = await list_fetcher.fetch_page(
            telegram_id,
            filter_=None,
            page=1,
        )

    await session.save_ui_state(
        telegram_id,
        page=page_data.page,
        filter_key=filter_key,
        opened_contact_id=None,
        search_query=search_query,
        sub_filter=sub_filter.value if sub_filter else None,
    )
    # Every caller of this helper ends with the LIST on screen (tab switch,
    # back-from-card, transfer, archive/return tails) — stamp it here so the
    # doctor-verdict mirror can repaint the list live. Proven missing 2026-08-18:
    # `mirror_push_skipped reason=card_not_open` on the tab-switch path.
    await session.set_current_screen(telegram_id, SCREEN_LIST)
    return page_data


async def navigate_to_list_after_commit(
    bot: Bot,
    session: RedisPotentialSession,
    list_fetcher: ListPageFetcher,
    main_msg: MainMessageService,
    *,
    nav: FinalizedNav,
    failed_event: str,
    done_event: str,
    batch_redis: Redis | None = None,
) -> None:
    """The post-commit screen tail shared by the ↩️ return and 🗑 archive flows.

    ONE implementation because the owner ruled the two flows behave identically
    (obzvon-add-dedup LOCKED §16). The DB write is already COMMITTED, so a
    failure here must page the error topic instead of dying quietly — the
    manager keeps a self-healing ghost, never a lie. The confirmation screens
    are deleted LAST, only once the replacement list is on screen: a transient
    failure then leaves the manager his context instead of a dead screen (a
    second tap hits the truthful «already returned/archived» path).

    `batch_redis` is the return flow's extra step — the girl leaves every
    trainee's loaded обзвон batch; the archive flow has no such step.
    """
    try:
        if batch_redis is not None:
            await remove_contact_from_all_batches(batch_redis, nav.contact_id)

        ui = await session.get_ui_state(nav.telegram_id)
        page_data = await fetch_list_preserving_ui(
            session, list_fetcher, nav.telegram_id, ui
        )
        # Bug #1: re-post the list fresh at the bottom so it never sinks under a
        # leftover blanked CLI draft; this drops the old card message and posts
        # the list anew.
        await repost_list_fresh(
            bot,
            session,
            telegram_id=nav.telegram_id,
            old_msg_id=nav.entry_msg_id,
            clutter_msg_ids=[],
            text=build_list_text(page_data),
            kb=build_list_keyboard(page_data),
        )
        if nav.delete_ids:
            with contextlib.suppress(*_TG_DELETE_ERRORS):
                await bot.delete_messages(nav.telegram_id, nav.delete_ids)
        await main_msg.set_anchor_block(nav.telegram_id, blocked_tabs=frozenset())
    except (TelegramAPIError, RedisError, asyncpg.PostgresError):
        # Transient/infra only — a bug must still propagate.
        logger.exception(
            failed_event,
            telegram_id=nav.telegram_id,
            contact_id=nav.contact_id,
        )
        return
    logger.info(
        done_event,
        telegram_id=nav.telegram_id,
        contact_id=nav.contact_id,
    )
