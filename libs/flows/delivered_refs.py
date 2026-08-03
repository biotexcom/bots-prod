"""Deliveries map — what the bot delivered where (f8b design §4.8, row 16).

One row per bot-delivered message/file in the group topics and manager DMs:
`(chat_id, message_id) -> kind + ref`. The reply→file resolution (row 17)
reads it to turn a quoted reply into a first-class file reference; the f8c
asking-manager resolution scans a thread's recent `manager_msg` senders.
Repo-beside-flow (the `observer_proposals` precedent); imports libs only.
The repo RAISES; delivery call sites ride the degrading wrapper
`record_delivered_ref` (C15 — a lost row only costs the reply-resolution
fallback, never the delivery). No `@stamina.retry` (the Pool reconnects).
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum
from typing import TYPE_CHECKING, Any

import asyncpg
import structlog

if TYPE_CHECKING:
    from collections.abc import Sequence
    from datetime import datetime

logger = structlog.get_logger(__name__)


class DeliveredKind(StrEnum):
    """What the delivered message was — the reply-resolution dispatch key."""

    FILE = "file"
    MANAGER_MSG = "manager_msg"
    LAB_ANSWER = "lab_answer"  # reserved: first writer is f8c (General relays)


@dataclass(frozen=True, slots=True)
class DeliveredRef:
    """One delivered_refs row (jsonb `ref` already decoded by the codec)."""

    chat_id: int
    message_id: int
    thread_id: int | None
    kind: DeliveredKind
    ref: dict[str, Any]
    # ref keys by kind (documented contract, jsonb-additive per database.md §20):
    #   file:        file_no int|null, file_id str, case_id|send_id int,
    #                album_key str|null, label str|null
    #   manager_msg: sender_id int|null, event_id int|null,
    #                origin {pid, contact_id, case_id, duty, doctor_group_id}?
    #                (f8c R4: optional — a doctor question delivered into the lab)
    #   lab_answer:  event_id int


_UPSERT = """
INSERT INTO call_bot.delivered_refs (chat_id, message_id, thread_id, kind, ref)
VALUES ($1, $2, $3, $4, $5)
ON CONFLICT (chat_id, message_id) DO UPDATE
    SET thread_id = excluded.thread_id, kind = excluded.kind,
        ref = excluded.ref, created_at = now()
