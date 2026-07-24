"""f7 §4.10/§4.12: the relay ✅ executor — a deterministic send from the fate
row's payload (fork B-ii). Manager relays re-resolve `assigned_to` NOW (edge 5)
and deliver a named DM; lab relays ride `LabDispatcher.deliver` with the UZ
half Latin-guarded and a native reply to the p-anchor. On success: exactly one
candidate event → relay stamp → fate CONFIRMED → sent-stamp → keyboard strip;
an unassigned manager keeps the buttons (G7)."""

from __future__ import annotations

from dataclasses import replace
from datetime import UTC, datetime
from typing import Any
from unittest.mock import AsyncMock, MagicMock

import asyncpg
import pytest
import structlog
from pydantic import ValidationError

from apps.doctor.config import DoctorGroupConfig, DoctorRegistry, DutyRow
from apps.doctor.models.case import DoctorCase
from apps.doctor.models.enums import DoctorDutyKind, DoctorGroupLabel
from apps.doctor.models.snapshot import CaseHeader, CaseRound, DoctorCaseSnapshot
from apps.doctor.repositories.case_repo import DoctorCaseRepository
from apps.doctor.services.dialog_service import TopicCase
from apps.doctor.services.relay_executor import RelayExecutor
from libs.doctor_link import CandidateDoctorSink
from libs.flows.delivered_refs import DeliveredKind, DeliveredRefsRepo
from libs.flows.observer_proposals import (
    ObserverProposalKind,
    ObserverProposalsRepo,
    ProposalConfidence,
    ProposalFate,
    ProposalRow,
)
from libs.lab_link import LabDispatcher, RelayOrigin
from libs.models.enums import SpeakerRole
from libs.repositories.protocols import ContactByIdReader, ManagerAuthChecker
from libs.telegram.group_sender import GroupSender
from libs.telegram.speech import compose_relayed_speech

pytestmark = [pytest.mark.asyncio]

_TG_GROUP = -100_1
_THREAD = 42
_CASE_ID = 11
_CONTACT_ID = 77
_MANAGER_TG = 4001
_PID = 900


def _registry() -> DoctorRegistry:
    return DoctorRegistry(
        groups=(
            DoctorGroupConfig(
                group_db_id=1, tg_group_id=_TG_GROUP, label=DoctorGroupLabel.DOCTOR_1
            ),
        ),
        duties=(
            DutyRow(
                duty_id=1,
                doctor_id=10,
                doctor_telegram_id=500,
                doctor_full_name="Иванова Наталья",
                duty=DoctorDutyKind.SURROGATE_VERDICT,
                group_db_id=1,
                tg_group_id=_TG_GROUP,
                is_primary=True,
            ),
        ),
    )


def _topic() -> TopicCase:
    case = DoctorCase(
        id=_CASE_ID,
        contact_id=_CONTACT_ID,
        doctor_id=10,
        topic_thread_id=_THREAD,
        pending_question=False,
        last_activity_at=datetime(2026, 7, 14, tzinfo=UTC),
        group_db_id=1,
    )
    cfg = DoctorGroupConfig(
        group_db_id=1, tg_group_id=_TG_GROUP, label=DoctorGroupLabel.DOCTOR_1
    )
    return TopicCase(case=case, cfg=cfg)


def _row(payload: dict[str, Any] | None = None) -> ProposalRow:
    base_payload: dict[str, Any] = {
        "recipient": "manager",
        "text": "Пусть уточнит дату родов",
        "text_ru": "Пусть уточнит дату родов",
        "file_nos": [3],
        "file_ids": ["f-oak"],
        "file_kinds": ["photo"],
        "answers_ref": None,
        "press_class": "qa",
        "body": "📨 Менеджеру:\nПусть уточнит дату родов",
    }
    if payload:
        base_payload.update(payload)
    return ProposalRow(
        id=_PID,
        contact_id=_CONTACT_ID,
        surface="doctor_1st",
        chat_id=_TG_GROUP,
        thread_id=_THREAD,
        kind=ObserverProposalKind.RELAY_OUT,
        confidence=ProposalConfidence.CONFIDENT,
        summary="s",
        payload=base_payload,
        trigger_span=None,
        brain_version="abc",
        model="sonnet",
        proposal_msg_id=610,
        fate=None,
        fate_at=None,
        fate_actor_id=None,
        fate_actor_role=None,
        edit_diff=None,
        superseded_by=None,
        wrong_role_presses=0,
        effect_event_id=None,
        relay=None,
        created_at=None,
    )


