"""f7 §4.4: the observer's deep-read hand.

`propose_relay` is DELETED (the no-button rework): the doctor⇄manager
correspondence no longer flows through the bot, so the observer module
registers ONE tool — `read_case_file`, which resolves a STORED file by NUMBER
(or a captured bare file by its files-row id) and routes it through the
existing vision read."""

from __future__ import annotations

import importlib
from datetime import UTC, datetime
from typing import Any
from unittest.mock import AsyncMock, MagicMock

import pytest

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
from libs.files.repo import FilesRepository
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

pytestmark = [pytest.mark.asyncio]

_TG_GROUP = -100_1
_GROUP_DB = 1
_DOCTOR_TG = 500
_CASE_ID = 11
_CONTACT_ID = 77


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
        self.reader = AsyncMock(spec=DocumentReaderService)
        facts = MagicMock(doc_type="analysis_form", parse_ok=True)
        facts.fields = {}
        facts.structured = {}
        self.reader.read.return_value = facts
        self.files = AsyncMock(spec=FilesRepository)


class _Container:
    """Type-dispatching stub of the APP parent container (the MCP1 lesson)."""

    def __init__(self, m: _Mocks) -> None:
        self._by_type: dict[Any, Any] = {
            DoctorCaseRepository: m.case_repo,
            DoctorRegistry: _registry(),
            DocumentReaderService: m.reader,
            FilesRepository: m.files,
        }

    async def get(self, key: Any) -> Any:
        return self._by_type[key]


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


def _texts(result: ToolResult) -> str:
    return str(result["content"][0]["text"])


async def test_propose_relay_is_gone_from_the_registry() -> None:
    # The no-button rework: the relay hand is deleted — the module registers
    # ONLY the deep read.
    _tool("read_case_file")
    assert not any(t.name == "propose_relay" for t in all_tools())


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
