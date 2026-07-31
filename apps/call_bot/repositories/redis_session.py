"""RedisTraineeSession — Redis hash for trainee session (batch + UI state).

Key: call:session:{telegram_id}

Fields:
- batch — JSON list of contact IDs (current assigned batch)
- last_contact_id — int, cursor for next batch keyset pagination
- active_tab — "obzvon" | "potential" (S5b, single-chat tab UX)
- main_msg_id — int, id of THE main message the bot keeps editing
- current_contact_id — int, contact id the trainee currently has open in obzvon
    (None = batch list is shown instead of a card)
- anchor_msg_id — int, id of the inline-tab anchor message above main_msg (S5c)

Companion key `call:session:{telegram_id}:cleanup` (LIST):
- cleanup_msg_ids — append-only list of every bot-sent message id, drained
    and batch-deleted on each /start (S5c).

Invariants (S5b):
- `current_contact_id is None` iff the main message shows the batch list.
- `active_tab` is the single source of truth for what the trainee currently sees.

No TTL on the session key — the session lives as long as the trainee is active.
"""

import json
from typing import Final, cast

import structlog
from redis.asyncio import Redis

from libs.templates.main_keyboard import ActiveTab

logger = structlog.get_logger(__name__)

_KEY_PREFIX: Final[str] = "call:session"

# Locked against ActiveTab Literal by test_active_tab_source_of_truth_drift_lock.
_VALID_ACTIVE_TABS: Final[frozenset[str]] = frozenset({"obzvon", "potential", "qa"})

# S5c field constants — using Final[str] makes the field-name contract explicit.
_ANCHOR_FIELD: Final[str] = "anchor_msg_id"
_LEGACY_ANCHOR_FIELD: Final[str] = "keyboard_anchor_msg_id"  # one-shot drain
_LAST_START_FIELD: Final[str] = "last_start_msg_id"  # /start user-message id
_ADDING_CONTACT_FIELD: Final[str] = (
    "adding_contact"  # "1" while add-contact flow is active
)
_LANG_FIELD: Final[str] = "lang"  # the trainee's UI language, written on /start
_DEFAULT_LANG: Final[str] = "ru"
_VALID_LANGS: Final[frozenset[str]] = frozenset({"ru", "uz"})


def _parse_tab(raw: str | None, telegram_id: int) -> ActiveTab | None:
    """Validate Redis-stored tab value; warn + return None on corruption."""
    if raw is None:
        return None
    if raw not in _VALID_ACTIVE_TABS:
        logger.warning("active_tab_invalid", telegram_id=telegram_id, raw=raw)
        return None
    return cast(ActiveTab, raw)