class _Deps:
    def __init__(self) -> None:
        self.bot = AsyncMock()
        self.bot.send_message.return_value = MagicMock(message_id=701)
        self.bot.send_photo.return_value = MagicMock(message_id=702)
        self.bot.send_document.return_value = MagicMock(message_id=703)
        self.bot.send_media_group.return_value = [
            MagicMock(message_id=704),
            MagicMock(message_id=705),
        ]
        self.sender = AsyncMock(spec=GroupSender)
        self.proposals = AsyncMock(spec=ObserverProposalsRepo)
        self.proposals.chain_first_payload.return_value = dict(_row().payload)
        self.sink = AsyncMock(spec=CandidateDoctorSink)
        self.sink.doctor_message.return_value = 888
        self.contacts = AsyncMock(spec=ContactByIdReader)
        self.contacts.get_by_id.return_value = MagicMock(assigned_to=_MANAGER_TG)
        self.checker = AsyncMock(spec=ManagerAuthChecker)
        self.checker.get_by_telegram_id.return_value = MagicMock(pseudonym="Айнура")
        self.lab = AsyncMock(spec=LabDispatcher)
        self.lab.deliver.return_value = 5001
        self.delivered = AsyncMock(spec=DeliveredRefsRepo)
        self.case_repo = AsyncMock(spec=DoctorCaseRepository)
        self.case_repo.read_snapshot.return_value = DoctorCaseSnapshot(
            header=CaseHeader(
                passport_file_id="pp", program="surrogate", girl_name="К. Камила"
            ),
            rounds=[CaseRound(no=1, kind="primary", send_id=55)],
        )

    def executor(self) -> RelayExecutor:
        return RelayExecutor(
            bot=self.bot,
            registry=_registry(),
            proposals=self.proposals,
            sink=self.sink,
            contacts=self.contacts,
            checker=self.checker,
            lab_dispatcher=self.lab,
            sender=self.sender,
            case_repo=self.case_repo,
            delivered=self.delivered,
        )


