"""f7 §4.3/§4.4: the observer's relay + deep-read hands.

`propose_relay` is NOT confirm-gated (it CREATES the confirm surface): it
resolves file numbers through the snapshot, resolves the manager NOW (none →
a clarify directive, G7), inserts the fate row BEFORE posting (G4), posts the
preview with the attached files + the 3-button keyboard, and answers
`proposed: id=N`. `read_case_file` resolves a STORED file by NUMBER and routes
it through the existing vision read."""

from __future__ import annotations

import importlib
from datetime import UTC, datetime
from typing import Any
from unittest.mock import AsyncMock, MagicMock

import pytest
import structlog

from apps.doctor.config import DoctorGroupConfig, DoctorRegistry, DutyRow
from apps.doctor.models.case import DoctorCase
from apps.doctor.models.enums import DoctorDutyKind, DoctorGroupLabel
from apps.doctor.models.snapshot import (
    CaseHeader,
    CaseRound,
    DoctorCaseSnapshot,
    FileRefEntry,
)
from apps.doctor.repositories.case_repo import DoctorCaseRepository
from apps.doctor.repositories.registry_repo import DoctorRegistryRepository
from libs.files.repo import FilesRepository
from libs.flows.observer_proposals import (
    ObserverProposalKind,
    ObserverProposalsRepo,
    PressClass,
    PresserCriterion,
    ProposalRaiseSide,
)
from libs.llm.engine.document_reader import DocumentReaderService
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
from libs.repositories.protocols import ContactByIdReader, ManagerAuthChecker
from libs.telegram.group_sender import GroupSender

pytestmark = [pytest.mark.asyncio]

_TG_GROUP = -100_1
_GROUP_DB = 1
_DOCTOR_TG = 500
_CASE_ID = 11
_CONTACT_ID = 77
_MANAGER_TG = 4001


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


