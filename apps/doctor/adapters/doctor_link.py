"""BoardDoctorDispatcher — the apps.doctor side of the libs.doctor_link port.

Routes a collected girl to the right duty holder, opens her case surface, delivers
her files, and records the round. Dedups a SEQUENTIAL retry by `send_id`: a
dispatch whose round already landed returns the stored result without re-posting
(§4.5). NOTE this `round_for_send` check is a plain read, NOT under the
`record_round` FOR UPDATE lock, and it precedes the Telegram posts — so it does
NOT guard two CONCURRENT dispatches of the same send_id (that window is the
accepted at-least-once trade-off; upstream `_already_sent` + the sweep's in-flight
heuristic narrow it, they do not close it).
"""

from __future__ import annotations

from typing import TYPE_CHECKING, assert_never

import structlog

from apps.doctor.models.enums import DoctorCaseEventType, DoctorDutyKind, RoundKind
from apps.doctor.models.snapshot import round_for_send
from apps.doctor.services.delivery import compose_delivery
from libs.doctor_link import (
    DispatchResult,
    DoctorLinkDuty,
    DoctorNotConfiguredError,
    RoundKindLiteral,
)

if TYPE_CHECKING:
    from apps.doctor.config import DoctorRegistry
    from apps.doctor.repositories.case_repo import DoctorCaseRepository
    from apps.doctor.services.board_service import DoctorBoardService
    from apps.doctor.services.delivery import DoctorDeliveryService
    from libs.lab_link import CollectedSetReader, LabLinkProgram

logger = structlog.get_logger(__name__)


def _duty_for_program(program: LabLinkProgram) -> DoctorLinkDuty:
    """Program → doctor duty. `match` + `assert_never` so a new `LabLinkProgram`
    member fails mypy here instead of a runtime KeyError (§4.1-1)."""
    match program:
        case "surrogate" | "surrogate_donor":
            return "surrogate_verdict"  # doctor 1 is always first
        case "donor":
            return "donor_verdict"
        case _:  # pragma: no cover
            assert_never(program)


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
        duty: DoctorLinkDuty | None = None,
        supplement: str | None = None,
        round_kind: RoundKindLiteral = "primary",
    ) -> DispatchResult:
        """Route + deliver one girl to her doctor. Raises DoctorNotConfiguredError
        when the registry has no active primary for the routed duty. `duty` is
        passed explicitly by the ф6 donor-slice forward (else routed by program);
        that forward reads the DONOR slice + carries the doctor-1 supplement."""
        resolved_duty = duty if duty is not None else _duty_for_program(program)
        holder = self._registry.primary_for(DoctorDutyKind(resolved_duty))
        if holder is None:
            msg = f"no active primary for {resolved_duty}"
            raise DoctorNotConfiguredError(msg)
        cfg = self._registry.config_for(holder.tg_group_id)
        if cfg is None:
            msg = f"no active group for {resolved_duty}"
            raise DoctorNotConfiguredError(msg)

        cs = await (
            self._reader.donor_slice(send_id)
            if duty == "donor_verdict"
            else self._reader.collected_set(send_id)
        )
        slots = tuple((s.slot_id, s.label_ru) for s in cs.slots)
        case = await self._case_repo.get_or_create(
            contact_id=contact_id,
            doctor_id=holder.doctor_id,
            group_db_id=holder.group_db_id,
        )
        snapshot = await self._case_repo.read_snapshot(case.id)
        existing = round_for_send(snapshot, send_id)
        if existing is not None:
            # idempotent re-entry — the round already landed (§4.5)
            return DispatchResult(
                case_id=case.id,
                doctor_id=holder.doctor_id,
                round_no=existing.no,
                duty=resolved_duty,
                slots=slots,
            )

        # Derived by counting existing rounds, then persisted as the round
        # record's `no` (snapshot) + the sent_to_doctor payload's round_no.
        round_no = len(snapshot.rounds) + 1
        surface = await self._board.open_case_surface(
            case=case,
            cfg=cfg,
            cs=cs,
            girl_name=girl_name,
            manager=manager,
            round_kind=round_kind,
        )
        posted = await self._delivery.deliver(
            cfg=cfg,
            case_id=case.id,
            thread_id=surface.thread_id,
            messages=compose_delivery(
                cs, supplement=supplement, round_kind=round_kind
            ),
        )
        await self._board.record_round(
            case.id,
            send_id=send_id,
            round_no=round_no,
            board_mid=surface.board_mid,
            topic_mid=surface.topic_card_mid,
            posted=posted,
            kind=RoundKind(round_kind),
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
            duty=resolved_duty,
        )
        return DispatchResult(
            case_id=case.id,
            doctor_id=holder.doctor_id,
            round_no=round_no,
            duty=resolved_duty,
            slots=slots,
        )