async def test_manager_relay_delivers_named_dm_and_writes_event(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    d = _Deps()
    frozen = datetime(2026, 7, 16, 12, 0, tzinfo=UTC)
    monkeypatch.setattr(
        "apps.doctor.services.relay_executor.now_tashkent", lambda: frozen
    )
    ok = await d.executor().execute(row=_row(), presser_id=500, topic=_topic())
    assert ok is True
    # named DM: the sender-name prefix is code-composed
    kw = d.bot.send_photo.await_args.kwargs
    assert kw["chat_id"] == _MANAGER_TG
    # F2-45: the doctor's words reach the manager in the ONE relayed-speech
    # format (🥼 + bold full name + blank line); DMs ride the bot's HTML default.
    assert kw["caption"] == compose_relayed_speech(
        SpeakerRole.DOCTOR, "Иванова Наталья", "Пусть уточнит дату родов"
    )
    ev = d.sink.doctor_message.await_args.kwargs
    assert ev["recipient"] == "manager"
    assert ev["group_key"] == _PID
    assert ev["topic_message_id"] == 610  # the proposal msg — the quote anchor
    # order: event → relay stamp → fate → DELETE the confirmation (f8a T7)
    d.proposals.record_relay_sent.assert_awaited_once()
    relay = d.proposals.record_relay_sent.await_args.args[1]
    assert relay["recipient"] == "manager" and relay["sent_msg_ids"]
    assert relay["sent_at"] == frozen.isoformat()  # frozen clock (testing.md #16)
    fate_args = d.proposals.set_fate.await_args
    assert fate_args.args == (_PID, ProposalFate.CONFIRMED)
    assert fate_args.kwargs["effect_event_id"] == 888
    # Owner revision 2026-07-18: the proposal message was deleted AT the press
    # (delete-at-press) — the executor no longer touches the group surface.
    d.bot.delete_messages.assert_not_awaited()
    d.sender.edit_message_text.assert_not_awaited()  # no stamp edit anymore


async def test_manager_relay_unassigned_pages_error_and_writes_nothing() -> None:
    # Owner revision 2026-07-18: the proposal screen is already gone — no note,
    # no buttons; the ERROR log pages the topic, recovery is a manual owner op.
    d = _Deps()
    d.contacts.get_by_id.return_value = MagicMock(assigned_to=None)
    with structlog.testing.capture_logs() as logs:
        ok = await d.executor().execute(row=_row(), presser_id=500, topic=_topic())
    assert ok is False
    assert any(
        e["event"] == "observer_relay_no_manager" and e["log_level"] == "error"
        for e in logs
    )
    d.sender.edit_message_text.assert_not_awaited()  # no group surface to touch
    d.sink.doctor_message.assert_not_awaited()
    d.proposals.set_fate.assert_not_awaited()


async def test_doctor_recipient_is_refused_loud() -> None:
    # f8c: recipient=doctor is a LAB-surface relay (delivered by the lab General
    # commit path) — reaching the doctor executor is a routing bug → raise LOUD.
    d = _Deps()
    with pytest.raises(ValueError, match="recipient=doctor"):
        await d.executor().execute(
            row=_row({"recipient": "doctor"}), presser_id=500, topic=_topic()
        )
    d.sender.send_message.assert_not_awaited()  # never delivered


async def test_lab_relay_delivers_uz_native_reply() -> None:
    d = _Deps()
    anchor_row = _row()
    anchor = ProposalRow(
        **{
            **{f: getattr(anchor_row, f) for f in anchor_row.__dataclass_fields__},
            "id": 800,
            "relay": {"sent_msg_ids": [4001], "recipient": "lab"},
        }
    )
    d.proposals.get.return_value = anchor
    row = _row(
        {
            "recipient": "lab",
            "text": "Natijani qayta tekshiring",
            "text_ru": "Перепроверьте результат",
            "answers_ref": "p800",
            "file_ids": [],
            "file_kinds": [],
            "file_nos": [],
        }
    )
    ok = await d.executor().execute(row=row, presser_id=500, topic=_topic())
    assert ok is True
    kw = d.lab.deliver.await_args.kwargs
    assert kw["send_id"] == 55  # the latest round's send
    assert kw["reply_to_message_id"] == 4001  # native reply to the p-anchor
    # F2-45: the same format on the lab half (the UZ text stays Latin-guarded).
    assert kw["text_uz"] == compose_relayed_speech(
        SpeakerRole.DOCTOR, "Иванова Наталья", "Natijani qayta tekshiring"
    )
    # f8c R4: the delivered question carries its origin so the lab's answer can
    # route back to this doctor.
    origin = kw["origin"]
    assert isinstance(origin, RelayOrigin)
    assert origin.pid == _PID
    assert origin.contact_id == _CONTACT_ID and origin.case_id == _CASE_ID
    ev = d.sink.doctor_message.await_args.kwargs
    assert ev["recipient"] == "lab"


@pytest.mark.parametrize(
    ("file_ids", "kinds", "caption_len", "expect"),
    [
        (["f-1"], ["photo"], 10, "single_captioned"),
        (["f-1", "f-2"], ["document", "document"], 10, "album_with_caption"),
        (["f-1", "f-2"], ["document", "document"], 2000, "text_then_album"),
    ],
)
async def test_composition_rules(
    file_ids: list[str], kinds: list[str], caption_len: int, expect: str
) -> None:
    d = _Deps()
    row = _row(
        {
            "file_ids": file_ids,
            "file_kinds": kinds,
            "file_nos": list(range(len(file_ids))),
            "text": "х" * caption_len,
            "text_ru": "х" * caption_len,
        }
    )
    ok = await d.executor().execute(row=row, presser_id=500, topic=_topic())
    assert ok is True
    if expect == "single_captioned":
        d.bot.send_photo.assert_awaited_once()
        assert d.bot.send_photo.await_args.kwargs["caption"]
        d.bot.send_message.assert_not_awaited()
    elif expect == "album_with_caption":
        d.bot.send_media_group.assert_awaited_once()
        media = d.bot.send_media_group.await_args.kwargs["media"]
        # fix-1 F2-55: the caption rides the LAST item (renders under the pack).
        assert media[-1].caption and not getattr(media[0], "caption", None)
        d.bot.send_message.assert_not_awaited()
    else:  # caption > 1024 → text message first, then the bare album
        d.bot.send_message.assert_awaited_once()
        d.bot.send_media_group.assert_awaited_once()
        media = d.bot.send_media_group.await_args.kwargs["media"]
        assert not getattr(media[0], "caption", None)


async def test_answering_relay_writes_answers_topic_message_id() -> None:
    d = _Deps()
    row = _row(
        {"answers_ref": "m345", "file_ids": [], "file_kinds": [], "file_nos": []}
    )
    ok = await d.executor().execute(row=row, presser_id=500, topic=_topic())
    assert ok is True
    ev = d.sink.doctor_message.await_args.kwargs
    assert ev["answers_event_id"] == 345  # the adapter resolves its topic msg id


async def test_telegram_failure_before_stamp_writes_nothing() -> None:
    # Post-work CR gap 2: the send died → the exception surfaces to the press
    # seam (which pages the error topic) and NO false bookkeeping is written —
    # no relay stamp, no candidate event, no fate.
    d = _Deps()
    d.bot.send_photo.side_effect = RuntimeError("telegram down")
    with pytest.raises(RuntimeError):
        await d.executor().execute(row=_row(), presser_id=500, topic=_topic())
    d.proposals.record_relay_sent.assert_not_awaited()
    d.sink.doctor_message.assert_not_awaited()
    d.proposals.set_fate.assert_not_awaited()


async def test_stamped_row_resumes_bookkeeping_without_resending() -> None:
    # Post-work CR: a retry press on a row whose relay stamp exists (delivery
    # landed, bookkeeping died) must NOT re-send — it resumes: event → fate →
    # sent-stamp, reusing the recorded message ids.
    d = _Deps()
    row = _row()
    stamped = replace(
        row,
        relay={
            "recipient": "manager",
            "sent_msg_ids": [702],
            "sent_at": "2026-07-16T12:00:00+05:00",
        },
    )
    ok = await d.executor().execute(row=stamped, presser_id=500, topic=_topic())
    assert ok is True
    d.bot.send_photo.assert_not_awaited()  # no duplicate DM
    d.bot.send_message.assert_not_awaited()
    d.proposals.record_relay_sent.assert_not_awaited()  # stamp already there
    d.sink.doctor_message.assert_awaited_once()  # the bookkeeping completes
    d.proposals.set_fate.assert_awaited_once()
    # Delete-at-press: the resume path has no group message left to delete.
    d.bot.delete_messages.assert_not_awaited()
    # f8b post-work reviewer finding: the resume leg still writes writer 4 —
    # the delivered DM's MANAGER_MSG ref lands via the re-resolved assigned DM.
    d.delivered.record.assert_awaited_once()
    ref_kw = d.delivered.record.await_args.kwargs
    assert ref_kw["chat_id"] == _MANAGER_TG
    assert ref_kw["message_id"] == 702


async def test_resume_with_event_marker_skips_sink_insert() -> None:
    # f8a §4.6: a retry press on a row whose relay already carries the event_id
    # marker reuses it — the sink is NOT re-inserted; the fate reuses the id.
    d = _Deps()
    stamped = replace(
        _row(),
        relay={
            "recipient": "manager",
            "sent_msg_ids": [702],
            "sent_at": "2026-07-16T12:00:00+05:00",
            "event_id": 555,
        },
    )
    ok = await d.executor().execute(row=stamped, presser_id=500, topic=_topic())
    assert ok is True
    d.sink.doctor_message.assert_not_awaited()  # no duplicate event
    d.proposals.record_relay_event_id.assert_not_awaited()  # already recorded
    assert d.proposals.set_fate.await_args.kwargs["effect_event_id"] == 555


async def test_marker_written_right_after_sink_insert() -> None:
    # f8a §4.6: on a fresh relay the marker is recorded immediately after the
    # sink insert, before the fate — a crash between them resumes cleanly.
    d = _Deps()
    order: list[str] = []

    async def _sink(**_k: object) -> int:
        order.append("sink")
        return 888

    async def _record(*_a: object, **_k: object) -> None:
        order.append("record")

    async def _fate(*_a: object, **_k: object) -> None:
        order.append("fate")

    d.sink.doctor_message.side_effect = _sink
    d.proposals.record_relay_event_id.side_effect = _record
    d.proposals.set_fate.side_effect = _fate
    await d.executor().execute(row=_row(), presser_id=500, topic=_topic())
    assert order[:3] == ["sink", "record", "fate"]


async def test_video_relay_keeps_native_playback() -> None:
    # Post-work CR (type review #7): a relayed УЗИ video rides send_video /
    # InputMediaVideo — never send_document (playback would be lost).
    d = _Deps()
    d.bot.send_video = AsyncMock(return_value=MagicMock(message_id=706))
    row = _row({"file_ids": ["f-vid"], "file_kinds": ["video"]})
    d.proposals.chain_first_payload.return_value = dict(row.payload)
    ok = await d.executor().execute(row=row, presser_id=500, topic=_topic())
    assert ok is True
    d.bot.send_video.assert_awaited_once()
    d.bot.send_document.assert_not_awaited()


async def test_relay_executor_records_dm_refs_with_event_id() -> None:
    # f8b row 16 writer 4: each delivered DM message writes one MANAGER_MSG
    # ref carrying the REAL doctor_message event id (known at the write point).
    d = _Deps()
    ok = await d.executor().execute(row=_row(), presser_id=500, topic=_topic())
    assert ok is True
    assert d.delivered.record.await_count >= 1
    for call in d.delivered.record.await_args_list:
        kw = call.kwargs
        assert kw["kind"] is DeliveredKind.MANAGER_MSG
        assert kw["chat_id"] == _MANAGER_TG  # the DM chat
        assert kw["thread_id"] is None
        assert kw["ref"] == {"sender_id": 500, "event_id": 888}


async def test_relay_executor_delivery_survives_ref_write_failure() -> None:
    # C15: a DB failure on the ref write never breaks the delivery.
    d = _Deps()
    d.delivered.record.side_effect = asyncpg.PostgresError("boom")
    ok = await d.executor().execute(row=_row(), presser_id=500, topic=_topic())
    assert ok is True
    d.proposals.set_fate.assert_awaited_once()


async def test_unknown_recipient_row_raises_loud() -> None:
    # f8b §4.7: an unknown recipient is a LOUD ValidationError at parse — the
    # press handler's except pages the topic; NEVER a silent lab-route.
    d = _Deps()
    row = _row({"recipient": "girl"})
    with pytest.raises(ValidationError):
        await d.executor().execute(row=row, presser_id=500, topic=_topic())
    d.bot.send_message.assert_not_awaited()
    d.lab.deliver.assert_not_awaited()
    d.proposals.set_fate.assert_not_awaited()


async def test_non_relay_row_reaching_executor_raises_loud() -> None:
    # A VERDICT row routed into the relay executor is a routing bug — ValueError.
    d = _Deps()
    row = replace(
        _row(), kind=ObserverProposalKind.VERDICT, payload={"body": "verdict text"}
    )
    with pytest.raises(ValueError, match="not a relay payload"):
        await d.executor().execute(row=row, presser_id=500, topic=_topic())
    d.proposals.set_fate.assert_not_awaited()
