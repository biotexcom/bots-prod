"""LabIntakeService — the intake orchestrator (design §1, reuse §2/§5).

`record` / `mark_collected` are the CODE write-paths the MCP tools call (Task 11):
they run the pure slotting authority and persist the snapshot + events. The
fire-and-forget orchestration (`intake_file` / `final_check` — download, operator
run, reply edit, header sync, queue-on-error) is added in Task 13.

The service is resolved by the MCP tool from `ctx.container` = the APP parent
(NEVER the closed REQUEST sub-container — the MCP1 lesson), so it is provided at
APP scope (Task 14).
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

import structlog

from lab.models.enums import FileVerdict, LabEventType
from lab.services.slotting import SlottingInput, apply_slotting, is_complete
from libs.common.timezone import business_today, now_tashkent

if TYPE_CHECKING:
    from dishka import AsyncContainer
    from redis.asyncio import Redis

    from aiogram import Bot

    from lab.repositories.lab_repo import LabRepository
    from libs.services.claude_process_manager import ClaudeProcessManager

logger = structlog.get_logger(__name__)

_ACCEPT_VERDICTS = (FileVerdict.ACCEPTED, FileVerdict.ACCEPTED_STALE)


class LabIntakeService:
    __slots__ = ("_bot", "_container", "_operator", "_redis", "_repo")

    def __init__(
        self,
        *,
        repo: LabRepository,
        operator: ClaudeProcessManager,
        bot: Bot,
        redis: Redis,
        container: AsyncContainer,
    ) -> None:
        self._repo = repo
        self._operator = operator
        self._bot = bot
        self._redis = redis
        self._container = container

    async def record(
        self, *, send_id: int, inp: SlottingInput, operator_id: int
    ) -> dict[str, Any]:
        """The tool's write path (CODE authority): read snapshot → apply_slotting →
        persist (analysis_slotted per filled slot, else analysis_rejected)."""
        snapshot = await self._repo.read_snapshot(send_id)
        new_snap, verdict = apply_slotting(
            snapshot,
            inp,
            today=business_today(),
            operator_id=operator_id,
            now=now_tashkent(),
        )
        if verdict in _ACCEPT_VERDICTS:
            slotted = [
                slot.panel_item
                for slot in new_snap.slots
                if slot.filled and slot.file_id == inp.file_id
            ]
            events: list[tuple[LabEventType, dict[str, Any], int | None]] = [
                (
                    LabEventType.ANALYSIS_SLOTTED,
                    {"file_id": inp.file_id, "panel_item": pi, "verdict": verdict.value},
                    operator_id,
                )
                for pi in slotted
            ]
        else:
            events = [
                (
                    LabEventType.ANALYSIS_REJECTED,
                    {"file_id": inp.file_id, "verdict": verdict.value},
                    operator_id,
                )
            ]
        await self._repo.write_intake(send_id, new_snap, events)
        filled = sum(1 for slot in new_snap.slots if slot.filled)
        logger.info(
            "lab_analysis_recorded",
            send_id=send_id,
            verdict=verdict.value,
            filled=filled,
            total=len(new_snap.slots),
        )
        return {"verdict": verdict.value, "filled": filled, "total": len(new_snap.slots)}

    async def mark_collected(
        self, send_id: int, *, operator_id: int
    ) -> dict[str, Any]:
        """The final AI «collected» approval: verify completeness, write the
        `collected` event + flip the snapshot flag (idempotent)."""
        snapshot = await self._repo.read_snapshot(send_id)
        if not is_complete(snapshot):
            return {"ok": False, "reason": "not_all_slots_filled"}
        if snapshot.collected:
            return {"ok": True, "reason": "already_collected"}
        new_snap = snapshot.model_copy(
            update={
                "collected": True,
                "collected_by": operator_id,
                "collected_at": now_tashkent(),
            }
        )
        await self._repo.write_intake(
            send_id, new_snap, [(LabEventType.COLLECTED, {}, operator_id)]
        )
        logger.info("lab_collected", send_id=send_id)
        return {"ok": True}