"""


class DeliveredRefsRepo:
    """asyncpg persistence for the deliveries map; raises — callers degrade."""

    __slots__ = ("_pool",)

    def __init__(self, pool: asyncpg.Pool) -> None:
        self._pool = pool

    async def record(
        self,
        *,
        chat_id: int,
        message_id: int,
        thread_id: int | None,
        kind: DeliveredKind,
        ref: dict[str, Any],
    ) -> None:
        """UPSERT — a 12h-sweep rebuild re-writes the same (chat, message)."""
        await self._pool.execute(
            _UPSERT, chat_id, message_id, thread_id, kind.value, ref
        )

    async def get_many(
        self, chat_id: int, message_ids: Sequence[int]
    ) -> dict[int, DeliveredRef]:
        """One round-trip per batch (postgres-patterns: `= ANY($2)`)."""
        if not message_ids:
            return {}
        recs = await self._pool.fetch(
            "SELECT chat_id, message_id, thread_id, kind, ref"
            " FROM call_bot.delivered_refs"
            " WHERE chat_id = $1 AND message_id = ANY($2::bigint[])",
            chat_id,
            list(message_ids),
        )
        return {
            rec["message_id"]: DeliveredRef(
                chat_id=rec["chat_id"],
                message_id=rec["message_id"],
                thread_id=rec["thread_id"],
                kind=DeliveredKind(rec["kind"]),
                ref=rec["ref"],
            )
            for rec in recs
        }

    async def recent_manager_senders(
        self, chat_id: int, thread_id: int | None, *, limit: int = 5
    ) -> list[int]:
        """The thread's recent distinct `manager_msg` sender ids, newest first
        (the f8c asking-manager resolution — built now so the table's index
        and shape are proven)."""
        # `thread_id = $4` / `IS NULL` are spelled as two WHERE variants: the
        # planner cannot probe `delivered_refs_thread_idx` past `chat_id` for
        # `IS NOT DISTINCT FROM` (post-work EXPLAIN-proven), and this index
        # exists for exactly this scan.
        thread_where = "thread_id IS NULL" if thread_id is None else "thread_id = $4"
        args: list[Any] = [chat_id, DeliveredKind.MANAGER_MSG.value, limit]
        if thread_id is not None:
            args.append(thread_id)
        recs = await self._pool.fetch(
            f"""
            SELECT sender_id FROM (
                SELECT DISTINCT ON ((ref->>'sender_id')::bigint)
                    (ref->>'sender_id')::bigint AS sender_id,
                    created_at, message_id
                FROM call_bot.delivered_refs
                WHERE chat_id = $1 AND {thread_where}
                    AND kind = $2 AND ref->>'sender_id' IS NOT NULL
                ORDER BY (ref->>'sender_id')::bigint,
                    created_at DESC, message_id DESC
            ) latest
            ORDER BY created_at DESC, message_id DESC
            LIMIT $3
            """,
            *args,
        )
        return [int(r["sender_id"]) for r in recs]

    async def latest_manager_msg_at(
        self, chat_id: int, thread_id: int | None
    ) -> datetime | None:
        """The newest MANAGER_MSG delivery into this thread — the «manager is
        waiting on the lab» half of lab-one §4.1's unanswered-exchange
        predicate. Two thread-WHERE variants (the `recent_manager_senders`
        precedent): the planner cannot probe `delivered_refs_thread_idx` past
        `chat_id` for `IS NOT DISTINCT FROM`, and this index exists for exactly
        this scan — no new index is needed."""
        thread_where = "thread_id IS NULL" if thread_id is None else "thread_id = $3"
        args: list[Any] = [chat_id, DeliveredKind.MANAGER_MSG.value]
        if thread_id is not None:
            args.append(thread_id)
        created_at: datetime | None = await self._pool.fetchval(
            f"""
            SELECT created_at FROM call_bot.delivered_refs
            WHERE chat_id = $1 AND {thread_where} AND kind = $2
            ORDER BY created_at DESC, message_id DESC
            LIMIT 1
            """,
            *args,
        )
        return created_at

    async def manager_msg_ids_since(
        self, chat_id: int, thread_id: int | None, since: datetime | None
    ) -> list[int]:
        """The thread's MANAGER_MSG message ids newer than `since` (None = all
        of them) — lab-one §4.6's «which questions are still unanswered», given
        the instant of the lab's last confirmed relay back.

        Same two thread-WHERE variants as its siblings; rides the shipped
        `delivered_refs_thread_idx`. Bounded by the guard's own need: only the
        ids, newest first, capped so a pathological thread cannot grow the
        payload without bound."""
        thread_where = "thread_id IS NULL" if thread_id is None else "thread_id = $3"
        args: list[Any] = [chat_id, DeliveredKind.MANAGER_MSG.value]
        if thread_id is not None:
            args.append(thread_id)
        since_where = ""
        if since is not None:
            args.append(since)
            since_where = f" AND created_at > ${len(args)}"
        recs = await self._pool.fetch(
            f"""
            SELECT message_id FROM call_bot.delivered_refs
            WHERE chat_id = $1 AND {thread_where} AND kind = $2{since_where}
            ORDER BY created_at DESC, message_id DESC
            LIMIT 20
            """,
            *args,
        )
        return [int(r["message_id"]) for r in recs]

    async def latest_with_origin(
        self, chat_id: int, thread_id: int | None
    ) -> DeliveredRef | None:
        """The newest `manager_msg` ref of this thread carrying an f8c R4 `origin`
        (a doctor question delivered here) — the lab General commit path resolves
        the answer's back-route from it. Two thread-WHERE variants (the
        `recent_manager_senders` precedent): the planner cannot probe the thread
        index past chat_id for `IS NOT DISTINCT FROM`."""
        # Two compile-time literals — no user data ever reaches the f-string
        # (values bind via $n; security.md #5's intent). The OR-form single query
        # defeats the thread-index probe (EXPLAIN-proven, recent_manager_senders).
        thread_where = "thread_id IS NULL" if thread_id is None else "thread_id = $3"
        args: list[Any] = [chat_id, DeliveredKind.MANAGER_MSG.value]
        if thread_id is not None:
            args.append(thread_id)
        rec = await self._pool.fetchrow(
            f"""
            SELECT chat_id, message_id, thread_id, kind, ref
            FROM call_bot.delivered_refs
            WHERE chat_id = $1 AND {thread_where}
                AND kind = $2 AND ref ? 'origin'
            ORDER BY created_at DESC, message_id DESC
            LIMIT 1
            """,
            *args,
        )
        if rec is None:
            return None
        return DeliveredRef(
            chat_id=rec["chat_id"],
            message_id=rec["message_id"],
            thread_id=rec["thread_id"],
            kind=DeliveredKind(rec["kind"]),
            ref=rec["ref"],
        )


async def record_delivered_ref(
    repo: DeliveredRefsRepo,
    *,
    chat_id: int,
    message_id: int,
    thread_id: int | None,
    kind: DeliveredKind,
    ref: dict[str, Any],
    **log_extra: Any,
) -> None:
    """Degrading writer wrapper (C15): a DB failure on the ref write NEVER
    breaks the delivery — but it PAGES (post-work reviewer finding: this write
    rides EVERY delivery and has no supervised-task second line of defense, so
    a sustained outage at WARNING would be invisible in the error topic while
    reply→file resolution silently degrades to raw quotes)."""
    try:
        await repo.record(
            chat_id=chat_id,
            message_id=message_id,
            thread_id=thread_id,
            kind=kind,
            ref=ref,
        )
    except (asyncpg.PostgresError, asyncpg.InterfaceError) as exc:
        logger.error(
            "delivered_ref_record_failed",
            chat_id=chat_id,
            message_id=message_id,
            kind=kind.value,
            error=str(exc),
            **log_extra,
        )


async def resolve_delivered_refs(
    repo: DeliveredRefsRepo,
    chat_id: int,
    message_ids: Sequence[int],
    **log_extra: Any,
) -> dict[int, DeliveredRef]:
    """Degrading READ twin of `record_delivered_ref` (post-work reviewer
    finding): reply→file resolution is an enhancement, so a DB failure here
    costs only the raw-quote fallback — it must never stall the topic turn on
    the conductor's retry backoff. Pages like the write side."""
    if not message_ids:
        return {}
    try:
        return await repo.get_many(chat_id, message_ids)
    except (asyncpg.PostgresError, asyncpg.InterfaceError) as exc:
        logger.error(
            "delivered_ref_resolve_failed",
            chat_id=chat_id,
            error=str(exc),
            **log_extra,
        )
        return {}


