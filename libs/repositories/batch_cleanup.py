"""Cross-trainee batch cleanup helper.

Phase S6 Phase 9 — pre-mortem CRITICAL#4 mitigation:
when a contact is returned to the obzvon queue (or otherwise leaves the
pipeline), the contact_id may still be sitting in some trainee's already-
loaded batch in Redis. The next time that trainee opens the card we'd render
a ghost contact (or worse, attempt a stale call). This helper scans every
trainee session and strips the contact_id from its persisted batch.

The trainee batch lives in a Redis Hash field at `call:session:{tid}.batch`
(JSON-encoded `list[int]`) — see `call_bot/repositories/redis_session.py`.
The Потенциальные tab session at `pot:session:{tid}` does NOT store a batch
list (only UI state — page/filter/opened_contact_id), so it is excluded from
the scan. The plan §66 "trainee:session:*" wording is aspirational — the
actual key prefix is `call:session:*`.

This module is intentionally framework-light: it takes a `Redis` client and
returns the count of removals so the caller can log it. Redis errors NEVER
propagate — the caller is the post-commit "DB already wrote" path, and a
Redis hiccup must not corrupt the user-visible result. Stale data self-heals
on the next `/start` (full session reset).
"""

from __future__ import annotations

import json
from typing import Final

import structlog
from redis.asyncio import Redis
from redis.exceptions import RedisError

logger = structlog.get_logger(__name__)

# Match the prefix in call_bot/repositories/redis_session.py.
_TRAINEE_KEY_PATTERN: Final[str] = "call:session:*"
# Skip nested keys like `call:session:{tid}:cleanup`, which are LIST messages
# tracking, not the trainee's batch hash.
_CLEANUP_SUFFIX: Final[str] = ":cleanup"
_BATCH_FIELD: Final[str] = "batch"


async def remove_contact_from_all_batches(
    redis: Redis,
    contact_id: int,
) -> int:
    """Strip `contact_id` from every trainee's persisted batch.

    Returns the number of (trainee_session, batch) pairs from which the id
    was removed. Returns 0 when Redis is unavailable — failure is logged at
    WARNING and silently absorbed (eventual consistency contract; the next
    /start fully resets the session anyway).

    O(N) over all trainee session keys; N is small (<20 active trainees).
    SCAN is cursor-based and non-blocking, safe in production.
    """
    try:
        removed = 0
        async for raw_key in redis.scan_iter(match=_TRAINEE_KEY_PATTERN):
            key = raw_key.decode() if isinstance(raw_key, bytes) else raw_key
            # Filter out :cleanup LIST keys returned by the same prefix glob.
            if key.endswith(_CLEANUP_SUFFIX):
                continue
            raw_batch = await redis.hget(key, _BATCH_FIELD)  # type: ignore[misc]
            if raw_batch is None:
                continue
            payload = raw_batch.decode() if isinstance(raw_batch, bytes) else raw_batch
            batch = _decode_batch(payload, key=key)
            if batch is None:
                continue
            if contact_id not in batch:
                continue
            new_batch = [cid for cid in batch if cid != contact_id]
            await redis.hset(key, _BATCH_FIELD, json.dumps(new_batch))  # type: ignore[misc]
            removed += 1
            logger.debug(
                "batch_cleanup_removed",
                contact_id=contact_id,
                key=key,
                remaining=len(new_batch),
            )
    except (RedisError, OSError) as e:
        # redis-py raises its OWN ConnectionError/TimeoutError (RedisError
        # subclasses, NOT the builtins) — catching the builtins alone never
        # matches a real Redis outage.
        # Eventual-consistency contract: stale ids self-heal on /start.
        logger.warning(
            "redis_batch_cleanup_failed",
            contact_id=contact_id,
            error_type=type(e).__name__,
        )
        return 0
    logger.info(
        "redis_batch_cleanup_done",
        contact_id=contact_id,
        keys_modified=removed,
    )
    return removed


def _decode_batch(payload: str, *, key: str) -> list[int] | None:
    """Best-effort JSON decode; corrupt rows are skipped, not raised."""
    try:
        decoded = json.loads(payload)
    except json.JSONDecodeError:
        logger.warning("batch_cleanup_corrupt_payload", key=key)
        return None
    if not isinstance(decoded, list):
        logger.warning("batch_cleanup_unexpected_shape", key=key)
        return None
    # Guard against mixed types — only keep ints.
    return [int(x) for x in decoded if isinstance(x, int)]