def _snapshot() -> DoctorCaseSnapshot:
    return DoctorCaseSnapshot(
        header=CaseHeader(
            passport_file_id="pp",
            program="surrogate",
            girl_name="Каримова Камила",
            checklist=["ОАК"],
        ),
        rounds=[
            CaseRound(
                no=1,
                kind="primary",
                send_id=5,
                file_refs=[
                    FileRefEntry(file_no=3, file_id="f-oak", kind="photo"),
                    FileRefEntry(file_no=7, file_id="f-pcr", kind="document"),
                ],
            )
        ],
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


class _Mocks:
    def __init__(self) -> None:
        self.case_repo = AsyncMock(spec=DoctorCaseRepository)
        self.case_repo.get.return_value = _case()
        self.case_repo.read_snapshot.return_value = _snapshot()
        self.proposals = AsyncMock(spec=ObserverProposalsRepo)
        self.proposals.insert_raise.return_value = 900
        self.proposals.pending_of_kind.return_value = None  # no prior pending relay
        self.sender = AsyncMock(spec=GroupSender)
        self.sender.send_message.return_value = MagicMock(message_id=610)
        self.sender.send_photo.return_value = MagicMock(message_id=611)
        self.sender.send_document.return_value = MagicMock(message_id=612)
        self.contacts = AsyncMock(spec=ContactByIdReader)
        self.contacts.get_by_id.return_value = MagicMock(assigned_to=_MANAGER_TG)
        self.reader = AsyncMock(spec=DocumentReaderService)
        facts = MagicMock(doc_type="analysis_form", parse_ok=True)
        facts.fields = {}
        facts.structured = {}
        self.reader.read.return_value = facts
        self.reg_repo = AsyncMock(spec=DoctorRegistryRepository)
        self.reg_repo.nurse_name.return_value = None
        self.checker = AsyncMock(spec=ManagerAuthChecker)
        self.checker.get_by_telegram_id.return_value = None
        self.files = AsyncMock(spec=FilesRepository)


class _Container:
    """Type-dispatching stub of the APP parent container (the MCP1 lesson).
    Callable as an async context manager so the qa-author path's request-scope
    open (`async with ctx.container() as request`) resolves against the stub."""

    def __init__(self, m: _Mocks) -> None:
        self._by_type: dict[Any, Any] = {
            DoctorCaseRepository: m.case_repo,
            DoctorRegistry: _registry(),
            ObserverProposalsRepo: m.proposals,
            ProposalRaiseSide: m.proposals,
            GroupSender: m.sender,
            ContactByIdReader: m.contacts,
            DocumentReaderService: m.reader,
            DoctorRegistryRepository: m.reg_repo,
            ManagerAuthChecker: m.checker,
            FilesRepository: m.files,
        }

    async def get(self, key: Any) -> Any:
        return self._by_type[key]

    def __call__(self) -> _Container:
        return self

    async def __aenter__(self) -> _Container:
        return self

    async def __aexit__(self, *_exc: Any) -> bool:
        return False


def _tool(name: str) -> AssistantTool:
    clear_registry()  # xdist: the registry is process-global (ф1 lesson)
    import apps.doctor.mcp_tools_observer

    importlib.reload(apps.doctor.mcp_tools_observer)
    return next(t for t in all_tools() if t.name == name)


def _ctx(
    container: _Container,
    *,
    case_id: int | None = _CASE_ID,
    speakers: dict[MessageId, TelegramUserId] | None = None,
) -> ToolContext:
    return ToolContext(
        telegram_id=_DOCTOR_TG,
        role=None,
        bot=AsyncMock(),
        container=container,  # type: ignore[arg-type]
        surface=Surface.DOCTOR_OPERATOR,
        contact_id=_CONTACT_ID,
        case_id=case_id,
        confirmed=False,
        speakers=speakers
        if speakers is not None
        else {MessageId(1): TelegramUserId(_DOCTOR_TG)},
    )


def _relay_args(**over: Any) -> dict[str, Any]:
    args: dict[str, Any] = {
        "recipient": "manager",
        "text": "Пусть уточнит дату последних родов",
        "text_ru": "Пусть уточнит дату последних родов",
        "file_nos": [3, 7],
        "author_message_id": 1,
        "press_class": "qa",
    }
    args.update(over)
    return args


def _texts(result: ToolResult) -> str:
    return str(result["content"][0]["text"])


async def test_propose_relay_is_single_blue_button_with_files_shape() -> None:
    # F2-53 §3: the resolved files ride IN the confirm (photo + document = two
    # single-file partitions, body/button on the LAST posted message), the single
    # blue button anchors the carrier via set_msg_id, and NO separate album row is
    # recorded (record_album_msg_ids retired with the under-proposal album).
    m = _Mocks()
    tool = _tool("propose_relay")
    result = await tool.run(_relay_args(), _ctx(_Container(m)))
    assert not result.get("is_error")
    assert _texts(result) == "proposed: id=900"
    kw = m.proposals.insert_raise.await_args.kwargs
    assert kw["kind"] is ObserverProposalKind.RELAY_OUT
    assert kw["surface"] == "doctor_1st"
    assert kw["payload"].recipient == "manager"
    assert kw["payload"].file_nos == [3, 7]
    assert kw["payload"].file_ids == ["f-oak", "f-pcr"]
    m.sender.send_photo.assert_awaited_once()
    m.sender.send_document.assert_awaited_once()
    # the carrier (the LAST posted id, the send_message button message) anchors
    # the fate row; no album ids are recorded anymore.
    m.proposals.set_msg_id.assert_awaited_once_with(900, 610)
    # the button rides the carrier message
    assert m.sender.send_message.await_args.kwargs["reply_markup"] is not None


async def test_propose_relay_posts_media_group_in_the_confirm() -> None:
    # F2-53 §3: two album-eligible files (photo+video) ride as ONE media group
    # under the confirm, the button follows as its OWN carrier message, and no
    # separate album row is recorded.
    m = _Mocks()
    m.case_repo.read_snapshot.return_value = DoctorCaseSnapshot(
        header=CaseHeader(passport_file_id="pp", program="surrogate", girl_name="К"),
        rounds=[
            CaseRound(
                no=1,
                kind="primary",
                send_id=5,
                file_refs=[
                    FileRefEntry(file_no=3, file_id="f-a", kind="photo"),
                    FileRefEntry(file_no=4, file_id="f-b", kind="video"),
                ],
            )
        ],
    )
    m.sender.send_media_group.return_value = [
        MagicMock(message_id=701),
        MagicMock(message_id=702),
    ]
    tool = _tool("propose_relay")
    result = await tool.run(_relay_args(file_nos=[3, 4]), _ctx(_Container(m)))
    assert not result.get("is_error")
    m.sender.send_media_group.assert_awaited_once()
    # the carrier (send_message button message, id 610) anchors the row
    m.proposals.set_msg_id.assert_awaited_once_with(900, 610)


async def test_propose_relay_supersedes_and_strips_the_previous_pending() -> None:
    # f8a §4.4: a newer relay proposal supersedes the topic's pending one and
    # strips its keyboard the moment this one posts.
    from types import SimpleNamespace

    m = _Mocks()
    m.proposals.pending_of_kind.return_value = SimpleNamespace(
        id=800, proposal_msg_id=555
    )
    tool = _tool("propose_relay")
    result = await tool.run(_relay_args(), _ctx(_Container(m)))
    assert not result.get("is_error")
    m.proposals.mark_superseded.assert_awaited_once_with(800, 900)
    m.sender.edit_message_reply_markup.assert_awaited_once_with(_TG_GROUP, 555, None)


async def test_propose_relay_unknown_file_no_refuses_with_range() -> None:
    m = _Mocks()
    tool = _tool("propose_relay")
    result = await tool.run(_relay_args(file_nos=[99]), _ctx(_Container(m)))
    assert result.get("is_error")
    assert "99" in _texts(result) and "3" in _texts(result) and "7" in _texts(result)
    m.proposals.insert_raise.assert_not_awaited()
    m.sender.send_message.assert_not_awaited()


async def test_propose_relay_manager_recipient_without_assigned_manager_refuses() -> (
    None
):
    m = _Mocks()
    m.contacts.get_by_id.return_value = MagicMock(assigned_to=None)
    tool = _tool("propose_relay")
    with structlog.testing.capture_logs() as logs:
        result = await tool.run(_relay_args(), _ctx(_Container(m)))
    assert result.get("is_error")
    assert "clarify" in _texts(result)  # G7: raise a clarify instead
    assert any(e["event"] == "observer_tool_refused" for e in logs)
    m.sender.send_message.assert_not_awaited()


async def test_propose_relay_missing_author_message_id_refuses() -> None:
    m = _Mocks()
    tool = _tool("propose_relay")
    args = _relay_args()
    del args["author_message_id"]
    result = await tool.run(args, _ctx(_Container(m)))
    assert result.get("is_error")
    assert "author_message_id" in _texts(result)
    m.proposals.insert_raise.assert_not_awaited()


async def test_propose_relay_qa_stamps_author_as_designated_presser() -> None:
    m = _Mocks()
    tool = _tool("propose_relay")
    result = await tool.run(_relay_args(press_class="qa"), _ctx(_Container(m)))
    assert not result.get("is_error")
    kw = m.proposals.insert_raise.await_args.kwargs
    presser = kw["designated_presser"]
    assert presser.telegram_id == _DOCTOR_TG  # the cited author
    assert presser.role == "doctor"
    assert kw["presser_criterion"] is PresserCriterion.AUTHOR_RELAY
    assert kw["payload"].press_class is PressClass.QA


async def test_propose_relay_instruction_stamps_duty_doctor() -> None:
    m = _Mocks()
    tool = _tool("propose_relay")
    result = await tool.run(_relay_args(press_class="instruction"), _ctx(_Container(m)))
    assert not result.get("is_error")
    kw = m.proposals.insert_raise.await_args.kwargs
    presser = kw["designated_presser"]
    assert presser.telegram_id == _DOCTOR_TG  # the case duty doctor
    assert presser.role == "doctor"
    assert kw["presser_criterion"] is PresserCriterion.DOCTOR_DECISION
    assert kw["payload"].press_class is PressClass.INSTRUCTION


async def test_propose_relay_instruction_with_no_duty_row_refuses() -> None:
    # Coverage gap flagged by the post-work test-analyzer: a registry mis-seed
    # (the case doctor holds NO duty row) must refuse the instruction relay
    # with the developers-notified text — never raise an ungated proposal.
    m = _Mocks()
    container = _Container(m)
    container._by_type[DoctorRegistry] = DoctorRegistry(
        groups=_registry().groups, duties=()
    )
    tool = _tool("propose_relay")
    result = await tool.run(_relay_args(press_class="instruction"), _ctx(container))
    assert result.get("is_error")
    assert "no duty" in _texts(result) or "registry" in _texts(result)
    m.proposals.insert_raise.assert_not_awaited()


async def test_propose_relay_out_of_enum_press_class_refuses() -> None:
    # The input_schema enum is descriptive only — the handler's PressClass parse
    # is the real gate (reviewer finding, post-work).
    m = _Mocks()
    tool = _tool("propose_relay")
    result = await tool.run(_relay_args(press_class="urgent"), _ctx(_Container(m)))
    assert result.get("is_error")
    assert "press_class" in _texts(result)
    m.proposals.insert_raise.assert_not_awaited()


async def test_propose_relay_unknown_author_message_id_refuses() -> None:
    m = _Mocks()
    tool = _tool("propose_relay")
    result = await tool.run(
        _relay_args(author_message_id=99),
        _ctx(_Container(m), speakers={MessageId(1): TelegramUserId(_DOCTOR_TG)}),
    )
    assert result.get("is_error")
    assert "author_message_id" in _texts(result)
    m.proposals.insert_raise.assert_not_awaited()


async def test_propose_relay_bad_answers_ref_refuses() -> None:
    m = _Mocks()
    tool = _tool("propose_relay")
    result = await tool.run(_relay_args(answers_ref="x123"), _ctx(_Container(m)))
    assert result.get("is_error")
    m.proposals.insert_raise.assert_not_awaited()


async def test_read_case_file_resolves_no_and_calls_vision() -> None:
    m = _Mocks()
    tool = _tool("read_case_file")
    result = await tool.run(
        {"file_no": 7, "prompt": "what does the conclusion say"},
        _ctx(_Container(m)),
    )
    assert not result.get("is_error")
    kw = m.reader.read.await_args.kwargs
    assert kw["file_id"] == "f-pcr"
    assert kw["prompt"] == "what does the conclusion say"
    assert kw["surface"] is Surface.DOCTOR_OPERATOR


async def test_read_case_file_unknown_no_names_range() -> None:
    m = _Mocks()
    tool = _tool("read_case_file")
    result = await tool.run({"file_no": 5, "prompt": "x"}, _ctx(_Container(m)))
    assert result.get("is_error")
    assert "3" in _texts(result) and "7" in _texts(result)
    m.reader.read.assert_not_awaited()


async def test_read_case_file_by_captured_id() -> None:
    # f8b row 18: a captured bare file is deep-read by its files-row id.
    from libs.files.model import FileRecord
    from libs.models.enums import FileCategory, FileSource

    m = _Mocks()
    m.files.by_id.return_value = FileRecord(
        id=42,
        contact_id=_CONTACT_ID,
        category=FileCategory.ANALYSIS_FORM,
        telegram_file_id="tg-captured",
        gs_uri=None,
        content_hash="h",
        mime="application/pdf",
        size_bytes=10,
        source=FileSource.DOCTOR,
        created_by=_DOCTOR_TG,
    )
    tool = _tool("read_case_file")
    result = await tool.run(
        {"captured_file_id": 42, "prompt": "read it"}, _ctx(_Container(m))
    )
    assert not result.get("is_error")
    m.files.by_id.assert_awaited_once_with(42)
    kw = m.reader.read.await_args.kwargs
    assert kw["file_id"] == "tg-captured"


async def test_read_case_file_refuses_foreign_contact() -> None:
    # A captured file that belongs to ANOTHER girl is refused (girl-scoped).
    from libs.files.model import FileRecord
    from libs.models.enums import FileCategory, FileSource

    m = _Mocks()
    m.files.by_id.return_value = FileRecord(
        id=42,
        contact_id=_CONTACT_ID + 1,  # a different girl
        category=FileCategory.ANALYSIS_FORM,
        telegram_file_id="tg-foreign",
        gs_uri=None,
        content_hash="h",
        mime="application/pdf",
        size_bytes=10,
        source=FileSource.DOCTOR,
        created_by=_DOCTOR_TG,
    )
    tool = _tool("read_case_file")
    result = await tool.run(
        {"captured_file_id": 42, "prompt": "read it"}, _ctx(_Container(m))
    )
    assert result.get("is_error")
    m.reader.read.assert_not_awaited()


async def test_read_case_file_refuses_both_args() -> None:
    # EXACTLY ONE of file_no / captured_file_id — both is a refusal.
    m = _Mocks()
    tool = _tool("read_case_file")
    result = await tool.run(
        {"file_no": 3, "captured_file_id": 42, "prompt": "x"}, _ctx(_Container(m))
    )
    assert result.get("is_error")
    m.reader.read.assert_not_awaited()


async def test_propose_relay_preview_names_the_manager_pseudonym() -> None:
    # f8b post-work (coverage): the posted preview HEADER carries the resolved
    # manager pseudonym (R2) — every other test leaves get_by_telegram_id at
    # None, so the pseudonym branch of _require_assigned_manager was never
    # exercised end-to-end.
    m = _Mocks()
    m.checker.get_by_telegram_id.return_value = MagicMock(pseudonym="Айнура")
    tool = _tool("propose_relay")
    # F2-53 §3: a text-only relay posts the body AS the carrier send_message; with
    # files the body would ride the last file's caption instead.
    result = await tool.run(_relay_args(file_nos=[]), _ctx(_Container(m)))
    assert not result.get("is_error")
    posted_text = m.sender.send_message.await_args.kwargs["text"]
    assert "Айнура" in posted_text
    kw = m.proposals.insert_raise.await_args.kwargs
    assert "Айнура" in kw["payload"].body


async def test_propose_relay_with_no_files_posts_no_album() -> None:
    # f8b post-work (coverage): a text-only relay (file_nos=[]) is schema-legal
    # — nothing media-shaped is sent and no album ids are recorded.
    m = _Mocks()
    tool = _tool("propose_relay")
    result = await tool.run(_relay_args(file_nos=[]), _ctx(_Container(m)))
    assert not result.get("is_error")
    m.sender.send_photo.assert_not_awaited()
    m.sender.send_document.assert_not_awaited()
    m.sender.send_media_group.assert_not_awaited()
