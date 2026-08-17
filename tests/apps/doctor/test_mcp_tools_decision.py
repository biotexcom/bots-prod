"""f7 §4.6: `record_decision` — repeat-entry + program-switch decisions through
the reverse sink, confirm-gated, rights-checked on the CITED author by the full
decision matrix (a nurse may rule a repeat entry in group 1; she may never
switch a program)."""

from __future__ import annotations

import importlib
from datetime import UTC, datetime
from typing import Any
from unittest.mock import AsyncMock, MagicMock

import pytest

from apps.doctor.config import DoctorGroupConfig, DoctorRegistry, DutyRow
from apps.doctor.models.case import DoctorCase
from apps.doctor.models.enums import DoctorDutyKind, DoctorGroupLabel
from apps.doctor.models.snapshot import CaseHeader, CaseRound, DoctorCaseSnapshot
from apps.doctor.repositories.case_repo import DoctorCaseRepository
from apps.doctor.repositories.registry_repo import DoctorRegistryRepository
from libs.doctor_link import CandidateDoctorSink
from libs.llm.mcp.registry import (
    AssistantTool,
    MessageId,
    TelegramUserId,
    ToolContext,
    ToolResult,
    all_tools,
    clear_registry,
)
from libs.models.enums import Surface
from libs.repositories.protocols import ContactByIdReader

pytestmark = [pytest.mark.asyncio]

_TG_GROUP = -100_1
_GROUP_DB = 1
_DOCTOR_TG = 500
_NURSE_TG = 800
_CASE_ID = 11
_CONTACT_ID = 77
_DOCTOR_MID = 601
_NURSE_MID = 602


def _registry() -> DoctorRegistry:
    return DoctorRegistry(
        groups=(
            DoctorGroupConfig(
                group_db_id=_GROUP_DB,
                tg_group_id=_TG_GROUP,
                label=DoctorGroupLabel.DOCTOR_1,
            ),
        ),
        duties=(
            DutyRow(
                duty_id=1,
                doctor_id=10,
                doctor_telegram_id=_DOCTOR_TG,
                doctor_full_name="Иванова Наталья",
                duty=DoctorDutyKind.SURROGATE_VERDICT,
                group_db_id=_GROUP_DB,
                tg_group_id=_TG_GROUP,
                is_primary=True,
            ),
        ),
    )


def _case() -> DoctorCase:
    return DoctorCase(
        id=_CASE_ID,
        contact_id=_CONTACT_ID,
        doctor_id=10,
        topic_thread_id=42,
        pending_question=False,
        last_activity_at=datetime(2026, 7, 14, tzinfo=UTC),
        group_db_id=_GROUP_DB,
    )


def _snapshot() -> DoctorCaseSnapshot:
    return DoctorCaseSnapshot(
        header=CaseHeader(
            passport_file_id="pp", program="surrogate", girl_name="К. Камила"
        ),
        rounds=[CaseRound(no=2, kind="secondary", send_id=5)],
    )


class _Mocks:
    def __init__(self) -> None:
        self.case_repo = AsyncMock(spec=DoctorCaseRepository)
        self.case_repo.get.return_value = _case()
        self.case_repo.read_snapshot.return_value = _snapshot()
        self.sink = AsyncMock(spec=CandidateDoctorSink)
        self.sink.repeat_entry_decision.return_value = (555, None)
        self.sink.program_switched_by_doctor.return_value = 556
        self.sink.pre_entry_decision.return_value = (557, 10)
        self.reg_repo = AsyncMock(spec=DoctorRegistryRepository)
        self.reg_repo.nurse_id_of_group.return_value = None
        self.contacts = AsyncMock(spec=ContactByIdReader)
        self.contacts.get_by_id.return_value = MagicMock(program_type="surrogate")


class _Container:
    def __init__(self, m: _Mocks) -> None:
        from apps.doctor.services.board_service import DoctorBoardService

        self._by_type: dict[Any, Any] = {
            DoctorCaseRepository: m.case_repo,
            DoctorRegistry: _registry(),
            DoctorRegistryRepository: m.reg_repo,
            CandidateDoctorSink: m.sink,
            ContactByIdReader: m.contacts,
            # The no-button flow: the tool itself runs the question cascade.
            DoctorBoardService: AsyncMock(spec=DoctorBoardService),
        }

    async def get(self, key: Any) -> Any:
        return self._by_type[key]


