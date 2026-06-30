"""Shared helper: fetch list page preserving current UI state."""

from __future__ import annotations

import structlog

from apps.potential.models.list_page import ListPageData
from apps.potential.repositories.redis_potential_session import (
    PotentialUIState,
    RedisPotentialSession,
)
from apps.potential.services.protocols import ListPageFetcher
from apps.potential.services.track_state.filter_migration import (
    parse_filter_or_default,
    parse_sub_filter_or_default,
)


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
    return page_data
