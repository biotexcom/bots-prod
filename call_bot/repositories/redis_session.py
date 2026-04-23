"""RedisTraineeSession — Redis hash for trainee session (batch + UI state).

Key: call:session:{telegram_id}

Fields:
- batch — JSON list of contact IDs (current assigned batch)
- last_contact_id — int, cursor for next batch keyset pagination
- active_tab — "obzvon" | "potential" (S5b, single-chat tab UX)
- main_msg_id — int, id of THE main message the bot keeps editing
- current_contact_id — int, contact id the trainee currently has open in obzvon
    (None = batch list is shown instead of a card)
- keyboard_anchor_msg_id — int, id of the last ReplyKeyboard-carrying message,
    so the next tab-switch can delete it.

Invariants (S5b):
- `current_contact_id is None` iff the main message shows the batch list.
- `active_tab` is the single source of truth for what the trainee currently sees.

No TTL on the session key — the session lives as long as the trainee is active.
"""

import json
from typing import Final, Literal, cast

import structlog
from redis.asyncio import Redis

logger = structlog.get_logger(__name__)

_KEY_PREFIX = "call:session"

# Stored in Redis as plain strings. Keep in sync with libs.templates.main_keyboard.ActiveTab.
_VALID_ACTIVE_TABS: Final[frozenset[str]] = frozenset({"obzvon", "potential"})


class RedisTraineeSession:
    """Redis hash store for trainee session data."""

    __slots__ = ("_redis",)

    def __init__(self, redis: Redis) -> None:
        self._redis = redis

    def _key(self, telegram_id: int) -> str:
        return f"{_KEY_PREFIX}:{telegram_id}"

    async def save_batch(
        self,
        telegram_id: int,
        batch: list[int],
        last_contact_id: int,
    ) -> None:
        """Save batch of contact IDs and last_contact_id to Redis."""
        key = self._key(telegram_id)
        async with self._redis.pipeline(transaction=False) as pipe:
            pipe.hset(
                key,
                mapping={
                    "batch": json.dumps(batch),
                    "last_contact_id": str(last_contact_id),
                },
            )
            await pipe.execute()
        logger.debug(
            "batch_saved",
            telegram_id=telegram_id,
            batch_size=len(batch),
            last_contact_id=last_contact_id,
        )

    async def get_batch(self, telegram_id: int) -> list[int] | None:
        """Get batch of contact IDs from Redis. Returns None if no batch stored."""
        key = self._key(telegram_id)
        raw: str | None = await self._redis.hget(key, "batch")  # type: ignore[misc]
        if raw is None:
            return None
        return json.loads(raw)  # type: ignore[no-any-return]

    async def get_last_contact_id(self, telegram_id: int) -> int | None:
        """Get last_contact_id for next batch pagination."""
        raw: str | None = await self._redis.hget(
            self._key(telegram_id), "last_contact_id"
        )  # type: ignore[misc]
        return int(raw) if raw is not None else None

    # ---- S5b: active-tab + main-message + current-contact + keyboard anchor ----

    async def save_active_tab(
        self, telegram_id: int, tab: Literal["obzvon", "potential"]
    ) -> None:
        await self._redis.hset(self._key(telegram_id), "active_tab", tab)  # type: ignore[misc]
        logger.debug("active_tab_saved", telegram_id=telegram_id, tab=tab)

    async def get_active_tab(
        self, telegram_id: int
    ) -> Literal["obzvon", "potential"] | None:
        raw: str | None = await self._redis.hget(
            self._key(telegram_id), "active_tab"
        )  # type: ignore[misc]
        if raw is None:
            return None
        if raw not in _VALID_ACTIVE_TABS:
            logger.warning("active_tab_invalid", telegram_id=telegram_id, raw=raw)
            return None
        return cast(Literal["obzvon", "potential"], raw)

    async def save_main_msg_id(self, telegram_id: int, msg_id: int) -> None:
        """Save the message_id of THE main editable message (S5b)."""
        await self._redis.hset(self._key(telegram_id), "main_msg_id", str(msg_id))  # type: ignore[misc]
        logger.debug("main_msg_id_saved", telegram_id=telegram_id, msg_id=msg_id)

    async def get_main_msg_id(self, telegram_id: int) -> int | None:
        raw: str | None = await self._redis.hget(
            self._key(telegram_id), "main_msg_id"
        )  # type: ignore[misc]
        return int(raw) if raw is not None else None

    async def save_current_contact_id(
        self, telegram_id: int, contact_id: int | None
    ) -> None:
        """Set (or clear) the contact id the trainee currently has open in obzvon."""
        key = self._key(telegram_id)
        if contact_id is None:
            await self._redis.hdel(key, "current_contact_id")  # type: ignore[misc]
        else:
            await self._redis.hset(key, "current_contact_id", str(contact_id))  # type: ignore[misc]
        logger.debug(
            "current_contact_id_saved",
            telegram_id=telegram_id,
            contact_id=contact_id,
        )

    async def get_current_contact_id(self, telegram_id: int) -> int | None:
        raw: str | None = await self._redis.hget(
            self._key(telegram_id), "current_contact_id"
        )  # type: ignore[misc]
        return int(raw) if raw is not None else None

    async def save_keyboard_anchor_msg_id(
        self, telegram_id: int, msg_id: int
    ) -> None:
        """Track the last keyboard-anchor message so the next tab-switch can delete it."""
        await self._redis.hset(  # type: ignore[misc]
            self._key(telegram_id), "keyboard_anchor_msg_id", str(msg_id)
        )
        logger.debug("keyboard_anchor_saved", telegram_id=telegram_id, msg_id=msg_id)

    async def get_keyboard_anchor_msg_id(self, telegram_id: int) -> int | None:
        raw: str | None = await self._redis.hget(
            self._key(telegram_id), "keyboard_anchor_msg_id"
        )  # type: ignore[misc]
        return int(raw) if raw is not None else None

    async def get_active_tab_and_current_contact(
        self, telegram_id: int
    ) -> tuple[Literal["obzvon", "potential"] | None, int | None]:
        """Single HMGET used by webhook to decide whether to render."""
        raw = await self._redis.hmget(  # type: ignore[misc]
            self._key(telegram_id), ["active_tab", "current_contact_id"]
        )
        tab_raw, contact_raw = raw[0], raw[1]
        tab: Literal["obzvon", "potential"] | None
        if tab_raw is None or tab_raw not in _VALID_ACTIVE_TABS:
            tab = None
        else:
            tab = cast(Literal["obzvon", "potential"], tab_raw)
        contact_id = int(contact_raw) if contact_raw is not None else None
        return tab, contact_id

    # ---- housekeeping ----

    async def reset_keep_cursor(self, telegram_id: int) -> None:
        """Reset session but preserve last_contact_id, active_tab, main_msg_id,
        current_contact_id, keyboard_anchor_msg_id."""
        await self._redis.hdel(self._key(telegram_id), "batch")  # type: ignore[misc,no-untyped-call]
        logger.info("session_reset_keep_cursor", telegram_id=telegram_id)

    async def reset(self, telegram_id: int) -> None:
        """Delete all session data for a trainee."""
        await self._redis.unlink(self._key(telegram_id))
        logger.info("session_reset", telegram_id=telegram_id)
