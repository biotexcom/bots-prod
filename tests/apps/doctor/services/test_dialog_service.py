"""DoctorDialogService first-turn prompt — the f7 observer STATE lines ride the
STATE block when proposal rows exist and vanish when none do (design §4.2)."""

from __future__ import annotations

from typing import Any, cast
from unittest.mock import AsyncMock, MagicMock

import pytest

from apps.doctor.models.enums import SpeakerRole
from apps.doctor.models.snapshot import CaseHeader, DoctorCaseSnapshot
from apps.doctor.services.dialog_service import DoctorDialogService, TopicCase
from apps.doctor.services.speakers import Speaker
from libs.flows.observer_proposals import (
    ObserverProposalKind,
    ProposalConfidence,
    ProposalRow,
)
from libs.flows.topic_turns import TopicLine


def _proposal_row(pid: int, **over: Any) -> ProposalRow:
    base: dict[str, Any] = {
        "id": pid,
        "contact_id": None,
        "surface": "doctor_1st",
        "chat_id": -100,
        "thread_id": 7,
        "kind": ObserverProposalKind.RELAY_OUT,
        "confidence": ProposalConfidence.CONFIDENT,
        "summary": f"summary {pid}",
        "payload": {},
        "trigger_span": {},
        "brain_version": "abc1234",
        "model": "sonnet-5",
        "proposal_msg_id": None,
        "fate": None,
        "fate_at": None,
        "fate_actor_id": None,
        "fate_actor_role": None,
        "edit_diff": None,
        "superseded_by": None,
        "wrong_role_presses": 0,
        "effect_event_id": None,
        "relay": None,
        "created_at": None,
    }
    base.update(over)
    return ProposalRow(**base)


def _service(
    proposals: AsyncMock, delivered: AsyncMock | None = None
) -> tuple[DoctorDialogService, TopicCase]:
    registry = MagicMock()
    registry.routing_duty_for_doctor.return_value = None
    case_repo = AsyncMock()
    snapshot = MagicMock()
    snapshot.header.passport_name = "Girl"
    snapshot.header.girl_name = "Girl"
    snapshot.header.program = "donor"
    case_repo.read_snapshot.return_value = snapshot
    history = AsyncMock()
    history.case_brain_facts.return_value = MagicMock(history="HISTORY:\nh")
    if delivered is None:
        delivered = AsyncMock()
        delivered.get_many.return_value = {}
    svc = DoctorDialogService(
        registry=registry,
        case_repo=case_repo,
        registry_repo=AsyncMock(),
        checker=AsyncMock(),
        history=history,
        collected=AsyncMock(),
        proposals=proposals,
        delivered=delivered,
    )
    case = MagicMock()
    case.id = 11
    case.contact_id = 22
    case.group_db_id = None
    case.doctor_id = 5
    cfg = MagicMock()
    cfg.tg_group_id = -100500
    return svc, TopicCase(case=case, cfg=cfg)


def _entries() -> list[tuple[Speaker, TopicLine]]:
    line = TopicLine(
        message_id=10,
        from_id=5,
        text="hello",
        surface="doctor_1st",
        ts="2026-07-16T10:00:00+05:00",
    )
    return [(Speaker(name="Doc", role=SpeakerRole.DOCTOR), line)]


