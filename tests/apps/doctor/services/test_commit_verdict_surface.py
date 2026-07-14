"""ф5 §4.8 / G10: the commit chain after ✅.

The candidate event is the commit point — everything here is SURFACE, so the
order is fixed and the middle steps degrade instead of raising: a failed pin must
not undo a verdict the doctor already gave. What a crash leaves behind is healed
by the rebuild (a committed case with no posted verdict re-posts it).
"""

from __future__ import annotations

from collections.abc import Callable
from datetime import UTC, datetime
from typing import Any
from unittest.mock import AsyncMock, MagicMock

import pytest
import structlog
from aiogram.exceptions import TelegramBadRequest, TelegramNetworkError

from apps.doctor.config import DoctorGroupConfig, DoctorRegistry, DutyRow
from apps.doctor.models.case import DoctorCase
from apps.doctor.models.enums import (
    DoctorCaseEventType,
    DoctorDutyKind,
    DoctorGroupLabel,
    RoundKind,
)
from apps.doctor.models.snapshot import (
    CaseHeader,
    CaseRound,
    DoctorCaseSnapshot,
)
from apps.doctor.repositories.case_repo import CommittedVerdict
from apps.doctor.services.board_service import DoctorBoardService, RecordedVerdict

pytestmark = [pytest.mark.asyncio(loop_scope="session")]

_GROUP = -100_1
_THREAD = 42
_CASE_ID = 11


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


def _snapshot(*, verdict_message_id: int | None = None) -> DoctorCaseSnapshot:
    return DoctorCaseSnapshot(
        header=CaseHeader(
            passport_file_id="pp",
            program="surrogate",
            girl_name="Каримова Камила",
            passport_name="Каримова Камила",
            manager="Айнура",
        ),
        rounds=[
            CaseRound(
                no=1,
                kind=RoundKind.PRIMARY,
                send_id=5,
                board_card_message_id=100,
                topic_card_message_id=200,
                verdict_message_id=verdict_message_id,
            )
        ],
    )


def _case() -> DoctorCase:
    return DoctorCase(
        id=_CASE_ID,
        contact_id=77,
        doctor_id=10,
        topic_thread_id=_THREAD,
        pending_question=False,
        last_activity_at=datetime(2026, 7, 14, tzinfo=UTC),
    )


def _service(
    *, case_repo: AsyncMock, sender: AsyncMock, topics: AsyncMock | None = None
) -> DoctorBoardService:
    return DoctorBoardService(
        registry=_registry(),
        case_repo=case_repo,
        topics=topics or AsyncMock(),
        sender=sender,
    )


def _case_repo(**over: object) -> AsyncMock:
    repo = AsyncMock()
    repo.get.return_value = _case()
    repo.read_snapshot.return_value = _snapshot()
    repo.has_verdict_committed.return_value = False
    repo.latest_verdict_committed.return_value = None
    repo.apply_to_snapshot.return_value = _snapshot()
    for k, v in over.items():
        getattr(repo, k).return_value = v
    return repo


async def _commit(
    service: DoctorBoardService, *, bot: AsyncMock | None = None
) -> None:
    await service.commit_verdict_surface(
        case_id=_CASE_ID,
        thread_id=_THREAD,
        verdict=RecordedVerdict(
            text="Вердикт: сначала лечение.",
            kind="cure_first",
            has_treatment=True,
            has_analyses=True,
        ),
        draft_ids=[601, 602],
        actor_id=500,
        bot=bot or AsyncMock(),
    )


async def test_commit_chain_runs_in_the_fixed_order() -> None:
    repo = _case_repo()
    sender = AsyncMock()
    sender.send_message.return_value = MagicMock(message_id=777)
    calls: list[str] = []

    def _records(step: str, result: Any = None) -> Callable[..., Any]:
        """A side-effect that logs the step into `calls`, then returns `result`."""

        def _side(*_a: Any, **_k: Any) -> Any:
            calls.append(step)
            return result

        return _side

    sender.send_message.side_effect = _records("post", MagicMock(message_id=777))
    sender.pin_chat_message.side_effect = _records("pin")
    sender.edit_message_caption.side_effect = _records("caption")
    sender.edit_forum_topic.side_effect = _records("title")
    repo.apply_to_snapshot.side_effect = _records(
        "snapshot", _snapshot(verdict_message_id=777)
    )
    repo.insert_event.side_effect = _records("event")

    await _commit(_service(case_repo=repo, sender=sender))

    assert calls[0] == "post"
    assert calls[1] == "pin"
    assert calls.index("snapshot") < calls.index("event")  # event last (G10)
    assert calls.index("caption") < calls.index("snapshot")
    assert "title" in calls
    assert repo.insert_event.await_args.args[1] is DoctorCaseEventType.VERDICT_COMMITTED
    payload = repo.insert_event.await_args.args[2]
    assert payload["round_no"] == 1
    assert payload["kind"] == "cure_first"
    assert payload["text"] == "Вердикт: сначала лечение."
    assert payload["tail"] == "· 🤒🧪 Лечение и анализы"
    assert payload["glyphs"] == "🤒🧪"


