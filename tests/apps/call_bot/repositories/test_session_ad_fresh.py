"""RedisTraineeSession stores/reads the fresh-ad id set."""

import fakeredis.aioredis
import pytest

from apps.call_bot.repositories.redis_session import RedisTraineeSession

# The repositories-dir conftest applies an autouse `_with_clean_db` (cleanup_pg)
# to EVERY test here, including this fakeredis-only one. cleanup_pg wipes the
# shared Postgres pool, so this module MUST join the call_bot_db xdist group —
# otherwise it runs on a separate worker and its cleanup races real DB tests.
pytestmark = pytest.mark.xdist_group("call_bot_db")


async def test_save_and_get_batch_ad_fresh() -> None:
    redis = fakeredis.aioredis.FakeRedis(decode_responses=True)
    session = RedisTraineeSession(redis)

    await session.save_batch_ad_fresh(1, [10, 999])
    assert await session.get_batch_ad_fresh(1) == {10, 999}


async def test_get_batch_ad_fresh_empty() -> None:
    redis = fakeredis.aioredis.FakeRedis(decode_responses=True)
    session = RedisTraineeSession(redis)
    assert await session.get_batch_ad_fresh(2) == set()