def _tool() -> AssistantTool:
    clear_registry()
    import apps.doctor.mcp_tools_decision

    importlib.reload(apps.doctor.mcp_tools_decision)
    return next(t for t in all_tools() if t.name == "record_decision")


_PROPOSAL_ID = 900


def _ctx(container: _Container, *, confirmed: bool = True) -> ToolContext:
    return ToolContext(
        telegram_id=_DOCTOR_TG,
        role=None,
        bot=AsyncMock(),
        container=container,  # type: ignore[arg-type]
        surface=Surface.DOCTOR_OPERATOR,
        contact_id=_CONTACT_ID,
        case_id=_CASE_ID,
        confirmed=confirmed,
        proposal_id=_PROPOSAL_ID,
        speakers={
            MessageId(_DOCTOR_MID): TelegramUserId(_DOCTOR_TG),
            MessageId(_NURSE_MID): TelegramUserId(_NURSE_TG),
        },
    )


def _texts(result: ToolResult) -> str:
    return str(result["content"][0]["text"])


async def test_record_decision_repeat_entry_writes_event() -> None:
    m = _Mocks()
    ctx = _ctx(_Container(m))
    result = await _tool().run(
        {
            "kind": "repeat_entry",
            "answer": "when",
            "when_date": "2026-09-01",
            "note": "not before September",
            "authorized_by_message_id": _DOCTOR_MID,
        },
        ctx,
    )
    assert not result.get("is_error"), _texts(result)
    kw = m.sink.repeat_entry_decision.await_args.kwargs
    assert kw["contact_id"] == _CONTACT_ID
    assert kw["case_id"] == _CASE_ID
    assert kw["round_no"] == 2
    assert kw["answer"] == "when"
    assert kw["when_date"] == "2026-09-01"
    assert kw["clinician_kind"] == "doctor"
    assert ctx.signals.decision_committed is True
    assert ctx.signals.decision_event_id == 555
    assert ctx.signals.verdict_committed is False  # a decision is NOT a verdict


async def test_record_decision_when_requires_iso_date() -> None:
    m = _Mocks()
    result = await _tool().run(
        {
            "kind": "repeat_entry",
            "answer": "when",
            "authorized_by_message_id": _DOCTOR_MID,
        },
        _ctx(_Container(m)),
    )
    assert result.get("is_error")
    assert "when_date" in _texts(result)
    m.sink.repeat_entry_decision.assert_not_awaited()


async def test_record_decision_program_switch_requires_motivation() -> None:
    m = _Mocks()
    result = await _tool().run(
        {
            "kind": "program_switch",
            "program": "donor",
            "motivation": "  ",
            "authorized_by_message_id": _DOCTOR_MID,
        },
        _ctx(_Container(m)),
    )
    assert result.get("is_error")
    assert "motivation" in _texts(result)
    m.sink.program_switched_by_doctor.assert_not_awaited()


async def test_record_decision_program_switch_commits_with_motivation() -> None:
    m = _Mocks()
    ctx = _ctx(_Container(m))
    result = await _tool().run(
        {
            "kind": "program_switch",
            "program": "donor",
            "motivation": "по возрасту только донорство",
            "authorized_by_message_id": _DOCTOR_MID,
        },
        ctx,
    )
    assert not result.get("is_error"), _texts(result)
    kw = m.sink.program_switched_by_doctor.await_args.kwargs
    assert kw["program"] == "donor"
    assert kw["prev_program"] == "surrogate"
    assert ctx.signals.decision_event_id == 556


async def test_record_decision_rights_by_matrix() -> None:
    # The nurse's ruling COUNTS for a repeat entry in group 1…
    m = _Mocks()
    m.reg_repo.nurse_id_of_group.return_value = 42
    ctx = _ctx(_Container(m))
    result = await _tool().run(
        {
            "kind": "repeat_entry",
            "answer": "no",
            "authorized_by_message_id": _NURSE_MID,
        },
        ctx,
    )
    assert not result.get("is_error"), _texts(result)
    assert m.sink.repeat_entry_decision.await_args.kwargs["clinician_kind"] == "nurse"
    # …but she may never switch a program (matrix row N).
    m2 = _Mocks()
    m2.reg_repo.nurse_id_of_group.return_value = 42
    result2 = await _tool().run(
        {
            "kind": "program_switch",
            "program": "donor",
            "motivation": "x",
            "authorized_by_message_id": _NURSE_MID,
        },
        _ctx(_Container(m2)),
    )
    assert result2.get("is_error")
    m2.sink.program_switched_by_doctor.assert_not_awaited()


