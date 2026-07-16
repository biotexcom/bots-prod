"""RelayExecutor — the ✅ press on a relay proposal (f7 §4.10/§4.12, fork B-ii).

A deterministic send from the fate ROW's payload — no model turn: the proposal
already previews the EXACT outgoing text + resolved files. Manager relays
re-resolve `assigned_to` at send time (edge 5 — a changed manager wins; none →
a visible failure note on the proposal, buttons kept, G7 retry) and deliver a
named DM (plain `bot.*` — DMs are not the 20/min group budget). Lab relays ride
`LabDispatcher.deliver` into the girl's lab topic, the UZ half Latin-guarded at
the seam, natively quoting the p-anchor. On success, in order: candidate event
→ `record_relay_sent` → fate CONFIRMED/EDITED_CONFIRMED → sent-stamp + strip.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

import structlog
from aiogram.types import InputMediaDocument, InputMediaPhoto, MediaUnion

from libs.core.timezone import now_tashkent
from libs.core.uzbek_latin import guard_uzbek_latin
from libs.flows.brain_dialog import confirm_keyboard
from libs.flows.observer_proposals import ProposalFate, append_sent_stamp
from libs.templates.observer import ObserverTemplates

if TYPE_CHECKING:
    from aiogram import Bot

    from apps.doctor.config import DoctorRegistry
    from apps.doctor.models.case import DoctorCase
    from apps.doctor.repositories.case_repo import DoctorCaseRepository
    from apps.doctor.services.dialog_service import TopicCase
    from libs.doctor_link import CandidateDoctorSink
    from libs.flows.observer_proposals import ObserverProposalsRepo, ProposalRow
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
        proposals: ObserverProposalsRepo,
        sink: CandidateDoctorSink,
        contacts: ContactByIdReader,
        checker: ManagerAuthChecker,
        lab_dispatcher: LabDispatcher,
        sender: GroupSender,
        case_repo: DoctorCaseRepository,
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

    async def execute(
        self, *, row: ProposalRow, presser_id: int, topic: TopicCase
    ) -> bool:
        """Deliver the relay; True = delivered (fate written), False = kept
        pending with its buttons (G7 retry)."""
        payload = row.payload
        recipient = str(payload.get("recipient", ""))
        doctor_name = self._doctor_name(topic.case)
        if recipient == "manager":
            sent_ids = await self._deliver_manager(row, topic, doctor_name)
            if sent_ids is None:
                return False
            recipient_name = await self._manager_name(topic.case)
        else:
            sent_ids = [await self._deliver_lab(row, topic, doctor_name)]
            recipient_name = ObserverTemplates.recipient_lab_name()
        event_id = await self._sink.doctor_message(
            contact_id=topic.case.contact_id,
            recipient=recipient,
            case_id=topic.case.id,
            doctor_id=topic.case.doctor_id,
            text_ru=str(payload.get("text_ru", "")),
            text_uz=str(payload.get("text", "")) if recipient == "lab" else "",
            sender_name=doctor_name,
            file_ids=[str(f) for f in payload.get("file_ids", [])],
            topic_message_id=row.proposal_msg_id or 0,
            group_key=row.id,
            answers_event_id=self._m_anchor(payload),
            dialog_id=None,
            created_by=presser_id,
        )
        await self._proposals.record_relay_sent(
            row.id,
            {
                "recipient": recipient,
                "sent_msg_ids": sent_ids,
                "sent_at": now_tashkent().isoformat(),
            },
        )
        first = await self._proposals.chain_first_payload(row.id)
        if first == row.payload:
            await self._proposals.set_fate(
                row.id,
                ProposalFate.CONFIRMED,
                actor_id=presser_id,
                effect_event_id=event_id,
            )
        else:
            await self._proposals.set_fate(
                row.id,
                ProposalFate.EDITED_CONFIRMED,
                actor_id=presser_id,
                edit_diff={"first": first, "final": row.payload},
                effect_event_id=event_id,
            )
        if row.proposal_msg_id is not None:
            await append_sent_stamp(
                self._sender,
                chat_id=row.chat_id,
                message_id=row.proposal_msg_id,
                body=str(payload.get("body") or payload.get("text_ru", "")),
                recipient_name=recipient_name,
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

    # -- delivery halves ----------------------------------------------------

    async def _deliver_manager(
        self, row: ProposalRow, topic: TopicCase, doctor_name: str
    ) -> list[int] | None:
        """The named DM to the girl's manager; None = no manager (note + G7)."""
        contact = await self._contacts.get_by_id(topic.case.contact_id)
        assigned = contact.assigned_to if contact is not None else None
        if assigned is None:
            await self._append_failure_note(row)
            logger.error(
                "observer_relay_no_manager",
                pid=row.id,
                case_id=topic.case.id,
                contact_id=topic.case.contact_id,
            )
            return None
        payload = row.payload
        text = f"{doctor_name}:\n{payload.get('text_ru', '')}"
        files = list(
            zip(
                [str(f) for f in payload.get("file_ids", [])],
                [str(k) for k in payload.get("file_kinds", [])],
                strict=False,
            )
        )
        return await self._compose_dm(assigned, text, files)

    async def _deliver_lab(
        self, row: ProposalRow, topic: TopicCase, doctor_name: str
    ) -> int:
        """The girl's LAB topic via the dispatcher (native reply to a p-anchor)."""
        payload = row.payload
        snapshot = await self._case_repo.read_snapshot(topic.case.id)
        send_id = snapshot.rounds[-1].send_id if snapshot.rounds else None
        reply_to: int | None = None
        ref = str(payload.get("answers_ref") or "")
        if ref.startswith("p"):
            anchor = await self._proposals.get(int(ref[1:]))
            if anchor is not None and anchor.relay is not None:
                sent = anchor.relay.get("sent_msg_ids") or []
                reply_to = int(sent[0]) if sent else None
        guarded = guard_uzbek_latin(
            str(payload.get("text", "")), field="relay_text_uz", case_id=topic.case.id
        )
        return await self._lab.deliver(
            send_id=send_id,
            text_uz=f"{doctor_name}:\n{guarded}",
            files=list(
                zip(
                    [str(f) for f in payload.get("file_ids", [])],
                    [str(k) for k in payload.get("file_kinds", [])],
                    strict=False,
                )
            ),
            reply_to_message_id=reply_to,
        )

    # -- helpers --------------------------------------------------------------

    async def _compose_dm(
        self, chat_id: int, text: str, files: list[tuple[str, str]]
    ) -> list[int]:
        """Locked rule 8: text + 1 file → one captioned send; text + N same-kind
        files → one album with the caption on the first item; a caption over
        `_CAPTION_MAX` (or mixed kinds) → the text message first, then bare
        files. DMs ride plain `bot.*` (not the group budget)."""
        ids: list[int] = []
        caption_fits = len(text) <= _CAPTION_MAX
        kinds = {k for _, k in files}
        if not files:
            msg = await self._bot.send_message(chat_id=chat_id, text=text)
            return [msg.message_id]
        if len(files) == 1 and caption_fits:
            fid, kind = files[0]
            sent = (
                await self._bot.send_photo(chat_id=chat_id, photo=fid, caption=text)
                if kind == "photo"
                else await self._bot.send_document(
                    chat_id=chat_id, document=fid, caption=text
                )
            )
            return [sent.message_id]
        if len(kinds) == 1 and len(files) > 1:
            media_kind = next(iter(kinds))
            media: list[MediaUnion] = []
            for i, (fid, _kind) in enumerate(files):
                cap = text if (i == 0 and caption_fits) else None
                media.append(
                    InputMediaPhoto(media=fid, caption=cap)
                    if media_kind == "photo"
                    else InputMediaDocument(media=fid, caption=cap)
                )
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
            sent = (
                await self._bot.send_photo(chat_id=chat_id, photo=fid)
                if kind == "photo"
                else await self._bot.send_document(chat_id=chat_id, document=fid)
            )
            ids.append(sent.message_id)
        return ids

    async def _append_failure_note(self, row: ProposalRow) -> None:
        """G7: append the visible failure note, KEEP the buttons for a retry."""
        if row.proposal_msg_id is None:
            return
        body = str(row.payload.get("body") or row.payload.get("text_ru", ""))
        await self._sender.edit_message_text(
            row.chat_id,
            row.proposal_msg_id,
            f"{body}\n\n{ObserverTemplates.relay_no_manager()}",
            reply_markup=confirm_keyboard(),
        )

    def _doctor_name(self, case: DoctorCase) -> str:
        row = (
            self._registry.duty_for(case.doctor_id, case.group_db_id)
            if case.group_db_id is not None
            else None
        ) or self._registry.duty_row_for_doctor(case.doctor_id)
        return row.doctor_full_name if row is not None else "—"

    async def _manager_name(self, case: DoctorCase) -> str:
        contact = await self._contacts.get_by_id(case.contact_id)
        assigned = contact.assigned_to if contact is not None else None
        if assigned is None:
            return "—"
        manager = await self._checker.get_by_telegram_id(assigned)
        return manager.pseudonym if manager is not None else str(assigned)

    @staticmethod
    def _m_anchor(payload: dict[str, Any]) -> int | None:
        ref = str(payload.get("answers_ref") or "")
        return int(ref[1:]) if ref.startswith("m") else None
