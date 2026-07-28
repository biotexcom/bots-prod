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

from collections.abc import Sequence
from typing import TYPE_CHECKING, assert_never

import structlog

from apps.doctor.models.enums import DoctorCaseEventType, DoctorDutyKind, RoundKind
from apps.doctor.models.snapshot import round_for_send
from apps.doctor.services.delivery import compose_delivery
from apps.doctor.services.speakers import Speaker
from libs.core.timezone import business_today
from libs.doctor_link import (
    DispatchResult,
    DoctorCaseNotFoundError,
    DoctorLinkDuty,
    DoctorNotConfiguredError,
    QuestionAsk,
    RoundKindLiteral,
)
from libs.flows.delivered_refs import (
    DeliveredKind,
    DeliveredRefsRepo,
    record_delivered_ref,
)
from libs.models.enums import SpeakerRole
from libs.telegram.speech import compose_relayed_speech

if TYPE_CHECKING:
    from aiogram.types import ReplyParameters as _ReplyParameters  # noqa: F401

    from apps.doctor.config import DoctorGroupConfig, DoctorRegistry
    from apps.doctor.models.case import DoctorCase
    from apps.doctor.repositories.case_repo import DoctorCaseRepository
    from apps.doctor.services.board_service import DoctorBoardService
    from apps.doctor.services.delivery import DoctorDeliveryService
    from libs.lab_link import CollectedSetReader, LabLinkProgram
    from libs.telegram.group_sender import GroupSender

logger = structlog.get_logger(__name__)


