"""fix-1 T10 (F2-27): the dispatch surface posts each step ONCE.

The 2000-message night: a dispatch that died after the anchor+pin re-posted the
anchor on every retry (192 anchors / 576 board cards for one girl). Each surface
step now persists its message id AS IT POSTS, and a retry re-sends only the gap.
Binding the topic to its case moves BEFORE the heavy posting, so a mid-crash can
never strand a case-less thread.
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
from apps.doctor.models.enums import DoctorDutyKind, DoctorGroupLabel
from apps.doctor.models.snapshot import DoctorCaseSnapshot
from apps.doctor.services.board_service import DoctorBoardService
from libs.lab_link import CollectedSet

pytestmark = [pytest.mark.asyncio(loop_scope="session")]

_GROUP = -100_1
_CASE_ID = 11
_SEND_ID = 77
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


def _case(thread_id: int | None = None) -> DoctorCase:
    return DoctorCase(
        id=_CASE_ID,
        contact_id=77,
        doctor_id=10,
        topic_thread_id=thread_id,
        pending_question=False,
        last_activity_at=datetime(2026, 7, 24, tzinfo=UTC),
        group_db_id=1,
    )


def _collected() -> CollectedSet:
    return CollectedSet(
        send_id=_SEND_ID,
        program="surrogate",
        passport_file_id="photo_p",
        passport_name="KARIMOVA AZIZA",
        slots=(),
    )


class _FakeRepo:
    """In-memory case repo: one snapshot held in a variable, plus call log."""

    def __init__(self) -> None:
        self.snapshot = DoctorCaseSnapshot()
        self.case = _case()
        self.calls: list[str] = []
        self.set_topic_thread_calls = 0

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
        self.set_topic_thread_calls += 1
        self.case = _case(thread_id)

    async def get(self, _case_id: int) -> DoctorCase:
        return self.case

    async def latest_verdict_committed(self, _case_id: int) -> None:
        return None

    async def insert_event(self, *_a: Any, **_k: Any) -> None:
        return None


def _service(repo: _FakeRepo, sender: AsyncMock, topics: AsyncMock) -> Any:
    return DoctorBoardService(
        registry=_registry(),
        case_repo=repo,  # type: ignore[arg-type]
        topics=topics,
        sender=sender,
        delivered=AsyncMock(),
    )


def _topics() -> AsyncMock:
    topics = AsyncMock()
    topics.ensure_personal_topic.return_value = _THREAD
    return topics


async def _open(service: Any, repo: _FakeRepo) -> Any:
    return await service.open_case_surface(
        case=repo.case,
        cfg=_registry().groups[0],
        cs=_collected(),
        girl_name="Азиза",
        manager="Дана",
    )


def _net_error() -> TelegramNetworkError:
    return TelegramNetworkError(
        method=SendMessage(chat_id=1, text="x"), message="Connection reset by peer"
    )


async def test_retry_after_board_card_failure_reposts_only_the_board() -> None:
    """The 2000-message night (F2-27): anchor+pin posted, board card died →
    the retry must NOT re-post the anchor."""
    repo = _FakeRepo()
    sender = AsyncMock()
    # anchor arm succeeds; the board card dies once, then succeeds.
    sender.send_photo.side_effect = [
        MagicMock(message_id=201),  # anchor
        _net_error(),  # board card, first attempt
        MagicMock(message_id=301),  # board card, retry
    ]
    service = _service(repo, sender, _topics())

    with pytest.raises(TelegramNetworkError):
        await _open(service, repo)
    anchors_after_first = sender.send_photo.await_count

    surface = await _open(service, repo)

    # exactly ONE more send_photo (the board card) — the anchor was resumed.
    assert sender.send_photo.await_count == anchors_after_first + 1
    assert surface.board_mid == 301
    assert surface.topic_card_mid == 201


async def test_topic_is_bound_before_any_posting() -> None:
    """F2-27 third example: the orphan topic — binding precedes heavy
    posting, so a mid-crash never strands a case-less thread."""
    repo = _FakeRepo()
    sender = AsyncMock()

    def _post(*_a: Any, **_k: Any) -> MagicMock:
        repo.calls.append("post")
        return MagicMock(message_id=201)

    sender.send_photo.side_effect = _post
    service = _service(repo, sender, _topics())

    await _open(service, repo)

    assert repo.calls.index("bind") < repo.calls.index("post")


async def test_record_round_clears_the_pending_entry() -> None:
    repo = _FakeRepo()
    sender = AsyncMock()
    sender.send_photo.return_value = MagicMock(message_id=201)
    service = _service(repo, sender, _topics())

    await _open(service, repo)
    assert str(_SEND_ID) in repo.snapshot.pending_surfaces

    await service.record_round(
        _CASE_ID,
        send_id=_SEND_ID,
        round_no=1,
        board_mid=301,
        topic_mid=201,
        posted=[],
    )

    assert str(_SEND_ID) not in repo.snapshot.pending_surfaces
