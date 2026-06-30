"""Disposition service — business logic for contact disposition after calls."""

from __future__ import annotations

from typing import TYPE_CHECKING

import asyncpg
import structlog

from apps.call_bot.errors import PipelineEntryWriteError
from apps.call_bot.features.trainee.gate_recompute import fire_and_forget_recompute
from apps.call_bot.models.enums import (
    ANSWER_DISPOSITIONS,
    HOT_DISPOSITIONS,
    STREAK_DISPOSITIONS,
    TRASH_DISPOSITIONS,
    WARM_DISPOSITIONS,
    ContactStatus,
    Disposition,
)

if TYPE_CHECKING:
    from apps.call_bot.repositories.protocols import ContactDispositionWriter
    from apps.call_bot.services.protocols import PipelineRecorder
    from libs.repositories.protocols import ObzvonGateReader

logger = structlog.get_logger(__name__)

# Disposition -> target status mapping (only 3 special cases, rest -> CALLED)
_DISPOSITION_TO_STATUS: dict[Disposition, ContactStatus] = {
    Disposition.WANTS_PROGRAM: ContactStatus.HOT,
    Disposition.THINKING: ContactStatus.WARM,
    Disposition.BLOCKED: ContactStatus.BLOCKED,
}

_PIPELINE_DISPOSITIONS: frozenset[Disposition] = HOT_DISPOSITIONS | WARM_DISPOSITIONS


class DispositionService:
    """Applies trainee's disposition choice after a call."""

    __slots__ = ("_gate", "_pipeline_entry", "_pool", "_repo")

    def __init__(
        self,
        *,
        repo: ContactDispositionWriter,
        pool: asyncpg.Pool,
        pipeline_entry: PipelineRecorder,
        gate: ObzvonGateReader,
    ) -> None:
        self._repo = repo
        self._pool = pool
        self._pipeline_entry = pipeline_entry
        self._gate = gate

    async def apply_disposition(
        self,
        contact_id: int,
        disposition: str,
        telegram_id: int,
        unitalk_state: str,
        seconds_talk: int,
        cause: int | None,
    ) -> None:
        """Apply disposition: trash, pipeline-entry (atomic), or plain status."""
        disp = Disposition(disposition)

        logger.info(
            "disposition_selected",
            contact_id=contact_id,
            telegram_id=telegram_id,
            disposition=disposition,
            unitalk_state=unitalk_state,
            unitalk_cause=cause,
            seconds_talk=seconds_talk,
        )

        if disp in TRASH_DISPOSITIONS:
            await self._repo.move_to_trash(
                contact_id, trash_reason=disposition, trashed_by=telegram_id
            )
            return

        if disp in _PIPELINE_DISPOSITIONS:
            await self._apply_pipeline_disposition(
                contact_id, disp, disposition, telegram_id
            )
            return

        status = _DISPOSITION_TO_STATUS.get(disp, ContactStatus.CALLED)
        await self._repo.apply_disposition(
            contact_id,
            status=status.value,
            disposition=disposition,
            disposition_by=telegram_id,
            increment_streak=disp in STREAK_DISPOSITIONS,
            reset_streak=disp in ANSWER_DISPOSITIONS,
        )

    async def _apply_pipeline_disposition(
        self,
        contact_id: int,
        disp: Disposition,
        disposition: str,
        telegram_id: int,
    ) -> None:
        """Status (hot/warm) + pipeline event + marker in ONE transaction.

        wants_program/thinking are ANSWER_DISPOSITIONS (reset_streak) and NOT
        STREAK_DISPOSITIONS, so the RPC never hits its archive branch — the
        resulting status is always hot/warm. We do NOT catch inside the txn
        body (would suppress rollback); we translate at the outer boundary.
        """
        status = _DISPOSITION_TO_STATUS[disp]
        try:
            async with self._pool.acquire() as conn, conn.transaction():
                await self._repo.apply_disposition_on_conn(
                    conn,
                    contact_id,
                    status=status.value,
                    disposition=disposition,
                    disposition_by=telegram_id,
                    increment_streak=False,
                    reset_streak=True,
                )
                await self._pipeline_entry.record_on_conn(
                    conn,
                    contact_id=contact_id,
                    disposition=disposition,
                    telegram_id=telegram_id,
                    source="disposition",
                )
        except (asyncpg.PostgresError, asyncpg.InterfaceError) as e:
            raise PipelineEntryWriteError(
                f"pipeline disposition txn failed for contact_id={contact_id}: {e!s}"
            ) from e

        # POST-COMMIT only (reached iff the txn above committed): a girl ENTERING
        # the roster can re-lock her owner's obzvon (edge m). Fire-and-forget so
        # the trainee's disposition click is never slowed; the recompute reads the
        # now-committed roster via its own connection.
        fire_and_forget_recompute(self._gate, telegram_id)
