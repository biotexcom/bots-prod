"""Behavioural lock for `main._build_open_contact_resolver`.

This closure is the entire production mechanism that decides which contact every
captured behavioural event is attributed to. A regression (wrong tab literal,
wrong key, swapped sessions, or — as once shipped — a bytes-mode Redis client
that fails every str-keyed parse) silently misattributes or drops `contact_id`
on 100% of prod events while the rest of the suite stays green.

Each branch is exercised against a `decode_responses=True` FakeRedis seeded via
the real session writers — the same canonical client production now injects.
"""

import pytest
from fakeredis import FakeServer
from fakeredis.aioredis import FakeRedis

from apps.call_bot.repositories.redis_session import RedisTraineeSession
from apps.potential.repositories.redis_potential_session import RedisPotentialSession
from main import _build_open_contact_resolver


@pytest.fixture
def redis() -> FakeRedis:
    return FakeRedis(server=FakeServer(), decode_responses=True)


async def test_none_redis_returns_no_resolver() -> None:
    assert _build_open_contact_resolver(None) is None


async def test_obzvon_tab_resolves_current_contact(redis: FakeRedis) -> None:
    trainee = RedisTraineeSession(redis)
    await trainee.save_active_tab(7, "obzvon")
    await trainee.save_current_contact_id(7, 55)

    resolve = _build_open_contact_resolver(redis)
    assert resolve is not None
    assert await resolve(7) == 55


async def test_potential_tab_resolves_opened_contact(redis: FakeRedis) -> None:
    trainee = RedisTraineeSession(redis)
    potential = RedisPotentialSession(redis)
    await trainee.save_active_tab(7, "potential")
    await potential.save_ui_state(7, page=0, filter_key=None, opened_contact_id=88)

    resolve = _build_open_contact_resolver(redis)
    assert resolve is not None
    assert await resolve(7) == 88


async def test_no_active_tab_resolves_none(redis: FakeRedis) -> None:
    resolve = _build_open_contact_resolver(redis)
    assert resolve is not None
    assert await resolve(7) is None


async def test_obzvon_tab_without_open_card_resolves_none(redis: FakeRedis) -> None:
    trainee = RedisTraineeSession(redis)
    await trainee.save_active_tab(7, "obzvon")  # tab active, but no card opened

    resolve = _build_open_contact_resolver(redis)
    assert resolve is not None
    assert await resolve(7) is None
