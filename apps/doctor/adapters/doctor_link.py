"""BoardDoctorDispatcher — the apps.doctor side of the libs.doctor_link port.

Routes a collected girl to the right duty holder, opens her case surface, delivers
her files, and records the round. Idempotent by `send_id`: a retried dispatch that
already recorded its round returns the stored result without re-posting (§4.5).
"""

from __future__ import annotations

from typing import TYPE_CHECKING

import structlog

from apps.doctor.models.enums import DoctorCaseEventType, DoctorDutyKind
from apps.doctor.models.snapshot import round_for_send
from apps.doctor.services.delivery import compose_delivery
from libs.doctor_link import (
    DispatchResult,
    DoctorLinkDuty,
    DoctorNotConfiguredError,
)

if TYPE_CHECKING:
    from apps.doctor.config import DoctorRegistry
    from apps.doctor.repositories.case_repo import DoctorCaseRepository
    from apps.doctor.services.board_service import DoctorBoardService
    from apps.doctor.services.delivery import DoctorDeliveryService
    from libs.lab_link import CollectedSetReader, LabLinkProgram

logger = structlog.get_logger(__name__)

_DUTY_FOR_PROGRAM: dict[str, DoctorLinkDuty] = {
    "surrogate": "surrogate_verdict",
    "surrogate_donor": "surrogate_verdict",  # doctor 1 is always first (§4.1-1)
    "donor": "donor_verdict",
}


class BoardDoctorDispatcher:
    """Delivers a collected girl into her doctor's group (the DoctorDispatcher)."""

    __slots__ = ("_board", "_case_repo", "_delivery", "_reader", "_registry")

    def __init__(
        self,
        *,
        registry: DoctorRegistry,
        reader: CollectedSetReader,
        case_repo: DoctorCaseRepository,
        board: DoctorBoardService,
        delivery: DoctorDeliveryService,
    ) -> None:
        self._registry = registry
        self._reader = reader
        self._case_repo = case_repo
        self._board = board
        self._delivery = delivery

    async def dispatch_case(
        self,
        *,
        contact_id: int,
        program: LabLinkProgram,
        send_id: int,
        girl_name: str,
        manager: str | None,
    ) -> DispatchResult:
        """Route + deliver one girl to her doctor. Raises DoctorNotConfiguredError
        when the registry has no active primary for the routed duty."""
        duty = _DUTY_FOR_PROGRAM[program]
        holder = self._registry.primary_for(DoctorDutyKind(duty))
        if holder is None:
            msg = f"no active primary for {duty}"
            raise DoctorNotConfiguredError(msg)
        cfg = self._registry.config_for(holder.tg_group_id)
        if cfg is None:
            msg = f"no active group for {duty}"
            raise DoctorNotConfiguredError(msg)

        cs = await self._reader.collected_set(send_id)
        slots = tuple((s.slot_id, s.label_ru) for s in cs.slots)
        case = await self._case_repo.get_or_create(
            contact_id=contact_id, doctor_id=holder.doctor_id
        )
        snapshot = await self._case_repo.read_snapshot(case.id)
        existing = round_for_send(snapshot, send_id)
        if existing is not None:
            # idempotent re-entry — the round already landed (§4.5)
            return DispatchResult(
                case_id=case.id,
                doctor_id=holder.doctor_id,
                round_no=existing.no,
                duty=duty,
                slots=slots,
            )

        round_no = len(snapshot.rounds) + 1  # computed, never stored (§4.12-1)
        board_mid, thread_id, topic_mid = await self._board.open_case_surface(
            case=case,
            cfg=cfg,
            cs=cs,
            girl_name=girl_name,
            manager=manager,
            round_no=round_no,
        )
        posted = await self._delivery.deliver(
            cfg=cfg,
            case_id=case.id,
            thread_id=thread_id,
            messages=compose_delivery(cs),
        )
        await self._board.record_round(
            case.id,
            send_id=send_id,
            round_no=round_no,
            board_mid=board_mid,
            topic_mid=topic_mid,
            posted=posted,
        )
        await self._case_repo.insert_event(
            case.id,
            DoctorCaseEventType.DELIVERY_POSTED,
            {"send_id": send_id, "round_no": round_no},
            0,
        )
        logger.info(
            "doctor_delivery_completed",
            case_id=case.id,
            send_id=send_id,
            round_no=round_no,
            duty=duty,
        )
        return DispatchResult(
            case_id=case.id,
            doctor_id=holder.doctor_id,
            round_no=round_no,
            duty=duty,
            slots=slots,
        )
