"""RelayExecutor — the ✅ press on a relay proposal (f7 §4.10/§4.12, fork B-ii).

A deterministic send from the fate ROW's payload — no model turn: the proposal
already previews the EXACT outgoing text + resolved files. Manager relays
re-resolve `assigned_to` at send time (edge 5 — a changed manager wins; none →
a paged error — the proposal's keyboard is stripped at the press (F2-53 §8), so
there is no group retry affordance) and deliver NOTHING directly: change 17b
retired the named DM, because change 17 made the correspondence thread post on
arrival and the two together put the same words twice in the same chat. The
manager-lane delivery IS the `doctor_message` event below. Lab relays ride
`LabDispatcher.deliver` into the
girl's lab topic, the UZ half Latin-guarded at the seam, natively quoting the
p-anchor. On success, in order: delivery → `record_relay_sent` (immediately —
the stamp is the retry-safety marker) → candidate event → fate
CONFIRMED/EDITED_CONFIRMED (the fate row + journal event are the record; the
confirmation stays on screen, keyboard-stripped at the press — F2-53 §8); a
resumed press on a stamped row
(conductor restart re-run) resumes the bookkeeping instead of re-sending.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, assert_never

import structlog

from libs.core.timezone import now_tashkent
from libs.core.uzbek_latin import guard_uzbek_latin
from libs.flows.delivered_refs import DeliveredKind, record_delivered_ref
from libs.flows.observer_proposals import (
    RelayOutPayload,
    parse_payload,
    write_confirmed_fate,
)
from libs.lab_link import RelayOrigin
from libs.models.enums import SpeakerRole
from libs.telegram.media_albums import FilePair
from libs.telegram.speech import compose_relayed_speech

if TYPE_CHECKING:
    from aiogram import Bot

    from apps.doctor.config import DoctorRegistry, DutyRow
    from apps.doctor.models.case import DoctorCase
    from apps.doctor.repositories.case_repo import DoctorCaseRepository
    from apps.doctor.services.dialog_service import TopicCase
    from libs.doctor_link import CandidateDoctorSink
    from libs.flows.delivered_refs import DeliveredRefsRepo
    from libs.flows.observer_proposals import ProposalPressSide, ProposalRow
    from libs.lab_link import LabDispatcher
    from libs.repositories.protocols import ContactByIdReader, ManagerAuthChecker
    from libs.telegram.group_sender import GroupSender

logger = structlog.get_logger(__name__)


class RelayExecutor:
    """One press = one deterministic delivery from the proposal row."""

    __slots__ = (
        "_bot",
        "_case_repo",
        "_checker",
        "_contacts",
        "_delivered",
        "_lab",
        "_proposals",
        "_registry",
        "_sender",
        "_sink",
    )

    def __init__(  # noqa: PLR0913 — the executor bundles every delivery seam
        self,
        *,
        bot: Bot,
        registry: DoctorRegistry,
        proposals: ProposalPressSide,
        sink: CandidateDoctorSink,
        contacts: ContactByIdReader,
        checker: ManagerAuthChecker,
        lab_dispatcher: LabDispatcher,
        sender: GroupSender,
        case_repo: DoctorCaseRepository,
        delivered: DeliveredRefsRepo,
    ) -> None:
        self._bot = bot
        self._registry = registry
        self._proposals = proposals
        self._sink = sink
        self._contacts = contacts
        self._checker = checker
        self._lab = lab_dispatcher
        self._sender = sender
        self._case_repo = case_repo
        self._delivered = delivered

    async def _deliver_fresh(
        self,
        row: ProposalRow,
        payload: RelayOutPayload,
        topic: TopicCase,
        doctor_name: str,
        duty_row: DutyRow | None,
    ) -> tuple[int | None, list[int]] | None:
        """First delivery of a fresh press: (assigned_dm, sent_ids), or None when
        the manager target cannot be resolved. Exhaustive over the (post-guard)
        recipient Literal — a 4th member added later is a type-check error HERE,
        not a silent lab-fallthrough (post-work type-design review #3)."""
        assigned_dm: int | None
        sent_ids: list[int]
        match payload.recipient:
            case "manager":
                assigned_dm = await self._deliver_manager(row, topic)
                if assigned_dm is None:
                    return None
                sent_ids = []
            case "lab":
                assigned_dm = None
                lab_msg_id = await self._deliver_lab(
                    row, payload, topic, doctor_name, duty_row
                )
                if lab_msg_id is None:
                    return None
                sent_ids = [lab_msg_id]
            case "doctor":
                # Already refused by execute()'s LOUD guard before dispatch.
                raise AssertionError("unreachable — doctor guard runs first")
            case _:
                assert_never(payload.recipient)
        await self._record_sent(row.id, payload.recipient, sent_ids)
        return assigned_dm, sent_ids

    async def execute(
        self, *, row: ProposalRow, presser_id: int, topic: TopicCase
    ) -> bool:
        """Deliver the relay; True = delivered (fate written), False = kept
        pending — with NO group retry affordance (the press already stripped
        the keyboard; recovery is a manual owner op, cf. the module head)."""
        payload = parse_payload(row.kind, row.payload)
        if not isinstance(payload, RelayOutPayload):
            # A non-relay payload reaching the relay executor is a routing bug —
            # raise LOUD (the press handler's except pages the error topic).
            raise ValueError(
                f"proposal {row.id} kind={row.kind.value} is not a relay payload"
            )
        recipient = payload.recipient
        if recipient == "doctor":
            # f8c: recipient=doctor is a LAB-surface relay (the lab answering a
            # doctor's question) — delivered by the lab General commit path, never
            # by the doctor executor. Reaching here is a routing bug — raise LOUD.
            raise ValueError(
                f"proposal {row.id} recipient=doctor is a lab-surface relay "
                "— not deliverable by the doctor executor"
            )
        duty_row = self._doctor_row(topic.case)
        doctor_name = duty_row.doctor_full_name if duty_row is not None else "—"
        assigned_dm: int | None = None
        resumed_event_id: int | None = None
        if row.relay is not None:
            # Post-work CR: a prior press already DELIVERED but died in the
            # bookkeeping below (the relay stamp is written right after the
            # send) — never re-send; resume with the recorded message ids.
            sent_ids = [int(i) for i in row.relay.get("sent_msg_ids", [])]
            logger.warning(
                "observer_relay_resumed_after_partial_failure",
                pid=row.id,
                case_id=topic.case.id,
                sent_msg_ids=sent_ids,
            )
            raw_ev = row.relay.get("event_id")
            resumed_event_id = int(raw_ev) if raw_ev is not None else None
            if recipient == "manager" and sent_ids:
                # Post-work reviewer finding: without this, the resume leg
                # skips writer 4 FOREVER (every later press of this row
                # resumes) — the delivered DM would never map back on a
                # reply. Re-resolve the assigned DM the way _deliver_manager
                # does; the reassigned-mid-press window is seconds wide and
                # a MANAGER_MSG ref tolerates it.
                contact = await self._contacts.get_by_id(topic.case.contact_id)
                assigned_dm = contact.assigned_to if contact is not None else None
        else:
            fresh = await self._deliver_fresh(
                row, payload, topic, doctor_name, duty_row
            )
            if fresh is None:
                return False
            assigned_dm, sent_ids = fresh
        # f8a §4.6: the doctor_message event is written ONCE — a killed-then-
        # resumed press reuses the recorded event id (the marker is stamped the
        # moment the sink insert returns) instead of duplicating the event.
        if resumed_event_id is not None:
            event_id = resumed_event_id
        else:
            event_id = await self._sink.doctor_message(
                contact_id=topic.case.contact_id,
                recipient=recipient,
                case_id=topic.case.id,
                doctor_id=topic.case.doctor_id,
                text_ru=payload.text_ru,
                text_uz=payload.text if recipient == "lab" else "",
                sender_name=doctor_name,
                file_ids=payload.file_ids,
                topic_message_id=row.proposal_msg_id or 0,
                group_key=row.id,
                answers_event_id=self._m_anchor(payload),
                dialog_id=None,
                created_by=presser_id,
            )
            await self._proposals.record_relay_event_id(row.id, int(event_id))
        # f8b row 16 writer 4: one MANAGER_MSG ref per delivered DM message —
        # written once the REAL doctor_message event id is known (C5). The
        # lab leg's refs are written by the lab deliver seam itself.
        if assigned_dm is not None:
            for mid in sent_ids:
                await record_delivered_ref(
                    self._delivered,
                    chat_id=assigned_dm,
                    message_id=mid,
                    thread_id=None,
                    kind=DeliveredKind.MANAGER_MSG,
                    ref={
                        "sender_id": (
                            duty_row.doctor_telegram_id
                            if duty_row is not None
                            else None
                        ),
                        "event_id": int(event_id),
                    },
                    pid=row.id,
                )
        await write_confirmed_fate(
            self._proposals, row, presser_id=presser_id, effect_event_id=event_id
        )
        logger.info(
            "observer_proposal_confirmed",
            pid=row.id,
            kind=row.kind.value,
            case_id=topic.case.id,
            contact_id=topic.case.contact_id,
            recipient=recipient,
            manager_id=presser_id,
        )
        return True

    async def _record_sent(self, pid: int, recipient: str, sent_ids: list[int]) -> None:
        """Stamp the relay right AFTER the send (post-work CR): the stamp is
        what lets a retry press resume the bookkeeping instead of re-sending."""
        await self._proposals.record_relay_sent(
            pid,
            {
                "recipient": recipient,
                "sent_msg_ids": sent_ids,
                "sent_at": now_tashkent().isoformat(),
            },
        )

    # -- delivery halves ----------------------------------------------------

    async def _deliver_manager(self, row: ProposalRow, topic: TopicCase) -> int | None:
        """Resolve the girl's assigned manager, or None (paged — the proposal's
        keyboard is already stripped, so a retry press is impossible; recovery
        is a manual owner op).

        Change 17b: the named DM is GONE. It was the doctor's ONLY delivery while
        the thread had no production caller; now that change 17 posts the thread
        on arrival, sending both put the same words twice in the same chat. The
        `MANAGER_MSG` refs it wrote were never read — no handler in the manager's
        private chat resolves an inbound reply — so no reply path dies with it;
        the thread's [Ответить] is the one that works. The manager is still
        resolved, because a girl with none must page rather than deliver.
        """
        contact = await self._contacts.get_by_id(topic.case.contact_id)
        assigned = contact.assigned_to if contact is not None else None
        if assigned is None:
            logger.error(
                "observer_relay_no_manager",
                pid=row.id,
                case_id=topic.case.id,
                contact_id=topic.case.contact_id,
            )
            return None
        return assigned

    async def _deliver_lab(
        self,
        row: ProposalRow,
        payload: RelayOutPayload,
        topic: TopicCase,
        doctor_name: str,
        duty_row: DutyRow | None,
    ) -> int | None:
        """The girl's LAB topic via the dispatcher (native reply to a p-anchor).
        The lab deliver seam writes the delivered_refs rows itself — the duty
        doctor rides as `sender_id` (f8b row 16).

        None when this case has no lab round: fix-3 §4.19 closed the General
        thread, so a girl who was never dispatched has NO lab destination. The
        proposal is then KEPT PENDING (the `_deliver_manager` no-manager shape)
        — the doctor's question is not lost, and the owner is paged."""
        snapshot = await self._case_repo.read_snapshot(topic.case.id)
        send_id = snapshot.rounds[-1].send_id if snapshot.rounds else None
        if send_id is None:
            logger.error(
                "relay_lab_no_send",
                pid=row.id,
                case_id=topic.case.id,
                contact_id=topic.case.contact_id,
            )
            return None
        reply_to: int | None = None
        ref = payload.answers_ref or ""
        if ref.startswith("p"):
            anchor = await self._proposals.get(int(ref[1:]))
            if anchor is not None and anchor.relay is not None:
                sent = anchor.relay.get("sent_msg_ids") or []
                reply_to = int(sent[0]) if sent else None
        guarded = guard_uzbek_latin(
            payload.text, field="relay_text_uz", case_id=topic.case.id
        )
        # f8c R4: stamp where this question came from so the lab's ANSWER can
        # route back to this doctor (dormant at f8 — the girl-bound lab deliver is
        # the live path; the origin rides for Task 12's back-route resolution).
        origin = RelayOrigin(
            pid=row.id,
            contact_id=topic.case.contact_id,
            case_id=topic.case.id,
            duty=duty_row.duty.value if duty_row is not None else None,
            doctor_group_id=duty_row.tg_group_id if duty_row is not None else None,
        )
        return await self._lab.deliver(
            send_id=send_id,
            text_uz=compose_relayed_speech(SpeakerRole.DOCTOR, doctor_name, guarded),
            files=self._files(payload),
            reply_to_message_id=reply_to,
            sender_id=duty_row.doctor_telegram_id if duty_row is not None else None,
            origin=origin,
        )

    # -- helpers --------------------------------------------------------------

    @staticmethod
    def _files(payload: RelayOutPayload) -> list[FilePair]:
        """The row's `(file_id, kind)` pairs, in the shape
        `LabDispatcher.deliver` needs (change 17b left the lab leg its only
        consumer). `strict=False` kept: legacy rows may carry uneven
        id/kind lists."""
        return list(zip(payload.file_ids, payload.file_kinds, strict=False))

    def _doctor_row(self, case: DoctorCase) -> DutyRow | None:
        """ONE duty-row resolve — name AND telegram id come from it (f8b T5)."""
        return (
            self._registry.duty_for(case.doctor_id, case.group_db_id)
            if case.group_db_id is not None
            else None
        ) or self._registry.duty_row_for_doctor(case.doctor_id)

    async def _manager_name(self, case: DoctorCase) -> str:
        contact = await self._contacts.get_by_id(case.contact_id)
        assigned = contact.assigned_to if contact is not None else None
        if assigned is None:
            return "—"
        manager = await self._checker.get_by_telegram_id(assigned)
        return manager.pseudonym if manager is not None else str(assigned)

    @staticmethod
    def _m_anchor(payload: RelayOutPayload) -> int | None:
        ref = payload.answers_ref or ""
        return int(ref[1:]) if ref.startswith("m") else None