@pytest.fixture(autouse=True)
def _patch_state_builders(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(
        "apps.doctor.services.dialog_service.build_verdict_state",
        lambda **_kw: "state-line-1",
    )
    monkeypatch.setattr(
        "apps.doctor.services.dialog_service.latest_round", lambda _s: None
    )


async def test_first_turn_prompt_carries_observer_state_lines() -> None:
    proposals = AsyncMock()
    proposals.pending_for_topic.return_value = [
        _proposal_row(1, kind=ObserverProposalKind.VERDICT)
    ]
    proposals.open_relays.return_value = [_proposal_row(2)]
    proposals.recent_confirmed_relays.return_value = [_proposal_row(3)]
    svc, topic = _service(proposals)

    prompt = await svc.compose_batch(
        topic, _entries(), first_turn=True, rebuild=False, thread_id=7
    )

    assert "pending proposal: [p1]" in prompt
    assert "open questions: [p2]" in prompt
    assert "recent relays: [p3]" in prompt
    # the lines live INSIDE the STATE block (before INPUT)
    assert prompt.index("pending proposal:") < prompt.index("INPUT:")
    proposals.pending_for_topic.assert_awaited_once_with(-100500, 7)
    proposals.open_relays.assert_awaited_once_with(-100500, 7)
    proposals.recent_confirmed_relays.assert_awaited_once_with(-100500, 7)


async def test_first_turn_prompt_without_rows_adds_no_observer_lines() -> None:
    proposals = AsyncMock()
    proposals.pending_for_topic.return_value = []
    proposals.open_relays.return_value = []
    proposals.recent_confirmed_relays.return_value = []
    svc, topic = _service(proposals)

    prompt = await svc.compose_batch(
        topic, _entries(), first_turn=True, rebuild=False, thread_id=7
    )

    assert "pending proposal:" not in prompt
    assert "open questions:" not in prompt
    assert "recent relays:" not in prompt
    assert "STATE:\nstate-line-1" in prompt


async def test_later_turns_never_query_proposals() -> None:
    proposals = AsyncMock()
    svc, topic = _service(proposals)

    prompt = await svc.compose_batch(
        topic, _entries(), first_turn=False, rebuild=False, thread_id=7
    )

    assert prompt.startswith("INPUT:")
    proposals.pending_for_topic.assert_not_awaited()


async def test_incoming_open_questions_join_the_state_lines() -> None:
    # f7 Task 9: the manager's unanswered questions arrive pre-tokenized from
    # CaseBrainFacts and ride the `open questions:` STATE line.
    proposals = AsyncMock()
    proposals.pending_for_topic.return_value = []
    proposals.open_relays.return_value = []
    proposals.recent_confirmed_relays.return_value = []
    svc, topic = _service(proposals)
    facts = MagicMock(history="HISTORY:\nh")
    facts.open_questions_ru = ("[m44] Когда роды были?",)
    cast(AsyncMock, svc._history).case_brain_facts.return_value = facts

    prompt = await svc.compose_batch(
        topic, _entries(), first_turn=True, rebuild=False, thread_id=7
    )
    assert "open questions: [m44] Когда роды были?" in prompt


async def test_compose_batch_resolves_reply_to_delivered_file() -> None:
    # f8b row 17: a reply onto a bot-delivered FILE composes the resolved
    # reference, not the raw quote.
    from libs.flows.delivered_refs import DeliveredKind, DeliveredRef

    delivered = AsyncMock()
    delivered.get_many.return_value = {
        555: DeliveredRef(
            chat_id=-100500,
            message_id=555,
            thread_id=7,
            kind=DeliveredKind.FILE,
            ref={"file_no": 3, "label": "analysis_form"},
        ),
    }
    svc, topic = _service(AsyncMock(), delivered)
    line = TopicLine(
        message_id=10,
        from_id=5,
        text="это её результат",
        surface="doctor_1st",
        ts="2026-07-16T10:00:00+05:00",
        reply_to_message_id=555,
        reply_quote="старый текст",
    )
    entries = [(Speaker(name="Doc", role=SpeakerRole.DOCTOR), line)]
    prompt = await svc.compose_batch(
        topic, entries, first_turn=False, rebuild=False, thread_id=7
    )
    assert "(reply to: file 3 — analysis_form)" in prompt
    assert "старый текст" not in prompt  # the raw quote was replaced
    delivered.get_many.assert_awaited_once_with(-100500, [555])


async def test_compose_batch_keeps_quote_when_unresolved() -> None:
    # No delivered ref for the replied-to message → the raw quote survives.
    delivered = AsyncMock()
    delivered.get_many.return_value = {}
    svc, topic = _service(AsyncMock(), delivered)
    line = TopicLine(
        message_id=10,
        from_id=5,
        text="re",
        surface="doctor_1st",
        ts="2026-07-16T10:00:00+05:00",
        reply_to_message_id=555,
        reply_quote="старый текст",
    )
    entries = [(Speaker(name="Doc", role=SpeakerRole.DOCTOR), line)]
    prompt = await svc.compose_batch(
        topic, entries, first_turn=False, rebuild=False, thread_id=7
    )
    assert "(reply to: «старый текст»)" in prompt


# -- f8a press-side service methods (real registry) --------------------------

_G1_TG, _G1_DB = -100_1, 1
_DOCTOR1_TG = 500  # group-1 duty doctor (doctor_partners.id 10)
_CHIEF_TG = 700  # verdict_override (id 30)
_NURSE_TG = 800
_STRANGER_TG = 900


def _press_service(*, is_nurse: bool = False) -> tuple[DoctorDialogService, TopicCase]:
    from apps.doctor.config import DoctorGroupConfig, DoctorRegistry, DutyRow
    from apps.doctor.models.enums import DoctorDutyKind, DoctorGroupLabel

    registry = DoctorRegistry(
        groups=(
            DoctorGroupConfig(
                group_db_id=_G1_DB, tg_group_id=_G1_TG, label=DoctorGroupLabel.DOCTOR_1
            ),
        ),
        duties=(
            DutyRow(
                duty_id=1,
                doctor_id=10,
                doctor_telegram_id=_DOCTOR1_TG,
                doctor_full_name="Иванова Наталья",
                duty=DoctorDutyKind.SURROGATE_VERDICT,
                group_db_id=_G1_DB,
                tg_group_id=_G1_TG,
                is_primary=True,
            ),
            DutyRow(
                duty_id=2,
                doctor_id=30,
                doctor_telegram_id=_CHIEF_TG,
                doctor_full_name="Главврач",
                duty=DoctorDutyKind.VERDICT_OVERRIDE,
                group_db_id=_G1_DB,
                tg_group_id=_G1_TG,
                is_primary=True,
            ),
        ),
    )
    registry_repo = AsyncMock()
    registry_repo.is_nurse_of_group.return_value = is_nurse
    svc = DoctorDialogService(
        registry=registry,
        case_repo=AsyncMock(),
        registry_repo=registry_repo,
        checker=AsyncMock(),
        history=AsyncMock(),
        collected=AsyncMock(),
        proposals=AsyncMock(),
        delivered=AsyncMock(),
    )
    case = MagicMock()
    case.id = 11
    case.doctor_id = 10
    case.group_db_id = _G1_DB
    cfg = MagicMock()
    cfg.tg_group_id = _G1_TG
    cfg.group_db_id = _G1_DB
    return svc, TopicCase(case=case, cfg=cfg)


def test_press_actor_for_duty_doctor_only() -> None:
    svc, topic = _press_service()
    from apps.doctor.services.verdict_rights import DoctorActor

    duty = svc.press_actor_for(topic, telegram_id=_DOCTOR1_TG)
    assert isinstance(duty, DoctorActor) and duty.clinician_id == 10
    assert svc.press_actor_for(topic, telegram_id=_CHIEF_TG) is None
    assert svc.press_actor_for(topic, telegram_id=_STRANGER_TG) is None


async def test_designated_presser_for_is_case_duty_doctor() -> None:
    from libs.flows.observer_proposals import DesignatedPresser

    svc, topic = _press_service()
    presser = await svc.designated_presser_for(topic)
    assert presser == DesignatedPresser(
        telegram_id=_DOCTOR1_TG, role="doctor", name="Иванова Наталья"
    )


async def test_is_clinic_member_duty_holder_and_nurse_true_stranger_false() -> None:
    svc, topic = _press_service()
    assert await svc.is_clinic_member(topic, telegram_id=_DOCTOR1_TG) is True
    assert await svc.is_clinic_member(topic, telegram_id=_CHIEF_TG) is True  # chief
    assert await svc.is_clinic_member(topic, telegram_id=_STRANGER_TG) is False

    svc_nurse, topic_nurse = _press_service(is_nurse=True)
    assert await svc_nurse.is_clinic_member(topic_nurse, telegram_id=_NURSE_TG) is True


async def test_first_turn_prompt_on_a_question_born_case_skips_the_collected_set(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # f9 §4.4 / grill §5.2: a question-born case has NO rounds, so the old
    # `collected_set(latest.send_id if latest else 0)` would ask the lab for
    # send 0. The branch must not call it at all.
    proposals = AsyncMock()
    proposals.pending_for_topic.return_value = []
    proposals.open_relays.return_value = []
    proposals.recent_confirmed_relays.return_value = []
    svc, topic = _service(proposals)
    cast(AsyncMock, svc._case_repo).read_snapshot.return_value = DoctorCaseSnapshot(
        header=CaseHeader(
            passport_file_id=None,
            program="surrogate",
            girl_name="Girl",
            passport_name=None,
            manager="Аня",
            checklist=[],
        )
    )
    facts = MagicMock(history="HISTORY:\nh")
    facts.open_questions_ru = ("[m44] можно ли её?",)
    facts.age_line_ru = "возраст 27"
    cast(AsyncMock, svc._history).case_brain_facts.return_value = facts

    prompt = await svc.compose_batch(
        topic, _entries(), first_turn=True, rebuild=False, thread_id=7
    )

    assert "pre-entry question stage" in prompt
    assert "возраст 27" in prompt
    assert "open questions: [m44] можно ли её?" in prompt
    cast(AsyncMock, svc._collected).collected_set.assert_not_awaited()
