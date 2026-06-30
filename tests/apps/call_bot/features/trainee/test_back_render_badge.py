"""Returning to the list re-attaches the 📱 badge from the persisted set.

handle_on_back rebuilds the batch list after a card view. The fresh-ad id
set persisted in Redis (get_batch_ad_fresh) must reach the batch render so
the 📱 badge survives the round-trip (AD3 regression guard). The tab-switch
path is covered in tests/call_bot/services/test_tab_render_coordinator_block.py;
this covers the back-button path, which is otherwise untested. A real
RedisTraineeSession over fakeredis exercises the genuine save → get roundtrip.
"""

from unittest.mock import AsyncMock, Mock, patch

import fakeredis.aioredis

from apps.call_bot.features.trainee.handlers.batch import handle_on_back
from apps.call_bot.repositories.redis_call_state import RedisCallState
from apps.call_bot.repositories.redis_session import RedisTraineeSession
from apps.call_bot.services.main_message_service import MainMessageService
from libs.core.config import CallBotConfig, Settings


def _settings() -> Settings:
    return Settings(
        bot_token="t",
        database_url="postgresql://localhost/test",
        debug=True,
        call=CallBotConfig(webapp_url="https://example.test/webapp"),
    )


def _session() -> RedisTraineeSession:
    redis = fakeredis.aioredis.FakeRedis(decode_responses=True)
    return RedisTraineeSession(redis)


async def _back(session: RedisTraineeSession, telegram_id: int) -> AsyncMock | Mock:
    call_state = AsyncMock(spec=RedisCallState)
    call_state.get_batch_states.return_value = {}
    gate = AsyncMock()
    gate.is_obzvon_locked.return_value = False
    with patch(
        "apps.call_bot.features.trainee.handlers.batch.fire_and_forget_batch_render"
    ) as mock_render:
        await handle_on_back(
            bot=Mock(),
            telegram_id=telegram_id,
            trainee_session=session,
            call_state=call_state,
            main_msg=AsyncMock(spec=MainMessageService),
            settings=_settings(),
            gate=gate,
        )
    return mock_render


async def test_back_render_threads_persisted_fresh_ad_ids() -> None:
    session = _session()
    telegram_id = 555
    await session.save_batch(telegram_id, [10, 11, 999], 11)
    await session.save_batch_ad_fresh(telegram_id, [999])
    await session.save_main_msg_id(telegram_id, 4242)

    mock_render = await _back(session, telegram_id)

    mock_render.assert_called_once()
    assert mock_render.call_args.kwargs["fresh_ad_ids"] == frozenset({999})


async def test_back_render_empty_fresh_set_when_none_persisted() -> None:
    session = _session()
    telegram_id = 556
    await session.save_batch(telegram_id, [10, 11], 11)
    await session.save_main_msg_id(telegram_id, 4243)

    mock_render = await _back(session, telegram_id)

    mock_render.assert_called_once()
    assert mock_render.call_args.kwargs["fresh_ad_ids"] == frozenset()
