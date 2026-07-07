"""RedisCallState — Redis hash for per-contact call state."""

import json
from typing import Any

import structlog
from redis.asyncio import Redis

from apps.call_bot.models.call_state import ContactState
from apps.call_bot.models.enums import CallError, CallResult

logger = structlog.get_logger(__name__)

_CALL_KEY_PREFIX = "call:state"
_CALLING_KEY_PREFIX = "call:calling"
_CALLING_TTL = 60  # 1 min — safety net for missed webhook (poller removed)


def _parse_call_result(raw: str | None) -> CallResult | None:
    """Parse raw call result string into CallResult enum.

    Returns UNKNOWN for unrecognized values instead of raising ValueError.
    """
    if not raw:
        return None
    try:
        return CallResult(raw)
    except ValueError:
        logger.warning("unknown_call_result", raw_result=raw)
        return CallResult.UNKNOWN


class RedisCallState:
    """Redis hash store for per-contact call state.

    Main hash: trainee:call:{telegram_id}
      {contact_id} → JSON blob with all call fields

    Flag key: trainee:calling:{telegram_id}
      String "1" with short TTL — enables O(1) has_active_call() check.
    """

    __slots__ = ("_redis",)

    def __init__(self, redis: Redis) -> None:
        self._redis = redis

    def _call_key(self, telegram_id: int) -> str:
        return f"{_CALL_KEY_PREFIX}:{telegram_id}"

    def _calling_flag_key(self, telegram_id: int) -> str:
        return f"{_CALLING_KEY_PREFIX}:{telegram_id}"

    async def _get_raw(self, telegram_id: int, contact_id: int) -> dict[str, Any]:
        """Read raw JSON blob for a contact. Returns empty dict if missing."""
        raw: str | None = await self._redis.hget(
            self._call_key(telegram_id), str(contact_id)
        )  # type: ignore[misc]
        if raw is None:
            return {}
        return json.loads(raw)  # type: ignore[no-any-return]

    async def _save_raw(
        self,
        telegram_id: int,
        contact_id: int,
        data: dict[str, Any],
        *,
        set_flag: bool = False,
        clear_flag: bool = False,
    ) -> None:
        """Write JSON blob for a contact with optional flag management."""
        key = self._call_key(telegram_id)
        flag_key = self._calling_flag_key(telegram_id)
        async with self._redis.pipeline(transaction=False) as pipe:
            pipe.hset(key, str(contact_id), json.dumps(data))
            if set_flag:
                pipe.set(flag_key, "1", ex=_CALLING_TTL)
            if clear_flag:
                pipe.delete(flag_key)
            await pipe.execute()

    async def _mutate_fields(
        self,
        telegram_id: int,
        contact_id: int,
        fields: dict[str, Any],
    ) -> None:
        """Read blob → update the given fields → save. Mutate-pattern core

        shared by set_answered / set_disposition / set_pending_disposition;
        preserves every sibling field, no calling-flag change.
        """
        existing = await self._get_raw(telegram_id, contact_id)
        existing.update(fields)
        await self._save_raw(telegram_id, contact_id, existing)

    async def set_calling(
        self,
        telegram_id: int,
        contact_id: int,
        phone: str,
        started_at: float,
        lang: str = "ru",
    ) -> None:
        """Mark a contact as being called."""
        data = {
            "started_at": started_at,
            "phone": phone,
            "result": None,
            "seconds_talk": 0,
            "before_call_error": None,
            "lang": lang,
            "answered": False,
            "disposition": None,
            "pending_disposition": None,
        }
        await self._save_raw(telegram_id, contact_id, data, set_flag=True)
        logger.debug(
            "call_state_calling",
            telegram_id=telegram_id,
            contact_id=contact_id,
        )

    async def set_result(
        self,
        telegram_id: int,
        contact_id: int,
        result: str,
        seconds_talk: int,
        *,
        cause: int | None = None,
    ) -> None:
        """Store call result for a contact. Clears calling flag."""
        existing = await self._get_raw(telegram_id, contact_id)
        data = {
            "started_at": existing.get("started_at"),
            "phone": existing.get("phone"),
            "result": result,
            "seconds_talk": seconds_talk,
            "before_call_error": existing.get("before_call_error"),
            "lang": existing.get("lang", "ru"),
            "cause": cause,
            "answered": existing.get("answered", False),
            "disposition": existing.get("disposition"),
            "pending_disposition": None,
        }
        await self._save_raw(telegram_id, contact_id, data, clear_flag=True)
        logger.info(
            "call_state_result",
            telegram_id=telegram_id,
            contact_id=contact_id,
            result=result,
            cause=cause,
        )

    async def set_error(
        self,
        telegram_id: int,
        contact_id: int,
        error: CallError,
    ) -> None:
        """Store pre-call error. Clears calling flag."""
        existing = await self._get_raw(telegram_id, contact_id)
        data = {
            "started_at": None,
            "phone": existing.get("phone"),
            "result": None,
            "seconds_talk": 0,
            "before_call_error": error.value,
            "lang": existing.get("lang", "ru"),
            "answered": existing.get("answered", False),
            "disposition": existing.get("disposition"),
            "pending_disposition": None,
        }
        await self._save_raw(telegram_id, contact_id, data, clear_flag=True)
        logger.info(
            "call_state_error",
            telegram_id=telegram_id,
            contact_id=contact_id,
            error=error.value,
        )

    async def set_answered(self, telegram_id: int, contact_id: int) -> None:
        """Mark that the contact answered the call (CALL_ANSWER received)."""
        await self._mutate_fields(telegram_id, contact_id, {"answered": True})
        logger.info(
            "call_state_answered",
            telegram_id=telegram_id,
            contact_id=contact_id,
        )

    async def set_disposition(
        self, telegram_id: int, contact_id: int, disposition: str
    ) -> None:
        """Mirror the chosen итог into the call-state blob.

        Mutate-pattern (via _mutate_fields): preserves result/before_call_error/
        phone/etc. The batch list reads готово/colour from this field only — no
        DB read in render. No calling-flag change. Also consumes the pending
        confirm (obzvon-1 §4.5).
        """
        await self._mutate_fields(
            telegram_id,
            contact_id,
            {"disposition": disposition, "pending_disposition": None},
        )
        logger.info(
            "call_state_disposition",
            telegram_id=telegram_id,
            contact_id=contact_id,
            disposition=disposition,
        )

    async def set_pending_disposition(
        self,
        telegram_id: int,
        contact_id: int,
        disposition: str | None,
    ) -> None:
        """Stage (or clear, with None) the итог awaiting confirm (obzvon-1 §G)."""
        await self._mutate_fields(
            telegram_id,
            contact_id,
            {"pending_disposition": disposition},
        )
        logger.info(
            "call_state_pending_disposition",
            telegram_id=telegram_id,
            contact_id=contact_id,
            pending_disposition=disposition,
        )

    async def get_state(self, telegram_id: int, contact_id: int) -> ContactState:
        """Get complete call state for a contact."""
        data = await self._get_raw(telegram_id, contact_id)
        if not data:
            return ContactState()
        return ContactState(
            result=_parse_call_result(data.get("result")),
            seconds_talk=data.get("seconds_talk", 0),
            started_at=data.get("started_at"),
            phone=data.get("phone"),
            before_call_error=(
                CallError(data["before_call_error"])
                if data.get("before_call_error")
                else None
            ),
            lang=data.get("lang", "ru"),
            cause=data.get("cause"),
            answered=data.get("answered", False),
            disposition=data.get("disposition"),
            pending_disposition=data.get("pending_disposition"),
        )

    async def get_batch_states(
        self,
        telegram_id: int,
        contact_ids: list[int],
    ) -> dict[int, ContactState]:
        """Get call states for multiple contacts in a single hmget call."""
        if not contact_ids:
            return {}
        key = self._call_key(telegram_id)
        fields = [str(cid) for cid in contact_ids]
        raw_values: list[str | None] = await self._redis.hmget(  # type: ignore[misc]
            key, fields
        )
        result: dict[int, ContactState] = {}
        for cid, raw in zip(contact_ids, raw_values, strict=True):
            if raw is None:
                result[cid] = ContactState()
                continue
            data = json.loads(raw)
            result[cid] = ContactState(
                result=_parse_call_result(data.get("result")),
                seconds_talk=data.get("seconds_talk", 0),
                started_at=data.get("started_at"),
                phone=data.get("phone"),
                before_call_error=(
                    CallError(data["before_call_error"])
                    if data.get("before_call_error")
                    else None
                ),
                lang=data.get("lang", "ru"),
                cause=data.get("cause"),
                answered=data.get("answered", False),
                disposition=data.get("disposition"),
                pending_disposition=data.get("pending_disposition"),
            )
        return result

    async def clear_calling(self, telegram_id: int, contact_id: int) -> None:
        """Clear calling state for a contact (cancel/timeout)."""
        existing = await self._get_raw(telegram_id, contact_id)
        if existing:
            existing["started_at"] = None
            await self._save_raw(telegram_id, contact_id, existing, clear_flag=True)
        else:
            # No state to clear, but still remove flag
            await self._redis.delete(self._calling_flag_key(telegram_id))
        logger.debug(
            "call_state_calling_cleared",
            telegram_id=telegram_id,
            contact_id=contact_id,
        )

    async def has_result(self, telegram_id: int, contact_id: int) -> bool:
        """Check if a result exists for a contact (non-destructive)."""
        data = await self._get_raw(telegram_id, contact_id)
        return data.get("result") is not None

    async def has_active_call(self, telegram_id: int) -> bool:
        """Check if trainee has any active call. O(1) via flag key."""
        return bool(await self._redis.exists(self._calling_flag_key(telegram_id)))

    async def reset(self, telegram_id: int) -> None:
        """Delete all call state for a trainee."""
        await self._redis.unlink(
            self._call_key(telegram_id),
            self._calling_flag_key(telegram_id),
        )
        logger.info("call_state_reset", telegram_id=telegram_id)
