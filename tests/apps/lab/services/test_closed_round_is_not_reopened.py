"""A closed round cannot be re-opened by a press on a stale card.

Found 2026-08-07, beside the single-copy cancel tombstone. `LabRepository.
_transition` is an unconditional `UPDATE call_bot.lab_sends SET status=$2` with no
precondition, and neither `mark_came` nor `mark_no_show` added one — so any
keyboard that survived a close, anywhere, was a live resurrection button. The
tombstone fix removes the stale keyboards; this removes the thing they could do,
because a card is a screen and a screen can always be out of date (an unfocused
client, a scrolled-back message, a Telegram cache).
"""

from __future__ import annotations

from collections.abc import Callable
from datetime import UTC, datetime
from unittest.mock import AsyncMock

import pytest
import structlog

from aiogram import Bot

from apps.lab.config import LabConfig
from apps.lab.models.enums import LabProgram
from apps.lab.models.send import LabSend
from apps.lab.models.snapshot import build_initial_snapshot
from apps.lab.repositories.lab_repo import LabRepository
from apps.lab.services.send_service import SendService
from libs.telegram.group_sender import GroupSender
from libs.topics.topic_service import TopicService
from tests.apps.lab.conftest import one_room
from tests.apps.lab.services.conftest import _instant

LAB_ID = 7
GROUP_ID = -1001234567890
CLOSED_AT = datetime(2026, 6, 12, 9, 0, tzinfo=UTC)


def _service(repo: LabRepository, bot: Bot) -> SendService:
    return SendService(
        repo=repo,
        sender=GroupSender(bot, sleeper=_instant),
        registry={
            LAB_ID: LabConfig(lab_id=LAB_ID, name="Lab", rooms=one_room(GROUP_ID))
        },
        topic_service=AsyncMock(spec=TopicService),
    )


def _repo(make_lab_send: Callable[..., LabSend], *, closed: bool) -> AsyncMock:
    repo = AsyncMock(spec=LabRepository)
    repo.read_snapshot.return_value = build_initial_snapshot(LabProgram.SURROGATE, None)
    repo.manager_pseudonym.return_value = None
    repo.came_at.return_value = None
    repo.closed_at.return_value = None
    repo.closing_event_at.return_value = CLOSED_AT if closed else None
    repo.get.return_value = make_lab_send(
        send_id=5,
        lab_id=LAB_ID,
        status="cancelled" if closed else "announced",
        board_message_id=100,
    )
    return repo


@pytest.mark.parametrize("press", ["came", "no_show"])
async def test_a_press_on_a_closed_round_changes_nothing(
    make_lab_send: Callable[..., LabSend], press: str
) -> None:
    repo = _repo(make_lab_send, closed=True)
    bot = AsyncMock(spec=Bot)
    svc = _service(repo, bot)

    with structlog.testing.capture_logs() as logs:
        applied = await getattr(svc, f"mark_{press}")(5, operator_id=1)

    assert applied is False
    getattr(repo, f"mark_{press}").assert_not_awaited()
    bot.edit_message_text.assert_not_awaited()
    assert any(e["event"] == "lab_press_on_closed_round" for e in logs)


@pytest.mark.parametrize("press", ["came", "no_show"])
async def test_an_open_round_still_takes_the_press(
    make_lab_send: Callable[..., LabSend], press: str
) -> None:
    """The guard must not cost the normal path — the whole surface runs on it."""
    repo = _repo(make_lab_send, closed=False)
    bot = AsyncMock(spec=Bot)
    svc = _service(repo, bot)

    applied = await getattr(svc, f"mark_{press}")(5, operator_id=1)

    assert applied is True
    getattr(repo, f"mark_{press}").assert_awaited_once_with(5, created_by=1)
