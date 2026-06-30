"""S48 Fix 6: tab switch guard when on a potential card."""

from __future__ import annotations

import asyncio
from typing import cast
from unittest.mock import AsyncMock

import pytest
from aiogram.exceptions import TelegramBadRequest
from fakeredis.aioredis import FakeRedis
from structlog.testing import capture_logs

from apps.call_bot.repositories.redis_session import RedisTraineeSession
from apps.call_bot.services.tab_render_coordinator import (
    TabRenderCoordinator,
    drain_pending_potential_tab_renders,
)
from apps.potential.repositories.redis_potential_session import RedisPotentialSession


@pytest.fixture
def redis() -> FakeRedis:
    return FakeRedis(decode_responses=True)


@pytest.fixture
def trainee_session(redis: FakeRedis) -> RedisTraineeSession:
    return RedisTraineeSession(redis)


@pytest.fixture
def pot_session(redis: FakeRedis) -> RedisPotentialSession:
    return RedisPotentialSession(redis)


def _coord(
    *,
    trainee_session: RedisTraineeSession,
    pot_session: RedisPotentialSession,
) -> TabRenderCoordinator:
    return TabRenderCoordinator(
        card_fetcher=AsyncMock(),
        list_fetcher=AsyncMock(),
        main_msg=AsyncMock(),
        session=trainee_session,
        pot_session=pot_session,
        call_state=AsyncMock(),
        settings=AsyncMock(),
        gate=AsyncMock(),
        bot=AsyncMock(),
    )


async def test_switch_to_obzvon_blocked_when_card_open(
    trainee_session: RedisTraineeSession,
    pot_session: RedisPotentialSession,
) -> None:
    tid = 42
    await trainee_session.save_active_tab(tid, "potential")
    await pot_session.save_ui_state(tid, page=1, filter_key=None, opened_contact_id=100)
    coord = _coord(trainee_session=trainee_session, pot_session=pot_session)

    result = await coord.switch_tab(tid, target="obzvon")

    assert result.popup_text is not None
    assert "список" in result.popup_text or "ro'yxat" in result.popup_text.lower()
    assert result.already_active is False


async def test_switch_to_obzvon_allowed_when_on_list(
    trainee_session: RedisTraineeSession,
    pot_session: RedisPotentialSession,
) -> None:
    tid = 42
    await trainee_session.save_active_tab(tid, "potential")
    await trainee_session.save_main_msg_id(tid, 999)
    await pot_session.save_ui_state(
        tid,
        page=1,
        filter_key=None,
        opened_contact_id=None,
    )
    coord = _coord(trainee_session=trainee_session, pot_session=pot_session)
    cast(AsyncMock, coord._list_fetcher).fetch_page.return_value = AsyncMock(
        rows=(),
        page=1,
        total_pages=0,
        total=0,
        filter=None,
        counts={},
        total_unfiltered=None,
        prev_neighbour_row=None,
        next_neighbour_row=None,
        search_query=None,
        sub_filter=None,
        sub_counts=None,
    )

    result = await coord.switch_tab(tid, target="obzvon")

    assert result.popup_text is None
    assert result.already_active is False


async def test_switch_to_potential_blocked_when_obzvon_card_open(
    trainee_session: RedisTraineeSession,
    pot_session: RedisPotentialSession,
) -> None:
    tid = 42
    await trainee_session.save_active_tab(tid, "obzvon")
    await trainee_session.save_current_contact_id(tid, 777)
    coord = _coord(trainee_session=trainee_session, pot_session=pot_session)

    result = await coord.switch_tab(tid, target="potential")

    assert result.popup_text is not None
    assert "список" in result.popup_text or "ro'yxat" in result.popup_text.lower()
    assert result.already_active is False


async def test_switch_to_qa_blocked_when_obzvon_card_open(
    trainee_session: RedisTraineeSession,
    pot_session: RedisPotentialSession,
) -> None:
    tid = 42
    await trainee_session.save_active_tab(tid, "obzvon")
    await trainee_session.save_current_contact_id(tid, 777)
    coord = _coord(trainee_session=trainee_session, pot_session=pot_session)

    result = await coord.switch_tab(tid, target="qa")

    assert result.popup_text is not None
    assert "список" in result.popup_text or "ro'yxat" in result.popup_text.lower()
    assert result.already_active is False


