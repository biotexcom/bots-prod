"""BrainDialogsRepo — asyncpg writes for call_bot.brain_dialogs (+turns).

Raises on failure (no catches here): the RECORDER wraps every call and owns
the drop-never-retry policy (LlmUsageRecorder contract). No @stamina.retry
(error-handling.md §4 — the Pool reconnects)."""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

import structlog

if TYPE_CHECKING:
    import asyncpg

    from libs.llm.capture.model import DialogMeta, TurnRow

logger = structlog.get_logger(__name__)

_FIND_OR_CREATE = """
INSERT INTO call_bot.brain_dialogs
    (surface, party, contact_id, initiator_id, flow_run_id, context)
VALUES ($1, $2, $3, $4, $5, $6)
ON CONFLICT (flow_run_id) DO UPDATE SET flow_run_id = EXCLUDED.flow_run_id
RETURNING id
"""


class BrainDialogsRepo:
    """asyncpg writes for brain_dialogs (+turns); raises — the recorder swallows."""

    __slots__ = ("_pool",)

    def __init__(self, pool: asyncpg.Pool) -> None:
        self._pool = pool

    async def find_or_create(self, meta: DialogMeta) -> tuple[int, int]:
        """(dialog_id, max_seq). The no-op DO UPDATE makes RETURNING yield the
        existing row's id on conflict (probed live 2026-07-13). max_seq is 0
        for a fresh dialog — a restarted bot continues from max(seq)."""
        dialog_id = await self._pool.fetchval(
            _FIND_OR_CREATE,
            meta.surface.value,
            meta.party,
            meta.contact_id,
            meta.initiator_id,
            meta.flow_run_id,
            dict(meta.context),
        )
        assert dialog_id is not None  # INSERT..RETURNING always yields
        max_seq = await self._pool.fetchval(
            "SELECT coalesce(max(seq), 0) FROM call_bot.brain_dialog_turns"
            " WHERE dialog_id = $1",
            dialog_id,
        )
        return int(dialog_id), int(max_seq)

    async def insert_turn(self, turn: TurnRow) -> None:
        """Append one turn row (INSERT-only; unique on (dialog_id, seq))."""
        await self._pool.execute(
            "INSERT INTO call_bot.brain_dialog_turns"
            " (dialog_id, seq, actor, actor_id, kind, payload)"
            " VALUES ($1, $2, $3, $4, $5, $6)",
            turn.dialog_id,
            turn.seq,
            turn.actor,
            turn.actor_id,
            turn.kind,
            turn.payload,
        )

    async def merge_context(self, dialog_id: int, extra: dict[str, Any]) -> None:
        """At most twice per dialog (TOAST discipline — design §2)."""
        await self._pool.execute(
            "UPDATE call_bot.brain_dialogs SET context = context || $2::jsonb"
            " WHERE id = $1",
            dialog_id,
            extra,
        )

    async def close(self, dialog_id: int, outcome: str) -> None:
        """Idempotent: first terminal verdict wins (outcome IS NULL guard)."""
        await self._pool.execute(
            "UPDATE call_bot.brain_dialogs SET ended_at = now(), outcome = $2"
            " WHERE id = $1 AND outcome IS NULL",
            dialog_id,
            outcome,
        )

    async def amend_turn_payload(
        self, dialog_id: int, seq: int, extra: dict[str, Any]
    ) -> None:
        """The ONE write-once exception (O1 `shown`) — small human-text row."""
        await self._pool.execute(
            "UPDATE call_bot.brain_dialog_turns"
            " SET payload = payload || $3::jsonb"
            " WHERE dialog_id = $1 AND seq = $2",
            dialog_id,
            seq,
            extra,
        )
