# libs/llm/engine/redis_session_store.py
"""Redis adapter for the Agent SDK SessionStore + per-surface session pointer.

Transcript memory (design §2.1/§4): the SDK mirrors every transcript line here
(`append` — batched, flushed on the result frame / size thresholds) and
hydrates resume from here (`load`). Key =
`claude:tr:{surface}:{sid}:{subpath|-}` — the SDK's cwd-derived `project_key`
is deliberately IGNORED: `surface` already isolates consumers (qa | norm) and
keeps deletion exact, while the SDK's djb2-hash path sanitization would not.
Pointer = `claude:sid:{surface}:{tid}` — re-captured from every ResultMessage
and overwritten (session-id rotation defence). TTL 7 d on both, refreshed on
write, matching the FSM safety net. No stamina: local-Redis convention
(error-handling.md §4); the SDK additionally retries `append` batches itself.
"""

from __future__ import annotations

import json
from typing import Literal

import redis.asyncio as redis
import structlog
from claude_agent_sdk.types import SessionKey, SessionStoreEntry

logger = structlog.get_logger(__name__)

_TTL: int = 604_800  # 7 days

# A typo'd surface would silently split a manager's memory into two disjoint
# namespaces (both normalizer providers must spell "norm" identically). A new
# Claude surface = add its literal here.
type Surface = Literal["qa", "norm", "lab", "doctor"]


class RedisSessionStore:
    # Deliberately duck-typed, NOT a SessionStore subclass: the SDK probes
    # optional methods at runtime (`_store_implements`) and treats a missing
    # attribute as "not implemented", while an explicit Protocol subclass
    # would make mypy flag every instantiation as abstract.
    __slots__ = ("_redis", "_surface")

    def __init__(self, r: redis.Redis, *, surface: Surface) -> None:
        self._redis = r
        self._surface = surface

    # -- SDK SessionStore protocol (duck-typed; append/load required) --------

    def _tr_key(self, key: SessionKey) -> str:
        subpath = key.get("subpath") or "-"
        return f"claude:tr:{self._surface}:{key['session_id']}:{subpath}"

    async def append(self, key: SessionKey, entries: list[SessionStoreEntry]) -> None:
        if not entries:
            return
        tr_key = self._tr_key(key)
        async with self._redis.pipeline(transaction=False) as pipe:
            pipe.rpush(tr_key, *(json.dumps(e) for e in entries))
            pipe.expire(tr_key, _TTL)
            await pipe.execute()
        logger.debug(
            "claude_transcript_appended",
            surface=self._surface,
            sid=key["session_id"],
            entries=len(entries),
        )

    async def load(self, key: SessionKey) -> list[SessionStoreEntry] | None:
        raw: list[str] = await self._redis.lrange(  # type: ignore[misc]
            self._tr_key(key), 0, -1
        )
        if not raw:
            return None
        logger.info(
            "claude_transcript_loaded",
            surface=self._surface,
            sid=key["session_id"],
            entries=len(raw),
        )
        return [json.loads(line) for line in raw]

    async def delete(self, key: SessionKey) -> None:
        await self._redis.unlink(self._tr_key(key))

    # -- Per-surface session pointer (ours, not the SDK's) -------------------

    def _ptr_key(self, telegram_id: int) -> str:
        return f"claude:sid:{self._surface}:{telegram_id}"

    async def get_pointer(self, telegram_id: int) -> str | None:
        sid: str | None = await self._redis.get(self._ptr_key(telegram_id))
        return sid

    async def set_pointer(self, telegram_id: int, session_id: str) -> None:
        await self._redis.set(self._ptr_key(telegram_id), session_id, ex=_TTL)

    async def clear(self, telegram_id: int) -> None:
        """Boundary cleanup (design §2.3): pointer + every transcript key of the
        pointer's CURRENT sid. Orphans of rotated sids expire by TTL (by design)."""
        sid = await self.get_pointer(telegram_id)
        await self._redis.unlink(self._ptr_key(telegram_id))
        if sid is None:
            return
        async for tr_key in self._redis.scan_iter(
            match=f"claude:tr:{self._surface}:{sid}:*", count=100
        ):
            await self._redis.unlink(tr_key)
        logger.info(
            "claude_session_cleared", surface=self._surface, tid=telegram_id, sid=sid
        )