class RedisTraineeSession:
    """Redis hash store for trainee session data."""

    __slots__ = ("_redis",)

    def __init__(self, redis: Redis) -> None:
        self._redis = redis

    def _key(self, telegram_id: int) -> str:
        return f"{_KEY_PREFIX}:{telegram_id}"

    def _cleanup_key(self, telegram_id: int) -> str:
        return f"{_KEY_PREFIX}:{telegram_id}:cleanup"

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

    async def save_batch_ad_fresh(self, telegram_id: int, fresh_ids: list[int]) -> None:
        """Persist the set of fresh-ad contact ids in the current batch (AD3)."""
        await self._redis.hset(  # type: ignore[misc]
            self._key(telegram_id), "batch_ad_fresh", json.dumps(fresh_ids)
        )

    async def get_batch_ad_fresh(self, telegram_id: int) -> set[int]:
        raw: str | None = await self._redis.hget(  # type: ignore[misc]
            self._key(telegram_id), "batch_ad_fresh"
        )
        if raw is None:
            return set()
        return set(json.loads(raw))

    async def get_last_contact_id(self, telegram_id: int) -> int | None:
        """Get last_contact_id for next batch pagination."""
        raw: str | None = await self._redis.hget(
            self._key(telegram_id), "last_contact_id"
        )  # type: ignore[misc]
        return int(raw) if raw is not None else None

    # ---- S5b: active-tab + main-message + current-contact + keyboard anchor ----

    async def save_active_tab(self, telegram_id: int, tab: ActiveTab) -> None:
        await self._redis.hset(self._key(telegram_id), "active_tab", tab)  # type: ignore[misc]
        logger.debug("active_tab_saved", telegram_id=telegram_id, tab=tab)

    async def get_active_tab(self, telegram_id: int) -> ActiveTab | None:
        raw: str | None = await self._redis.hget(self._key(telegram_id), "active_tab")  # type: ignore[misc]
        return _parse_tab(raw, telegram_id)

    async def save_lang(self, telegram_id: int, lang: str) -> None:
        """Remember this trainee's UI language (written on every /start)."""
        await self._redis.hset(self._key(telegram_id), _LANG_FIELD, lang)  # type: ignore[misc]
        logger.debug("session_lang_saved", telegram_id=telegram_id, lang=lang)

    async def get_lang(self, telegram_id: int) -> str:
        """`ru` | `uz`; `ru` for a session that predates this field.

        Read when rendering FOR this trainee from ANOTHER manager's request —
        `_lang_var` is a ContextVar and would carry the requester's language.
        """
        raw: str | None = await self._redis.hget(self._key(telegram_id), _LANG_FIELD)  # type: ignore[misc]
        if raw in _VALID_LANGS:
            return raw
        return _DEFAULT_LANG

    async def save_main_msg_id(self, telegram_id: int, msg_id: int) -> None:
        """Save the message_id of THE main editable message (S5b)."""
        await self._redis.hset(self._key(telegram_id), "main_msg_id", str(msg_id))  # type: ignore[misc]
        logger.debug("main_msg_id_saved", telegram_id=telegram_id, msg_id=msg_id)

    async def get_main_msg_id(self, telegram_id: int) -> int | None:
        raw: str | None = await self._redis.hget(self._key(telegram_id), "main_msg_id")  # type: ignore[misc]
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

    async def save_adding_contact(self, telegram_id: int, active: bool) -> None:
        """Set (active=True) or clear (active=False) the add-contact-flow flag.

        Stored as the string "1" when active; the field is deleted when cleared,
        so `get_adding_contact` returns False for both "never set" and "cleared".
        """
        key = self._key(telegram_id)
        if active:
            await self._redis.hset(key, _ADDING_CONTACT_FIELD, "1")  # type: ignore[misc]
        else:
            await self._redis.hdel(key, _ADDING_CONTACT_FIELD)  # type: ignore[misc]
        logger.debug(
            "adding_contact_saved",
            telegram_id=telegram_id,
            active=active,
        )

    async def get_adding_contact(self, telegram_id: int) -> bool:
        raw: str | None = await self._redis.hget(
            self._key(telegram_id), _ADDING_CONTACT_FIELD
        )  # type: ignore[misc]
        return raw == "1"

    async def save_anchor_msg_id(self, telegram_id: int, msg_id: int) -> None:
        """Track the inline-tab anchor message id (S5c)."""
        await self._redis.hset(  # type: ignore[misc]
            self._key(telegram_id), _ANCHOR_FIELD, str(msg_id)
        )
        logger.debug("anchor_msg_id_saved", telegram_id=telegram_id, msg_id=msg_id)

    async def get_anchor_msg_id(self, telegram_id: int) -> int | None:
        raw: str | None = await self._redis.hget(self._key(telegram_id), _ANCHOR_FIELD)  # type: ignore[misc]
        return int(raw) if raw is not None else None

    async def track_cleanup_msg_id(self, telegram_id: int, msg_id: int) -> None:
        """Append a bot-sent message id for /start batch-delete (S5c)."""
        await self._redis.rpush(self._cleanup_key(telegram_id), msg_id)  # type: ignore[misc]
        logger.debug(
            "cleanup_msg_id_tracked",
            telegram_id=telegram_id,
            msg_id=msg_id,
        )

    async def get_cleanup_msg_ids(self, telegram_id: int) -> list[int]:
        raw: list[str] = await self._redis.lrange(  # type: ignore[misc]
            self._cleanup_key(telegram_id),
            0,
            -1,
        )
        return [int(v) for v in raw]

    async def clear_cleanup_msg_ids(self, telegram_id: int) -> None:
        await self._redis.unlink(self._cleanup_key(telegram_id))
        logger.debug("cleanup_msg_ids_cleared", telegram_id=telegram_id)

    async def save_last_start_msg_id(self, telegram_id: int, msg_id: int) -> None:
        """Track the trainee's most recent /start message id so the NEXT /start
        can delete it from the chat (single field — overwrite, no accumulation)."""
        await self._redis.hset(  # type: ignore[misc]
            self._key(telegram_id), _LAST_START_FIELD, str(msg_id)
        )

    async def get_last_start_msg_id(self, telegram_id: int) -> int | None:
        raw: str | None = await self._redis.hget(  # type: ignore[misc]
            self._key(telegram_id), _LAST_START_FIELD
        )
        return int(raw) if raw is not None else None

    async def drain_legacy_keyboard_anchor(self, telegram_id: int) -> int | None:
        """One-shot S5b → S5c migration: read old anchor id and delete atomically."""
        key = self._key(telegram_id)
        async with self._redis.pipeline(transaction=True) as pipe:
            pipe.hget(key, _LEGACY_ANCHOR_FIELD)
            pipe.hdel(key, _LEGACY_ANCHOR_FIELD)
            raw, _deleted = await pipe.execute()
        return int(raw) if raw is not None else None

    async def get_active_tab_and_current_contact(
        self, telegram_id: int
    ) -> tuple[ActiveTab | None, int | None]:
        """Single HMGET used by webhook to decide whether to render."""
        raw = await self._redis.hmget(  # type: ignore[misc]
            self._key(telegram_id), ["active_tab", "current_contact_id"]
        )
        tab_raw, contact_raw = raw[0], raw[1]
        tab = _parse_tab(tab_raw, telegram_id)
        contact_id = int(contact_raw) if contact_raw is not None else None
        return tab, contact_id

    # ---- housekeeping ----

    async def clear_batch(self, telegram_id: int) -> None:
        """Clear the `batch` field only. All other session fields are preserved."""
        await self._redis.hdel(self._key(telegram_id), "batch", "batch_ad_fresh")  # type: ignore[misc]
        logger.info("batch_cleared", telegram_id=telegram_id)

    async def reset(self, telegram_id: int) -> None:
        """Delete all session data for a trainee."""
        await self._redis.unlink(self._key(telegram_id))
        logger.info("session_reset", telegram_id=telegram_id)