# f9 §4.3 item 5: EVERY doctor-bound question goes to doctor 1 — the asked
# program picks the topic icon, never the routing.
_QUESTION_DUTY: DoctorLinkDuty = "surrogate_verdict"
# §4.9: 🚫 = withdrawn before an answer — glyph only, no text tail.
_CANCELLED_GLYPH = "🚫"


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

    __slots__ = (
        "_board",
        "_case_repo",
        "_delivered",
        "_delivery",
        "_reader",
        "_registry",
        "_sender",
    )

    def __init__(
        self,
        *,
        registry: DoctorRegistry,
        reader: CollectedSetReader,
        case_repo: DoctorCaseRepository,
        board: DoctorBoardService,
        delivery: DoctorDeliveryService,
        sender: GroupSender,
        delivered: DeliveredRefsRepo,
    ) -> None:
        self._registry = registry
        self._reader = reader
        self._case_repo = case_repo
        self._board = board
        self._delivery = delivery
        self._sender = sender
        self._delivered = delivered

    async def doctor_names(self) -> dict[DoctorLinkDuty, str]:
        """fix-6 T5c: `{duty: primary holder's full name}` off the registry.
        A duty with no seeded primary is omitted, so an unseeded dev stand
        yields `{}` and the caller simply renders no line. Only the two
        DoctorLinkDuty kinds — `VERDICT_OVERRIDE` is a routing duty, not a
        producer-facing doctor (Post-work: the wider loop leaked its key)."""
        pairs: tuple[tuple[DoctorDutyKind, DoctorLinkDuty], ...] = (
            (DoctorDutyKind.SURROGATE_VERDICT, "surrogate_verdict"),
            (DoctorDutyKind.DONOR_VERDICT, "donor_verdict"),
        )
        out: dict[DoctorLinkDuty, str] = {}
        for duty, key in pairs:
            holder = self._registry.primary_for(duty)
            if holder is not None and holder.doctor_full_name:
                out[key] = holder.doctor_full_name
        return out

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
        passed explicitly by `forward_to_doctor` (else routed by program); since
        fix-5 F2-68 case-3 that forward carries ALL of the cycle's submissions
        + the doctor-1 supplement — the donor SLICE retired with the node."""
        resolved_duty = duty if duty is not None else _duty_for_program(program)
        holder = self._registry.primary_for(DoctorDutyKind(resolved_duty))
        if holder is None:
            msg = f"no active primary for {resolved_duty}"
            raise DoctorNotConfiguredError(msg)
        cfg = self._registry.config_for(holder.tg_group_id)
        if cfg is None:
            msg = f"no active group for {resolved_duty}"
            raise DoctorNotConfiguredError(msg)

        # fix-5 F2-68 case-3: ALL of the cycle's submissions, for every duty.
        # `donor_slice` handed the second doctor a partial set — the owner
        # retired the whole donor-try node, so there is one reader now.
        cs = await self._reader.collected_set(send_id)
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
            messages=compose_delivery(cs, supplement=supplement, round_kind=round_kind),
        )
        await self._board.record_round(
            case.id,
            send_id=send_id,
            round_no=round_no,
            board_mid=surface.board_mid,
            topic_mid=surface.topic_card_mid,
            posted=posted,
            kind=RoundKind(round_kind),
            # F2-11: the day the doctor got the files, frozen on the round —
            # every later render of this card reads it back (board_service
            # `_card_date`) instead of asking the clock again.
            dispatch_date=business_today(),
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

    async def deliver_manager_message(
        self,
        *,
        contact_id: int,
        duty: DoctorLinkDuty,
        text_ru: str,
        sender_name: str,
        files: Sequence[tuple[str, str]] = (),
        reply_to_message_id: int | None = None,
        sender_id: int | None = None,
        sender_role: SpeakerRole = SpeakerRole.MANAGER,
    ) -> int:
        """f7 §4.11: the manager's named message into the girl's case topic for
        `duty` — the exact seam `dispatch_case` already crosses. A swept topic
        is re-opened through the board heal (`ensure_topic`). f8b row 16:
        the delivery writes its ref rows (event id unknown here — the caller
        appends the journal event AFTER delivery, C5)."""
        holder = self._registry.primary_for(DoctorDutyKind(duty))
        if holder is None:
            msg = f"no active primary for {duty}"
            raise DoctorCaseNotFoundError(msg)
        cfg = self._registry.config_for(holder.tg_group_id)
        case = (
            await self._case_repo.by_contact_and_doctor(contact_id, holder.doctor_id)
            if cfg is not None
            else None
        )
        if cfg is None or case is None:
            msg = f"contact {contact_id} has no case for {duty}"
            raise DoctorCaseNotFoundError(msg)
        thread_id = case.topic_thread_id
        if thread_id is None:
            # the 12h sweep closed the topic — the heal re-opens it (G10 path)
            thread_id = await self._board.ensure_topic(case.id, operator_id=0)
        posted_id = await self._deliver_named(
            cfg,
            case,
            thread_id,
            text_ru=text_ru,
            speaker=Speaker(name=sender_name, role=sender_role),
            files=list(files),
            reply_to_message_id=reply_to_message_id,
            sender_id=sender_id,
        )
        logger.info(
            "doctor_manager_message_delivered",
            case_id=case.id,
            contact_id=contact_id,
            duty=duty,
            message_id=posted_id,
        )
        return posted_id

    async def ask_question(self, ask: QuestionAsk) -> int:
        """f9 §4.3: the manager's doctor-bound question about the girl.

        Scene 1 (no surface header yet) births her topic through
        `open_question_surface`; scene 2 rides the live topic — board and title
        untouched — and a swept one self-heals through `ensure_topic`. The
        question itself is always a plain UNPINNED named message: pins are
        milestones, and the reply chain stays reserved for real rounds."""
        holder = self._registry.primary_for(DoctorDutyKind(_QUESTION_DUTY))
        if holder is None:
            msg = f"no active primary for {_QUESTION_DUTY}"
            raise DoctorNotConfiguredError(msg)
        cfg = self._registry.config_for(holder.tg_group_id)
        if cfg is None:
            msg = f"no active group for {_QUESTION_DUTY}"
            raise DoctorNotConfiguredError(msg)
        case = await self._case_repo.get_or_create(
            contact_id=ask.contact_id,
            doctor_id=holder.doctor_id,
            group_db_id=holder.group_db_id,
        )
        snapshot = await self._case_repo.read_snapshot(case.id)
        if snapshot.header is None:
            scene = 1
            thread_id = await self._board.open_question_surface(
                case=case,
                cfg=cfg,
                program=ask.program,
                girl_name=ask.girl_name,
                manager=ask.manager,
                passport_file_id=ask.passport_file_id,
            )
        else:
            scene = 2
            live = case.topic_thread_id
            # a swept topic self-heals through the existing rebuild (item 13)
            thread_id = (
                live
                if live is not None
                else await self._board.ensure_topic(case.id, operator_id=0)
            )
        # fix-5 F2-68 case-1: her analyses go in BEFORE the question, so the
        # doctor reads the evidence and then what is being asked of it. With no
        # collected set the package stays card + passport — byte-identical to f9.
        if ask.send_id is not None:
            cs = await self._reader.collected_set(ask.send_id)
            await self._delivery.deliver(
                cfg=cfg,
                case_id=case.id,
                thread_id=thread_id,
                messages=compose_delivery(cs, supplement=ask.supplement),
            )
        posted_id = await self._deliver_named(
            cfg,
            case,
            thread_id,
            text_ru=ask.text_ru,
            speaker=Speaker(name=ask.sender_name, role=SpeakerRole.MANAGER),
            files=list(ask.files),
            sender_id=ask.sender_id,
        )
        await self._case_repo.set_pending_question(case.id, value=True)
        logger.info(
            "doctor_question_born",
            case_id=case.id,
            contact_id=ask.contact_id,
            scene=scene,
            message_id=posted_id,
        )
        return posted_id

    async def cancel_question(
        self,
        *,
        contact_id: int,
        reason_ru: str,
        sender_name: str,
        sender_id: int | None,
    ) -> None:
        """f9 §4.9: the manager withdrew an unanswered question. The reason
        travels as a normal named message (never pinned); a question-stage topic
        flips ❓→🚫, a topic already in workup repaints nothing."""
        holder = self._registry.primary_for(DoctorDutyKind(_QUESTION_DUTY))
        if holder is None:
            msg = f"contact {contact_id} has no doctor-1 case"
            raise DoctorCaseNotFoundError(msg)
        cfg = self._registry.config_for(holder.tg_group_id)
        if cfg is None:
            msg = f"contact {contact_id} has no doctor-1 case"
            raise DoctorCaseNotFoundError(msg)
        case = await self._case_repo.by_contact_and_doctor(contact_id, holder.doctor_id)
        if case is None:
            msg = f"contact {contact_id} has no doctor-1 case"
            raise DoctorCaseNotFoundError(msg)
        thread_id = case.topic_thread_id
        if thread_id is None:
            thread_id = await self._board.ensure_topic(case.id, operator_id=0)
        await self._deliver_named(
            cfg,
            case,
            thread_id,
            text_ru=reason_ru,
            speaker=Speaker(name=sender_name, role=SpeakerRole.MANAGER),
            sender_id=sender_id,
        )
        snapshot = await self._case_repo.read_snapshot(case.id)
        if not snapshot.rounds and snapshot.question_card_mid is not None:
            await self._board.repaint_question_stage(case.id, glyph=_CANCELLED_GLYPH)
        await self._case_repo.set_pending_question(case.id, value=False)
        logger.info(
            "doctor_question_cancelled_surface",
            case_id=case.id,
            contact_id=contact_id,
        )

    async def _deliver_named(
        self,
        cfg: DoctorGroupConfig,
        case: DoctorCase,
        thread_id: int,
        *,
        text_ru: str,
        speaker: Speaker,
        files: Sequence[tuple[str, str]] = (),
        reply_to_message_id: int | None = None,
        sender_id: int | None = None,
    ) -> int:
        """The delivery half every named-message seam shares — manager
        message, question ask AND cancel reason (f9 §4.3): the files, then the
        relayed speech (F2-45: role icon + bold name + the words, HTML), each
        with its `delivered_refs` row. Returns the posted text message id."""
        from aiogram.types import ReplyParameters

        # f8c: `file` (single, legacy) + `files` (N, lab General relay) — each
        # posts per-kind + a FILE ref, before the text (the single-file contract).
        for file_id, kind in files:
            if kind == "photo":
                file_msg = await self._sender.send_photo(
                    cfg.tg_group_id, file_id, message_thread_id=thread_id
                )
            else:
                file_msg = await self._sender.send_document(
                    cfg.tg_group_id, file_id, message_thread_id=thread_id
                )
            await record_delivered_ref(
                self._delivered,
                chat_id=cfg.tg_group_id,
                message_id=file_msg.message_id,
                thread_id=thread_id,
                kind=DeliveredKind.FILE,
                ref={
                    "file_id": file_id,
                    "case_id": case.id,
                    "file_no": None,
                    "label": kind,
                },
                case_id=case.id,
            )
        posted = await self._sender.send_message(
            cfg.tg_group_id,
            message_thread_id=thread_id,
            text=compose_relayed_speech(speaker.role, speaker.name, text_ru),
            parse_mode="HTML",
            reply_parameters=(
                ReplyParameters(message_id=reply_to_message_id)
                if reply_to_message_id is not None
                else None
            ),
        )
        await record_delivered_ref(
            self._delivered,
            chat_id=cfg.tg_group_id,
            message_id=posted.message_id,
            thread_id=thread_id,
            kind=DeliveredKind.MANAGER_MSG,
            ref={"sender_id": sender_id, "event_id": None},
            case_id=case.id,
        )
        return int(posted.message_id)
