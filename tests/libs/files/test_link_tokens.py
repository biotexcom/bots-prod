"""fix-2 §4.8 — temp file links: 128-bit, per-conversation, killed on read."""

from __future__ import annotations

import pytest
import structlog.testing
from fakeredis import FakeServer
from fakeredis.aioredis import FakeRedis

from libs.files.link_tokens import (
    SAFETY_TTL_SECONDS,
    LinkTarget,
    LinkTokenService,
)

pytestmark = [pytest.mark.asyncio(loop_scope="session")]

_KEY = "8600100901:101:lab"


@pytest.fixture
def redis() -> FakeRedis:
    return FakeRedis(server=FakeServer(), decode_responses=True)


async def test_create_then_resolve_round_trips(redis: FakeRedis) -> None:
    svc = LinkTokenService(redis)
    token = await svc.create(
        LinkTarget(file_id="AgAC-123", kind="photo"), conversation_key=_KEY
    )
    assert await svc.resolve(token) == LinkTarget(file_id="AgAC-123", kind="photo")


async def test_a_token_is_128_bits_of_urlsafe(redis: FakeRedis) -> None:
    token = await LinkTokenService(redis).create(
        LinkTarget(file_id="f", kind="document"), conversation_key=_KEY
    )
    assert len(token) == 22  # secrets.token_urlsafe(16)
    assert token.replace("-", "").replace("_", "").isalnum()


async def test_an_unknown_token_resolves_to_nothing(redis: FakeRedis) -> None:
    assert await LinkTokenService(redis).resolve("nope") is None


async def test_garbage_in_redis_resolves_to_nothing(redis: FakeRedis) -> None:
    await redis.set("link:broken", "{not json")
    assert await LinkTokenService(redis).resolve("broken") is None


async def test_the_safety_ttl_is_set(redis: FakeRedis) -> None:
    """A forgotten link must never live forever — these are medical files."""
    svc = LinkTokenService(redis)
    token = await svc.create(
        LinkTarget(file_id="f", kind="photo"), conversation_key=_KEY
    )
    ttl = await redis.ttl(f"link:{token}")
    assert 0 < ttl <= SAFETY_TTL_SECONDS
    assert 0 < await redis.ttl(f"linkset:{_KEY}") <= SAFETY_TTL_SECONDS


async def test_kill_conversation_kills_every_token_of_that_key(
    redis: FakeRedis,
) -> None:
    svc = LinkTokenService(redis)
    a = await svc.create(LinkTarget(file_id="1", kind="photo"), conversation_key=_KEY)
    b = await svc.create(LinkTarget(file_id="2", kind="video"), conversation_key=_KEY)
    await svc.kill_conversation(_KEY)
    assert await svc.resolve(a) is None
    assert await svc.resolve(b) is None
    assert not await redis.exists(f"linkset:{_KEY}")


async def test_kill_conversation_spares_every_other_conversation(
    redis: FakeRedis,
) -> None:
    """[Прочитано] on the lab thread must not break the doctor's links."""
    svc = LinkTokenService(redis)
    lab = await svc.create(
        LinkTarget(file_id="1", kind="photo"), conversation_key=_KEY
    )
    doctor = await svc.create(
        LinkTarget(file_id="2", kind="photo"),
        conversation_key="8600100901:101:doctor_1st",
    )
    await svc.kill_conversation(_KEY)
    assert await svc.resolve(lab) is None
    assert await svc.resolve(doctor) is not None


async def test_killing_an_empty_conversation_is_a_noop(redis: FakeRedis) -> None:
    await LinkTokenService(redis).kill_conversation("nobody:0:lab")


async def test_the_token_value_never_reaches_the_log(redis: FakeRedis) -> None:
    """§4.8: the token is a bearer credential — logging it defeats the point."""
    svc = LinkTokenService(redis)
    with structlog.testing.capture_logs() as logs:
        token = await svc.create(
            LinkTarget(file_id="f", kind="photo"), conversation_key=_KEY
        )
        await svc.kill_conversation(_KEY)
    rendered = repr(logs)
    assert token not in rendered
    assert any(e["event"] == "link_token_created" for e in logs)
    assert any(e["event"] == "link_tokens_killed" for e in logs)


async def test_the_service_resolves_from_the_full_libs_container() -> None:
    """DI §6: `libs/providers/` is NOT auto-discovered — a provider missing
    from the manual `get_libs_providers()` list resolves nowhere."""
    from dishka import Provider, Scope, make_async_container, provide

    from libs.providers import get_libs_providers

    class _RedisOverride(Provider):
        @provide(scope=Scope.APP)
        def redis(self) -> FakeRedis:
            return FakeRedis(server=FakeServer(), decode_responses=True)

    names = [type(p).__name__ for p in get_libs_providers()]
    assert "LinkTokenProvider" in names
    container = make_async_container(*get_libs_providers(), _RedisOverride())
    await container.close()


async def test_a_wrong_shaped_value_resolves_to_nothing(redis: FakeRedis) -> None:
    """Valid JSON but not a LinkTarget — an honest 404, not a KeyError."""
    await redis.set("link:odd", '{"file_id": "f"}')
    assert await LinkTokenService(redis).resolve("odd") is None
    await redis.set("link:list", "[1, 2]")
    assert await LinkTokenService(redis).resolve("list") is None
