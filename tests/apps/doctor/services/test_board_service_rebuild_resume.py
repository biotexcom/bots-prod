"""fix-1 T11 (F2-27, third live example): a topic rebuild is RESUMABLE.

A verdict typed into a half-rebuilt topic must still route to its case, so the
thread is bound BEFORE the heavy re-posting. A crash mid-rebuild resumes at the
failed round instead of re-posting every round again; a live, fully-rebuilt
topic keeps the cheap touch path.
"""

from __future__ import annotations

from collections.abc import Callable
from datetime import UTC, datetime
from typing import Any
from unittest.mock import AsyncMock, MagicMock

import pytest
from aiogram.exceptions import TelegramNetworkError
from aiogram.methods import SendMessage

from apps.doctor.config import DoctorGroupConfig, DoctorRegistry, DutyRow
from apps.doctor.models.case import DoctorCase
from apps.doctor.models.enums import DoctorDutyKind, DoctorGroupLabel, RoundKind
from apps.doctor.models.snapshot import (
    CaseHeader,
    CaseRound,
    DoctorCaseSnapshot,
    FileRefEntry,
)
from apps.doctor.services.board_service import DoctorBoardService

pytestmark = [pytest.mark.asyncio(loop_scope="session")]

_GROUP = -100_1
_CASE_ID = 11
_THREAD = 42


def _registry() -> DoctorRegistry:
    return DoctorRegistry(
        groups=(
            DoctorGroupConfig(
                group_db_id=1, tg_group_id=_GROUP, label=DoctorGroupLabel.DOCTOR_1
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
                tg_group_id=_GROUP,
                is_primary=True,
            ),
        ),
    )


def _case(thread_id: int | None) -> DoctorCase:
    return DoctorCase(
        id=_CASE_ID,
        contact_id=77,
        doctor_id=10,
        topic_thread_id=thread_id,
        pending_question=False,
        last_activity_at=datetime(2026, 7, 24, tzinfo=UTC),
        group_db_id=1,
    )


def _round(no: int) -> CaseRound:
    return CaseRound(
        no=no,
        kind=RoundKind.PRIMARY,
        send_id=100 + no,
        board_card_message_id=500 + no,
        topic_card_message_id=600 + no,
        file_refs=[
            FileRefEntry(file_no=no, file_id=f"document_{no}", kind="document")
        ],
    )


def _snapshot(rounds: int = 2) -> DoctorCaseSnapshot:
    return DoctorCaseSnapshot(
        header=CaseHeader(
            passport_file_id="photo_p",
            program="surrogate",
            girl_name="Азиза",
            passport_name="KARIMOVA AZIZA",
            manager="Дана",
        ),
        rounds=[_round(i + 1) for i in range(rounds)],
    )


class _FakeRepo:
    """In-memory case repo — snapshot in a variable, bind/post call log."""

    def __init__(self, *, bound_thread: int | None = None, rounds: int = 2) -> None:
        self.snapshot = _snapshot(rounds)
        self.case = _case(bound_thread)
        self.calls: list[str] = []

    async def get(self, _case_id: int) -> DoctorCase:
        return self.case

    async def read_snapshot(self, _case_id: int) -> DoctorCaseSnapshot:
        return self.snapshot

    async def apply_to_snapshot(
        self, _case_id: int, fn: Callable[[DoctorCaseSnapshot], DoctorCaseSnapshot]
    ) -> DoctorCaseSnapshot:
        self.snapshot = fn(self.snapshot)
        return self.snapshot

    async def set_topic_thread(
        self, _case_id: int, thread_id: int, *, created_by: int
    ) -> None:
        del created_by
        self.calls.append("bind")
        self.case = _case(thread_id)

    async def touch_activity(self, _case_id: int) -> None:
        self.calls.append("touch")

    async def verdicts_committed(self, _case_id: int) -> list[Any]:
        return []

    async def has_verdict_committed(self, _case_id: int, _round_no: int) -> bool:
        return True

    async def latest_verdict_committed(self, _case_id: int) -> None:
        return None


def _service(repo: _FakeRepo, sender: AsyncMock) -> Any:
    topics = AsyncMock()
    topics.ensure_personal_topic.return_value = _THREAD
    return DoctorBoardService(
        registry=_registry(),
        case_repo=repo,  # type: ignore[arg-type]
        topics=topics,
        sender=sender,
        delivered=AsyncMock(),
    )


def _sender(anchors: list[str]) -> AsyncMock:
    sender = AsyncMock()

    def _photo(*_a: Any, **_k: Any) -> MagicMock:
        anchors.append("anchor")
        return MagicMock(message_id=900 + len(anchors))

    sender.send_photo.side_effect = _photo
    return sender


async def test_rebuild_binds_the_thread_before_posting() -> None:
    """A verdict written into a half-rebuilt topic must route to its case —
    the live orphan cost a doctor's verdict typed into the void."""
    repo = _FakeRepo(bound_thread=None)
    anchors: list[str] = []
    sender = _sender(anchors)
    sender.send_document.return_value = MagicMock(message_id=1)

    def _photo(*_a: Any, **_k: Any) -> MagicMock:
        repo.calls.append("post")
        return MagicMock(message_id=901)

    sender.send_photo.side_effect = _photo
    service = _service(repo, sender)

    await service.ensure_topic(_CASE_ID, operator_id=0)

    assert repo.calls.index("bind") < repo.calls.index("post")


async def test_rebuild_resume_skips_reposted_rounds() -> None:
    """Crash after round 1 of 2 → the retry re-posts ONLY round 2."""
    repo = _FakeRepo(bound_thread=None)
    anchors: list[str] = []
    sender = _sender(anchors)
    # round 1's file resend works; round 2's dies on the first pass.
    sender.send_document.side_effect = [
        MagicMock(message_id=1),
        TelegramNetworkError(
            method=SendMessage(chat_id=1, text="x"), message="reset"
        ),
        MagicMock(message_id=2),
    ]
    service = _service(repo, sender)

    with pytest.raises(TelegramNetworkError):
        await service.ensure_topic(_CASE_ID, operator_id=0)
    anchors_first = len(anchors)
    assert repo.snapshot.rebuild_pending is True

    await service.ensure_topic(_CASE_ID, operator_id=0)

    # round 1's anchor was NOT posted again — only round 2's.
    assert len(anchors) == anchors_first + 1
    assert repo.snapshot.rebuild_pending is False


async def test_clean_topic_touch_path_unchanged() -> None:
    """A live, fully-rebuilt topic keeps the cheap touch behaviour."""
    repo = _FakeRepo(bound_thread=_THREAD, rounds=1)
    anchors: list[str] = []
    sender = _sender(anchors)
    service = _service(repo, sender)

    await service.ensure_topic(_CASE_ID, operator_id=0)

    assert anchors == []  # touch, no re-posting
    assert "touch" in repo.calls
