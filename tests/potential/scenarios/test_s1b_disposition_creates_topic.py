"""Scenario test: disposition → ensure_potential_topic → /start renders empty list.

Uses unit-level wiring (real services + fakeredis) rather than full E2E
Dispatcher + DB, to keep the scenario runtime fast and isolate from
the xdist-grouped call_bot_db suite.
"""

from __future__ import annotations

from unittest.mock import AsyncMock

import pytest
from fakeredis.aioredis import FakeRedis

from call_bot.repositories.redis_session import RedisTraineeSession
from call_bot.services.call_topic_service import CallTopicService
from call_bot.services.disposition_service import DispositionService
from potential.features.potential_pipeline.render.empty_list import (
    render_empty_list,
)
from potential.features.potential_pipeline.templates import EmptyListTemplates
from potential.repositories.redis_potential_session import RedisPotentialSession
from potential.services.topic_service import PotentialTopicService


@pytest.fixture
async def redis() -> FakeRedis:
    return FakeRedis(decode_responses=True)


@pytest.fixture
def bot() -> AsyncMock:
    bot = AsyncMock()

    async def _send(*, chat_id, text, message_thread_id=None, **kwargs):
        resp = AsyncMock()
        resp.message_id = 5001
        return resp

    bot.send_message.side_effect = _send
    return bot


async def test_full_scenario_disposition_to_empty_list(
    redis: FakeRedis,
    bot: AsyncMock,
) -> None:
    # 1. Session + services wired with fakeredis.
    pot_session = RedisPotentialSession(redis)
    call_session = RedisTraineeSession(redis)
    topics_api = AsyncMock()
    topics_api.create_topic.return_value = 8888  # potential thread_id

    potential_service = PotentialTopicService(
        bot=bot,
        session=pot_session,
        topics=topics_api,
    )
    call_service = CallTopicService(
        bot=bot,
        trainee_session=call_session,
        topics=topics_api,
    )

    # 2. Trainee saves wants_program disposition in 📞 Обзвон.
    repo = AsyncMock()
    disposition_service = DispositionService(
        repo=repo,
        potential_topic=potential_service,
    )
    await disposition_service.apply_disposition(
        contact_id=1,
        disposition="wants_program",
        telegram_id=42,
        unitalk_state="ANSWER",
        seconds_talk=42,
        cause=16,
    )

    # 3. Potential topic was created and cached.
    assert await pot_session.get_thread_id(42) == 8888
    topics_api.create_topic.assert_awaited()

    # 4. Trainee sends /start inside the ⭐ Потенциальные topic.
    #    Render empty-list directly (matches handler behaviour).
    await render_empty_list(
        bot,
        telegram_id=42,
        thread_id=8888,
        session=pot_session,
    )

    # 5. Placeholder text was sent into thread_id=8888.
    last_call = bot.send_message.call_args
    assert last_call.kwargs["chat_id"] == 42
    assert last_call.kwargs["message_thread_id"] == 8888
    assert EmptyListTemplates.no_candidates_yet() in last_call.kwargs["text"]

    # 6. msg_id cached for future updates.
    assert await pot_session.get_msg_id(42) == 5001

    # 7. Call topic service also works independently (smoke) — ensure_call_topic
    #    creates and caches the Обзвон thread_id.
    topics_api.create_topic.return_value = 7777
    topics_api.create_topic.reset_mock()
    assert await call_service.ensure_call_topic(42) == 7777
    assert await call_session.get_call_topic_thread_id(42) == 7777
