"""Temporary file links for the conversation thread (fix-2 design §4.8).

A thread renders its files as WORD-links («📎 фото 1  📎 фото 2  🎥 видео»)
pointing at `GET /files/{token}` on our own domain. This service is the token
half: it maps an unguessable token to `{file_id, kind}` in Redis and can kill
every token of one conversation at once, which is what [Прочитано] does.

Security posture (grill §5.3, all five mitigations): the token is 128-bit
random and carries no PII; it dies with the conversation; a safety TTL means a
forgotten link never lives forever (these are MEDICAL files); the token VALUE is
never logged; the endpoint adds `no-store` and a rate limit.
"""

from __future__ import annotations

import json
import secrets
from dataclasses import dataclass
from typing import Any, cast

import structlog
from redis.asyncio import Redis

logger = structlog.get_logger(__name__)

# Design §4.8: the conversation's [Прочитано] is the real end of a link's life;
# this is only the back-stop for a thread nobody ever reads.
SAFETY_TTL_SECONDS = 7 * 24 * 3600

_TOKEN_BYTES = 16  # secrets.token_urlsafe(16) → 22 chars, 128 bits


def _token_key(token: str) -> str:
    return f"link:{token}"


def _set_key(conversation_key: str) -> str:
    return f"linkset:{conversation_key}"


@dataclass(frozen=True, slots=True)
class LinkTarget:
    """What a link token resolves to."""

    file_id: str
    kind: str  # "photo" | "video" | "document"


class LinkTokenService:
    """Mint, resolve and mass-kill the thread's temporary file links."""

    __slots__ = ("_redis",)

    def __init__(self, redis: Redis) -> None:
        self._redis = redis

    async def create(self, target: LinkTarget, *, conversation_key: str) -> str:
        """Mint a token for `target`, registered under its conversation.

        `conversation_key` is `"{tid}:{contact_id}:{performer}"`, or
        `"{tid}:general:{performer}"` for a girl-less thread — whatever
        `kill_conversation` will later be called with.
        """
        token = secrets.token_urlsafe(_TOKEN_BYTES)
        payload = json.dumps({"file_id": target.file_id, "kind": target.kind})
        async with self._redis.pipeline(transaction=False) as pipe:
            pipe.set(_token_key(token), payload, ex=SAFETY_TTL_SECONDS)
            pipe.sadd(_set_key(conversation_key), token)
            pipe.expire(_set_key(conversation_key), SAFETY_TTL_SECONDS)
            await pipe.execute()
        # The token VALUE is a bearer credential — never logged (§4.8).
        logger.info(
            "link_token_created",
            conversation_key=conversation_key,
            kind=target.kind,
        )
        return token

    async def resolve(self, token: str) -> LinkTarget | None:
        """The token's target, or None when it is unknown, expired or killed."""
        raw = await self._redis.get(_token_key(token))
        if raw is None:
            return None
        # Only the PARSE is guarded: `json.loads` reports invalid input by
        # raising, and there is no way to check validity without parsing. The
        # shape check below is a plain condition — catching KeyError/TypeError
        # here would by-catch a real bug from anywhere inside the block.
        try:
            data = json.loads(raw)
        except ValueError:
            logger.warning("link_token_unreadable", reason="not_json")
            return None
        if not isinstance(data, dict) or {"file_id", "kind"} - data.keys():
            logger.warning("link_token_unreadable", reason="wrong_shape")
            return None
        return LinkTarget(file_id=str(data["file_id"]), kind=str(data["kind"]))

    async def kill_conversation(self, conversation_key: str) -> None:
        """Kill every token of one conversation — what [Прочитано] does."""
        set_key = _set_key(conversation_key)
        # redis-py types the async `smembers` as a sync/async union; the
        # asyncio client always returns the awaitable half.
        tokens = cast("set[str]", await cast("Any", self._redis.smembers(set_key)))
        keys = [_token_key(str(t)) for t in tokens]
        if keys:
            # UNLINK, never DEL (redis-patterns §5): freeing a big set blocks.
            await self._redis.unlink(*keys)
        await self._redis.unlink(set_key)
        logger.info(
            "link_tokens_killed",
            conversation_key=conversation_key,
            killed=len(keys),
        )
