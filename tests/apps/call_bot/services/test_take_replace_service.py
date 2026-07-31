"""Take-and-replace: the previous holder loses her, silently, and is topped up."""

from __future__ import annotations

from datetime import UTC, datetime
from unittest.mock import AsyncMock, patch

import pytest
import pytest_asyncio
from fakeredis import FakeServer
from fakeredis.aioredis import FakeRedis

from apps.call_bot.models.contact import Contact
from apps.call_bot.repositories.protocols import ContactBatchReader
from apps.call_bot.repositories.redis_call_state import RedisCallState
from apps.call_bot.repositories.redis_session import RedisTraineeSession
from apps.call_bot.services.take_replace_service import (
    TakeReplaceService,
    drain_pending_take_replace,
    fire_and_forget_take_replace,
)
from libs.core.config import CallBotConfig, Settings
from libs.core.i18n import _lang_var

HOLDER = 555
TAKEN = 42

pytestmark = [pytest.mark.asyncio(loop_scope="function")]


@pytest_asyncio.fixture
async def redis() -> FakeRedis:
    return FakeRedis(server=FakeServer(), decode_responses=True)


@pytest_asyncio.fixture
async def session(redis: FakeRedis) -> RedisTraineeSession:
    return RedisTraineeSession(redis)


def _contact(cid: int) -> Contact:
    now = datetime(2026, 7, 1, tzinfo=UTC)
    return Contact(
        id=cid,
        name="X",
        status="assigned",
        assigned_to=HOLDER,
        created_at=now,
        updated_at=now,
    )


def _settings() -> Settings:
    return Settings(call=CallBotConfig(webapp_url="https://example.test"))


def _service(
    session: RedisTraineeSession,
    redis: FakeRedis,
    *,
    picked: list[list[Contact]] | None = None,
) -> tuple[TakeReplaceService, AsyncMock]:
    batch = AsyncMock(spec=ContactBatchReader)
    # Padded: the top-up may call assign_batch twice (cursor, then wrap to 0).
    batch.assign_batch.side_effect = [*(picked or []), [], []]
    service = TakeReplaceService(
        session=session,
        redis=redis,
        batch=batch,
        call_state=AsyncMock(spec=RedisCallState),
        bot=AsyncMock(),
        settings=_settings(),
    )
    return service, batch


class TestStrip:
    async def test_the_taken_girl_leaves_the_holders_batch(
        self, session: RedisTraineeSession, redis: FakeRedis
    ) -> None:
        await session.save_batch(HOLDER, [1, TAKEN, 3], 3)
        service, _ = _service(session, redis)

        await service.run(HOLDER, TAKEN)

        assert await session.get_batch(HOLDER) == [1, 3]

    async def test_strip_now_is_awaited_before_it_returns(
        self, session: RedisTraineeSession, redis: FakeRedis
    ) -> None:
        await session.save_batch(HOLDER, [1, TAKEN], 2)
        service, _ = _service(session, redis)

        await service.strip_now(HOLDER, TAKEN)

        assert await session.get_batch(HOLDER) == [1]

    async def test_an_open_card_of_her_is_closed(
        self, session: RedisTraineeSession, redis: FakeRedis
    ) -> None:
        # Otherwise behaviour capture keeps stamping her id onto his events.
        await session.save_batch(HOLDER, [TAKEN], 1)
        await session.save_current_contact_id(HOLDER, TAKEN)
        service, _ = _service(session, redis)

        await service.run(HOLDER, TAKEN)

        assert await session.get_current_contact_id(HOLDER) is None

    async def test_an_open_card_of_somebody_else_is_left_alone(
        self, session: RedisTraineeSession, redis: FakeRedis
    ) -> None:
        await session.save_batch(HOLDER, [TAKEN, 7], 7)
        await session.save_current_contact_id(HOLDER, 7)
        service, _ = _service(session, redis)

        await service.run(HOLDER, TAKEN)

        assert await session.get_current_contact_id(HOLDER) == 7


class TestTopUp:
    async def test_one_fresh_card_is_dealt_and_the_cursor_advances(
        self, session: RedisTraineeSession, redis: FakeRedis
    ) -> None:
        await session.save_batch(HOLDER, [1, TAKEN], 42)
        service, batch = _service(session, redis, picked=[[_contact(99)]])

        await service.run(HOLDER, TAKEN)

        assert await session.get_batch(HOLDER) == [1, 99]
        assert await session.get_last_contact_id(HOLDER) == 99
        batch.assign_batch.assert_awaited_once_with(HOLDER, 1, 42)

    async def test_an_empty_pick_retries_from_the_start_of_the_queue(
        self, session: RedisTraineeSession, redis: FakeRedis
    ) -> None:
        await session.save_batch(HOLDER, [TAKEN], 42)
        service, batch = _service(session, redis, picked=[[], [_contact(7)]])

        await service.run(HOLDER, TAKEN)

        assert [c.args for c in batch.assign_batch.await_args_list] == [
            (HOLDER, 1, 42),
            (HOLDER, 1, 0),
        ]
        assert await session.get_batch(HOLDER) == [7]

    async def test_an_exhausted_queue_leaves_the_list_shorter_without_error(
        self, session: RedisTraineeSession, redis: FakeRedis
    ) -> None:
        await session.save_batch(HOLDER, [1, TAKEN], 42)
        service, _ = _service(session, redis, picked=[[], []])

        await service.run(HOLDER, TAKEN)

        assert await session.get_batch(HOLDER) == [1]

    async def test_a_full_list_is_not_topped_up(
        self, session: RedisTraineeSession, redis: FakeRedis
    ) -> None:
        # She was not in his batch at all (a stale copy elsewhere) — his list is
        # already BATCH_SIZE long, so nothing is dealt.
        await session.save_batch(HOLDER, list(range(1, 11)), 10)
        service, batch = _service(session, redis)

        await service.run(HOLDER, 999)

        batch.assign_batch.assert_not_awaited()

    async def test_a_full_list_including_the_taken_girl_is_still_topped_up(
        self, session: RedisTraineeSession, redis: FakeRedis
    ) -> None:
        # The routine case: his list is full AND she is in it. The strip runs
        # BEFORE the room check, so her freed slot gets a replacement — the
        # swapped order would wrongly see «no room» and leave the list short.
        await session.save_batch(HOLDER, [*range(1, 10), TAKEN], TAKEN)
        service, batch = _service(session, redis, picked=[[_contact(99)]])

        await service.run(HOLDER, TAKEN)

        batch.assign_batch.assert_awaited()
        final = await session.get_batch(HOLDER)
        assert final is not None
        assert TAKEN not in final
        assert final[-1] == 99
        assert len(final) == 10