async def test_a_failed_pin_degrades_and_the_chain_continues() -> None:
    repo = _case_repo()
    sender = AsyncMock()
    sender.send_message.return_value = MagicMock(message_id=777)
    sender.pin_chat_message.side_effect = TelegramBadRequest(
        method=MagicMock(), message="not enough rights"
    )

    with structlog.testing.capture_logs() as logs:
        await _commit(_service(case_repo=repo, sender=sender))

    assert any(e["event"] == "doctor_verdict_pin_failed" for e in logs)
    repo.apply_to_snapshot.assert_awaited_once()  # the later steps still ran
    repo.insert_event.assert_awaited_once()


async def test_a_transient_pin_failure_also_degrades() -> None:
    # error-handling.md §5: the degrade catch must be transient-COMPLETE. A
    # network blip on the pin must not undo a verdict the doctor already gave
    # (BadRequest/Forbidden alone was the proven-too-narrow set).
    repo = _case_repo()
    sender = AsyncMock()
    sender.send_message.return_value = MagicMock(message_id=777)
    sender.pin_chat_message.side_effect = TelegramNetworkError(
        method=MagicMock(), message="connection reset"
    )

    with structlog.testing.capture_logs() as logs:
        await _commit(_service(case_repo=repo, sender=sender))

    assert any(e["event"] == "doctor_verdict_pin_failed" for e in logs)
    repo.insert_event.assert_awaited_once()  # the verdict still commits


async def test_drafts_are_deleted_after_the_verdict_is_posted() -> None:
    repo = _case_repo()
    sender = AsyncMock()
    sender.send_message.return_value = MagicMock(message_id=777)
    bot = AsyncMock()
    await _commit(_service(case_repo=repo, sender=sender), bot=bot)
    bot.delete_messages.assert_awaited()


async def test_rebuild_reposts_a_committed_verdict_that_never_reached_the_topic() -> (
    None
):
    # G10 residual: a crash between the event and the pin leaves a decided case
    # with no verdict in the topic. The rebuild is the heal.
    repo = _case_repo()
    repo.read_snapshot.return_value = _snapshot(verdict_message_id=None)
    repo.latest_verdict_committed.return_value = CommittedVerdict(
        round_no=1,
        kind="rejected",
        text="Вердикт: не подходит.",
        tail="· 🔴 Не подходит",
        glyphs="🔴",
    )
    repo.has_verdict_committed.return_value = True
    sender = AsyncMock()
    sender.send_message.return_value = MagicMock(message_id=888)
    topics = AsyncMock()
    topics.ensure_personal_topic.return_value = 99  # a NEW thread → rebuild path

    await _service(case_repo=repo, sender=sender, topics=topics).ensure_topic(
        _CASE_ID, operator_id=0
    )

    posted = [c.kwargs["text"] for c in sender.send_message.await_args_list]
    assert "Вердикт: не подходит." in posted
    sender.pin_chat_message.assert_awaited()
    # and the anchor keyboard is the decided one — no kind buttons (G6)
    anchor_kb = sender.send_photo.await_args.kwargs["reply_markup"]
    assert [b.text for row in anchor_kb.inline_keyboard for b in row] == ["📋 Список"]


async def test_rebuild_does_not_repost_a_verdict_that_is_already_there() -> None:
    repo = _case_repo()
    repo.read_snapshot.return_value = _snapshot(verdict_message_id=777)
    repo.latest_verdict_committed.return_value = CommittedVerdict(
        round_no=1,
        kind="approved",
        text="Вердикт: подходит.",
        tail="· 🟢 Подходит",
        glyphs="🟢",
    )
    repo.has_verdict_committed.return_value = True
    sender = AsyncMock()
    topics = AsyncMock()
    topics.ensure_personal_topic.return_value = 99

    await _service(case_repo=repo, sender=sender, topics=topics).ensure_topic(
        _CASE_ID, operator_id=0
    )

    posted = [c.kwargs.get("text") for c in sender.send_message.await_args_list]
    assert "Вердикт: подходит." not in posted
