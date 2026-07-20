"""RelayExecutor — the ✅ press on a relay proposal (f7 §4.10/§4.12, fork B-ii).

A deterministic send from the fate ROW's payload — no model turn: the proposal
already previews the EXACT outgoing text + resolved files. Manager relays
re-resolve `assigned_to` at send time (edge 5 — a changed manager wins; none →
a paged error, no group surface — owner revision 2026-07-18: the proposal
screen is deleted AT the press) and deliver a named DM (plain `bot.*` — DMs are
not the 20/min group budget). Lab relays ride `LabDispatcher.deliver` into the
girl's lab topic, the UZ half Latin-guarded at the seam, natively quoting the
p-anchor. On success, in order: delivery → `record_relay_sent` (immediately —
the stamp is the retry-safety marker) → candidate event → fate
CONFIRMED/EDITED_CONFIRMED (the fate row + journal event are the record; the
confirmation left the group at the press); a resumed press on a stamped row
(conductor restart re-run) resumes the bookkeeping instead of re-sending.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

import structlog
from aiogram.types import MediaUnion

from libs.core.timezone import now_tashkent
from libs.core.uzbek_latin import guard_uzbek_latin
from libs.flows.delivered_refs import DeliveredKind, record_delivered_ref
from libs.flows.observer_proposals import (
    RelayOutPayload,
    parse_payload,
    write_confirmed_fate,
)
from libs.lab_link import RelayOrigin
from libs.telegram.media_albums import FilePair, input_media_for

if TYPE_CHECKING:
    from aiogram import Bot
    from aiogram.types import Message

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

_CAPTION_MAX = 1024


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

    async def execute(
        self, *, row: ProposalRow, presser_id: int, topic: TopicCase
    ) -> bool:
        """Deliver the relay; True = delivered (fate written), False = kept
        pending with its buttons (G7 retry)."""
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
        elif recipient == "manager":
            delivered = await self._deliver_manager(row, payload, topic, doctor_name)
            if delivered is None:
                return False
            assigned_dm, sent_ids = delivered
            await self._record_sent(row.id, recipient, sent_ids)
        else:
            sent_ids = [
                await self._deliver_lab(row, payload, topic, doctor_name, duty_row)
            ]
            await self._record_sent(row.id, recipient, sent_ids)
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

    async def _deliver_manager(
        self,
        row: ProposalRow,
        payload: RelayOutPayload,
        topic: TopicCase,
        doctor_name: str,
    ) -> tuple[int, list[int]] | None:
        """The named DM to the girl's manager — (assigned DM chat, sent ids);
        None = no manager (paged — the proposal screen is already gone,
        recovery is a manual owner op)."""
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
        text = f"{doctor_name}:\n{payload.text_ru}"
        ids = await self._compose_dm(assigned, text, self._files(payload))
        return assigned, ids

    async def _deliver_lab(
        self,
        row: ProposalRow,
        payload: RelayOutPayload,
        topic: TopicCase,
        doctor_name: str,
        duty_row: DutyRow | None,
    ) -> int:
        """The girl's LAB topic via the dispatcher (native reply to a p-anchor).
        The lab deliver seam writes the delivered_refs rows itself — the duty
        doctor rides as `sender_id` (f8b row 16)."""
        snapshot = await self._case_repo.read_snapshot(topic.case.id)
        send_id = snapshot.rounds[-1].send_id if snapshot.rounds else None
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
            text_uz=f"{doctor_name}:\n{guarded}",
            files=self._files(payload),
            reply_to_message_id=reply_to,
            sender_id=duty_row.doctor_telegram_id if duty_row is not None else None,
            origin=origin,
        )

    # -- helpers --------------------------------------------------------------

    @staticmethod
    def _files(payload: RelayOutPayload) -> list[FilePair]:
        """The row's `(file_id, kind)` pairs, both delivery halves' shared
        shape for `_compose_dm` / `LabDispatcher.deliver`. `strict=False` kept:
        legacy rows may carry uneven id/kind lists."""
        return list(zip(payload.file_ids, payload.file_kinds, strict=False))

    async def _compose_dm(
        self, chat_id: int, text: str, files: list[FilePair]
    ) -> list[int]:
        """Locked rule 8: text + 1 file → one captioned send; text + N same-kind
        files → one album with the caption on the first item; a caption over
        `_CAPTION_MAX` (or mixed kinds) → the text message first, then bare
        files. Kinds are the snapshot 3-way (photo/video/document). DMs ride
        plain `bot.*` (not the group budget)."""
        ids: list[int] = []
        caption_fits = len(text) <= _CAPTION_MAX
        kinds = {k for _, k in files}
        if not files:
            msg = await self._bot.send_message(chat_id=chat_id, text=text)
            return [msg.message_id]
        if len(files) == 1 and caption_fits:
            fid, kind = files[0]
            sent = await self._send_one(chat_id, fid, kind, caption=text)
            return [sent.message_id]
        if len(kinds) == 1 and len(files) > 1:
            media_kind = next(iter(kinds))
            media: list[MediaUnion] = []
            for i, (fid, _kind) in enumerate(files):
                cap = text if (i == 0 and caption_fits) else None
                media.append(input_media_for(media_kind, fid, cap))
            if not caption_fits:
                msg = await self._bot.send_message(chat_id=chat_id, text=text)
                ids.append(msg.message_id)
            sent_group = await self._bot.send_media_group(chat_id=chat_id, media=media)
            ids.extend(m.message_id for m in sent_group)
            return ids
        # mixed kinds, or one file with an oversize caption: text first, then bare
        msg = await self._bot.send_message(chat_id=chat_id, text=text)
        ids.append(msg.message_id)
        for fid, kind in files:
            sent = await self._send_one(chat_id, fid, kind, caption=None)
            ids.append(sent.message_id)
        return ids

    async def _send_one(
        self, chat_id: int, fid: str, kind: str, *, caption: str | None
    ) -> Message:
        """One file by its snapshot kind (post-work CR: `video` keeps native
        playback — the snapshot registry is a photo/document/video 3-way,
        УЗИ videos are real relay content)."""
        if kind == "photo":
            return await self._bot.send_photo(
                chat_id=chat_id, photo=fid, caption=caption
            )
        if kind == "video":
            return await self._bot.send_video(
                chat_id=chat_id, video=fid, caption=caption
            )
        return await self._bot.send_document(
            chat_id=chat_id, document=fid, caption=caption
        )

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