async def test_switch_to_potential_blocked_when_adding_contact(
    trainee_session: RedisTraineeSession,
    pot_session: RedisPotentialSession,
) -> None:
    tid = 42
    await trainee_session.save_active_tab(tid, "obzvon")
    await trainee_session.save_adding_contact(tid, True)
    coord = _coord(trainee_session=trainee_session, pot_session=pot_session)

    result = await coord.switch_tab(tid, target="potential")

    assert result.popup_text is not None
    assert result.already_active is False


async def test_switch_into_potential_is_fire_and_forget(
    trainee_session: RedisTraineeSession,
    pot_session: RedisPotentialSession,
) -> None:
    tid = 7
    await trainee_session.save_active_tab(tid, "obzvon")
    await trainee_session.save_main_msg_id(tid, 999)
    await pot_session.save_ui_state(
        tid, page=1, filter_key=None, opened_contact_id=None
    )
    coord = _coord(trainee_session=trainee_session, pot_session=pot_session)
    cast(AsyncMock, coord._list_fetcher).fetch_page.return_value = AsyncMock(
        rows=(),
        page=1,
        total_pages=0,
        total=0,
        filter=None,
        counts={},
        total_unfiltered=None,
        prev_neighbour_row=None,
        next_neighbour_row=None,
        search_query=None,
        sub_filter=None,
        sub_counts=None,
    )
    main_msg = cast(AsyncMock, coord._main_msg)

    result = await coord.switch_tab(tid, target="potential")

    # repost_main must NOT be awaited synchronously inside switch_tab —
    # it is scheduled as a background task (fire-and-forget).
    assert result.already_active is False
    main_msg.repost_main.assert_not_awaited()
    # active_tab is persisted SYNCHRONOUSLY (before the background repost runs),
    # so a rapid follow-up tap reads the new tab — guards the deferred-write race.
    assert await trainee_session.get_active_tab(tid) == "potential"

    await drain_pending_potential_tab_renders()
    # Re-entry re-posts (NOT edit-in-place render_main) so the list lands fresh
    # at the bottom of the chat.
    main_msg.repost_main.assert_awaited_once()
    main_msg.render_main.assert_not_awaited()


async def test_potential_tab_render_failure_is_logged(
    trainee_session: RedisTraineeSession,
    pot_session: RedisPotentialSession,
) -> None:
    # logging.md §5 / error-handling.md §3: a backgrounded repost that raises
    # MUST surface via logger.error so TelegramErrorHandler forwards it to the
    # topic — never fail silently with the trainee stuck on a stale list.
    tid = 7
    await trainee_session.save_active_tab(tid, "obzvon")
    await trainee_session.save_main_msg_id(tid, 999)
    await pot_session.save_ui_state(
        tid, page=1, filter_key=None, opened_contact_id=None
    )
    coord = _coord(trainee_session=trainee_session, pot_session=pot_session)
    cast(AsyncMock, coord._list_fetcher).fetch_page.return_value = AsyncMock(
        rows=(),
        page=1,
        total_pages=0,
        total=0,
        filter=None,
        counts={},
        total_unfiltered=None,
        prev_neighbour_row=None,
        next_neighbour_row=None,
        search_query=None,
        sub_filter=None,
        sub_counts=None,
    )
    main_msg = cast(AsyncMock, coord._main_msg)
    main_msg.repost_main.side_effect = TelegramBadRequest(
        method=AsyncMock(), message="boom"
    )

    with capture_logs() as logs:
        await coord.switch_tab(tid, target="potential")
        await drain_pending_potential_tab_renders()
        await asyncio.sleep(0)  # flush the task's done-callback

    failures = [e for e in logs if e["event"] == "potential_tab_render_failed"]
    assert len(failures) == 1
    assert failures[0]["log_level"] == "error"


async def test_switch_to_potential_allowed_when_on_obzvon_list(
    trainee_session: RedisTraineeSession,
    pot_session: RedisPotentialSession,
) -> None:
    tid = 42
    await trainee_session.save_active_tab(tid, "obzvon")
    await trainee_session.save_main_msg_id(tid, 999)
    await pot_session.save_ui_state(
        tid, page=1, filter_key=None, opened_contact_id=None
    )
    coord = _coord(trainee_session=trainee_session, pot_session=pot_session)
    cast(AsyncMock, coord._list_fetcher).fetch_page.return_value = AsyncMock(
        rows=(),
        page=1,
        total_pages=0,
        total=0,
        filter=None,
        counts={},
        total_unfiltered=None,
        prev_neighbour_row=None,
        next_neighbour_row=None,
        search_query=None,
        sub_filter=None,
        sub_counts=None,
    )

    result = await coord.switch_tab(tid, target="potential")

    assert result.popup_text is None
    assert result.already_active is False