class TestRepaintGuards:
    async def _run_with_render(
        self, session: RedisTraineeSession, redis: FakeRedis
    ) -> AsyncMock:
        service, _ = _service(session, redis)
        with patch(
            "apps.call_bot.services.take_replace_service.fire_and_forget_batch_render"
        ) as render:
            await service.run(HOLDER, TAKEN)
        return render

    async def test_repaints_when_he_is_resting_on_the_obzvon_list(
        self, session: RedisTraineeSession, redis: FakeRedis
    ) -> None:
        await session.save_batch(HOLDER, [1, TAKEN], 2)
        await session.save_active_tab(HOLDER, "obzvon")
        await session.save_main_msg_id(HOLDER, 4242)

        render = await self._run_with_render(session, redis)

        render.assert_called_once()

    async def test_does_not_repaint_another_tab(
        self, session: RedisTraineeSession, redis: FakeRedis
    ) -> None:
        await session.save_batch(HOLDER, [1, TAKEN], 2)
        await session.save_active_tab(HOLDER, "potential")
        await session.save_main_msg_id(HOLDER, 4242)

        render = await self._run_with_render(session, redis)

        render.assert_not_called()

    async def test_does_not_repaint_mid_add_flow(
        self, session: RedisTraineeSession, redis: FakeRedis
    ) -> None:
        # Repainting would destroy his «введите номер» prompt.
        await session.save_batch(HOLDER, [1, TAKEN], 2)
        await session.save_active_tab(HOLDER, "obzvon")
        await session.save_main_msg_id(HOLDER, 4242)
        await session.save_adding_contact(HOLDER, True)

        render = await self._run_with_render(session, redis)

        render.assert_not_called()

    async def test_does_not_repaint_while_he_reads_another_card(
        self, session: RedisTraineeSession, redis: FakeRedis
    ) -> None:
        await session.save_batch(HOLDER, [1, TAKEN], 2)
        await session.save_active_tab(HOLDER, "obzvon")
        await session.save_main_msg_id(HOLDER, 4242)
        await session.save_current_contact_id(HOLDER, 7)

        render = await self._run_with_render(session, redis)

        render.assert_not_called()


class TestHolderLanguage:
    async def test_the_repaint_runs_in_the_holders_language(
        self, session: RedisTraineeSession, redis: FakeRedis
    ) -> None:
        await session.save_batch(HOLDER, [1, TAKEN], 2)
        await session.save_active_tab(HOLDER, "obzvon")
        await session.save_main_msg_id(HOLDER, 4242)
        await session.save_lang(HOLDER, "uz")
        service, _ = _service(session, redis)
        seen: list[str] = []

        with patch(
            "apps.call_bot.services.take_replace_service.fire_and_forget_batch_render",
            side_effect=lambda *a, **kw: seen.append(_lang_var.get()),
        ):
            token = _lang_var.set("ru")  # the ADOPTING manager's language
            try:
                await service.run(HOLDER, TAKEN)
            finally:
                _lang_var.reset(token)

        assert seen == ["uz"]

    async def test_a_session_without_the_field_repaints_in_russian(
        self, session: RedisTraineeSession, redis: FakeRedis
    ) -> None:
        await session.save_batch(HOLDER, [1, TAKEN], 2)
        await session.save_active_tab(HOLDER, "obzvon")
        await session.save_main_msg_id(HOLDER, 4242)
        service, _ = _service(session, redis)
        seen: list[str] = []

        with patch(
            "apps.call_bot.services.take_replace_service.fire_and_forget_batch_render",
            side_effect=lambda *a, **kw: seen.append(_lang_var.get()),
        ):
            await service.run(HOLDER, TAKEN)

        assert seen == ["ru"]


class TestSupervision:
    async def test_a_failure_after_the_commit_pages_the_error_topic(
        self, session: RedisTraineeSession, redis: FakeRedis
    ) -> None:
        service = AsyncMock(spec=TakeReplaceService)
        service.run.side_effect = RuntimeError("redis died")

        with patch("apps.call_bot.services.take_replace_service.logger") as log:
            fire_and_forget_take_replace(service, HOLDER, TAKEN)
            await drain_pending_take_replace()

        assert log.error.called
        assert log.error.call_args.args[0] == "take_replace_failed"