async def test_an_unconfirmed_context_commits_no_press_gate_exists() -> None:
    # The no-button rework: the ✅-press gate is GONE — a rights holder's
    # pronouncement records in the same batch turn.
    m = _Mocks()
    result = await _tool().run(
        {
            "kind": "repeat_entry",
            "answer": "yes",
            "authorized_by_message_id": _DOCTOR_MID,
        },
        _ctx(_Container(m), confirmed=False),
    )
    assert result.get("is_error") is not True
    m.sink.repeat_entry_decision.assert_awaited_once()


async def test_record_decision_pre_entry_deny_needs_the_reason() -> None:
    # f9 §4.5: a deny closes the asked program for her — ask the WHY once.
    m = _Mocks()
    ctx = _ctx(_Container(m))
    result = await _tool().run(
        {
            "kind": "pre_entry",
            "program": "surrogate",
            "answer": "no",
            "authorized_by_message_id": _DOCTOR_MID,
        },
        ctx,
    )
    assert "reason" in _texts(result)
    m.sink.pre_entry_decision.assert_not_awaited()
    assert ctx.signals.decision_committed is False


async def test_record_decision_pre_entry_deny_with_the_reason_commits() -> None:
    m = _Mocks()
    ctx = _ctx(_Container(m))
    result = await _tool().run(
        {
            "kind": "pre_entry",
            "program": "surrogate",
            "answer": "no",
            "motivation": "гипертония",
            "full_ru": "Вопрос: можно? / Ответ: нельзя — гипертония",
            "full_uz": "Savol: mumkinmi? / Javob: yo'q",
            "authorized_by_message_id": _DOCTOR_MID,
        },
        ctx,
    )
    assert not result.get("is_error"), _texts(result)
    ruling = m.sink.pre_entry_decision.await_args.args[0]
    assert ruling.program == "surrogate"
    assert ruling.answer == "no"
    assert ruling.motivation == "гипертония"
    assert ruling.group_key == _PROPOSAL_ID  # the press's proposal row
    assert ctx.signals.decision_committed is True
    assert ctx.signals.decision_kind == "pre_entry"
    assert ctx.signals.decision_answer == "no"
    assert ctx.signals.question_event_id == 10


async def test_record_decision_pre_entry_allow_never_demands_a_motivation() -> None:
    # An allow is PROVISIONAL — record it as voiced (C3a).
    m = _Mocks()
    ctx = _ctx(_Container(m))
    result = await _tool().run(
        {
            "kind": "pre_entry",
            "program": "surrogate",
            "answer": "yes",
            "authorized_by_message_id": _DOCTOR_MID,
        },
        ctx,
    )
    assert not result.get("is_error"), _texts(result)
    assert ctx.signals.decision_answer == "yes"


async def test_repeat_entry_threads_the_answered_question_into_signals() -> None:
    """f9 §4.6 repeat-entry parity: the sink resolves which open question the
    ruling answered — the tool must thread that id into `signals` or the
    handler's ❓→🟢/🔴 repaint + sweep-hold release cascade can never fire."""
    m = _Mocks()
    m.sink.repeat_entry_decision.return_value = (555, 42)
    ctx = _ctx(_Container(m))
    result = await _tool().run(
        {
            "kind": "repeat_entry",
            "answer": "yes",
            "authorized_by_message_id": _DOCTOR_MID,
        },
        ctx,
    )
    assert not result.get("is_error"), _texts(result)
    assert ctx.signals.decision_event_id == 555
    assert ctx.signals.question_event_id == 42


async def test_repeat_entry_without_an_open_question_signals_none() -> None:
    m = _Mocks()
    m.sink.repeat_entry_decision.return_value = (555, None)
    ctx = _ctx(_Container(m))
    result = await _tool().run(
        {
            "kind": "repeat_entry",
            "answer": "no",
            "authorized_by_message_id": _DOCTOR_MID,
        },
        ctx,
    )
    assert not result.get("is_error"), _texts(result)
    assert ctx.signals.question_event_id is None