def reply_ref_suffix(ref: DeliveredRef) -> str | None:
    """The INPUT-line suffix for a resolved reply: kind FILE ->
    '(reply to: file {no} — {label})' (no omitted when null, label falls back
    to the ref kind); other kinds -> None (the caller keeps the raw quote)."""
    if ref.kind is not DeliveredKind.FILE:
        return None
    label = ref.ref.get("label") or ref.kind.value
    no = ref.ref.get("file_no")
    if isinstance(no, int):
        return f"(reply to: file {no} — {label})"
    return f"(reply to: file — {label})"


def reply_line_suffix(
    *,
    reply_to_message_id: int | None,
    reply_quote: str | None,
    resolved: dict[int, DeliveredRef],
) -> str | None:
    """The single INPUT-line reply suffix rule both group surfaces share (f8b
    row 17): a reply onto a bot-delivered FILE resolves to
    '(reply to: file N — label)'; anything else keeps the raw quote
    '(reply to: «quote»)'; no reply at all -> None."""
    if reply_to_message_id is not None:
        ref = resolved.get(reply_to_message_id)
        if ref is not None:
            file_suffix = reply_ref_suffix(ref)
            if file_suffix is not None:
                return file_suffix
    if reply_quote:
        return f"(reply to: «{reply_quote}»)"
    return None
