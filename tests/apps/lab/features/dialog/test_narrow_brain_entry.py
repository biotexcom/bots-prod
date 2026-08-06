"""T40: only a line ADDRESSED to the bot wakes Claude.

Her topic is a room where people talk to each other now, not a console. Before
this every single line in it was submitted to the conductor, so two humans
arranging a courier woke the brain twice. A line that does not enter is NOT
lost: the mirror runs first, never consumes, and has already carried it to the
other room.
"""

from __future__ import annotations

from collections.abc import Callable
from datetime import UTC, datetime
from typing import Any
from unittest.mock import AsyncMock

import pytest
from aiogram.fsm.context import FSMContext
from aiogram.types import Chat, Message, User

from apps.lab.config import LabConfig
from apps.lab.features.dialog.handlers import submit_lab_dialog_line
from apps.lab.models.send import LabSend
from apps.lab.repositories.lab_repo import LabRepository
from libs.flows.topic_turns import TopicTurnConductor
from tests.apps.lab.conftest import two_rooms

pytestmark = [pytest.mark.asyncio]

UZ_GROUP, RU_GROUP = -1_001_000_000_001, -1_001_000_000_002
LAB_ID = 7
THREAD_ID = 55
_OPERATOR = 8_542_208_463
_BOT_ID = 1_234_567_890

_REGISTRY = {
    LAB_ID: LabConfig(lab_id=LAB_ID, name="Lab", rooms=two_rooms(UZ_GROUP, RU_GROUP))
}


def _quoted(*, from_bot: bool) -> Message:
    return Message(
        message_id=800,
        date=datetime(2026, 8, 6, tzinfo=UTC),
        chat=Chat(id=UZ_GROUP, type="supergroup"),
        from_user=User(
            id=_BOT_ID if from_bot else 999, is_bot=from_bot, first_name="X"
        ),
        text="Anketani yuboring",
    )


def _bot() -> AsyncMock:
    """A bot that knows its own id and name — `is_direct_address` reads both."""
    bot = AsyncMock()
    bot.id = _BOT_ID
    bot.me = AsyncMock(
        return_value=User(id=_BOT_ID, is_bot=True, first_name="Bot", username="labbot")
    )
    return bot


def _message(text: str = "kuryer keldi", **overrides: Any) -> Message:
    base: dict[str, Any] = {
        "message_id": 900,
        "date": datetime(2026, 8, 6, tzinfo=UTC),
        "chat": Chat(id=UZ_GROUP, type="supergroup"),
        "from_user": User(id=_OPERATOR, is_bot=False, first_name="Sabina"),
        "text": text,
        "message_thread_id": THREAD_ID,
    }
    return Message(**{**base, **overrides}).as_(_bot())


def _repo(send: LabSend) -> LabRepository:
    repo = AsyncMock(spec=LabRepository)
    repo.by_thread.return_value = send
    return repo


async def _run(msg: Message, conductor: AsyncMock, send: LabSend) -> None:
    state = AsyncMock(spec=FSMContext)
    state.get_data.return_value = {}
    await submit_lab_dialog_line(
        msg, state, _REGISTRY, _repo(send), conductor, AsyncMock()
    )


async def test_a_plain_line_is_never_submitted_to_the_conductor(
    make_lab_send: Callable[..., LabSend],
) -> None:
    conductor = AsyncMock(spec=TopicTurnConductor)
    send = make_lab_send(send_id=5, lab_id=LAB_ID, topic_thread_id=THREAD_ID)

    await _run(_message(), conductor, send)

    conductor.submit.assert_not_awaited()


async def test_a_reply_to_a_bot_message_enters_the_conductor(
    make_lab_send: Callable[..., LabSend],
) -> None:
    """A reply to something HE said is the plainest form of being addressed —
    and `is_direct_address`, the shared predicate, already says so."""
    conductor = AsyncMock(spec=TopicTurnConductor)
    send = make_lab_send(send_id=5, lab_id=LAB_ID, topic_thread_id=THREAD_ID)

    await _run(
        _message(reply_to_message=_quoted(from_bot=True)), conductor, send
    )

    conductor.submit.assert_awaited_once()
    assert conductor.submit.await_args.kwargs["urgent"] is True


async def test_a_reply_to_another_human_does_not_enter(
    make_lab_send: Callable[..., LabSend],
) -> None:
    """Two people talking to each other is the whole thing this narrowing is
    about — the quoted message's AUTHOR is what decides, not its content."""
    conductor = AsyncMock(spec=TopicTurnConductor)
    send = make_lab_send(send_id=5, lab_id=LAB_ID, topic_thread_id=THREAD_ID)

    await _run(
        _message(reply_to_message=_quoted(from_bot=False)), conductor, send
    )

    conductor.submit.assert_not_awaited()


async def test_a_direct_address_enters_the_conductor_urgently(
    make_lab_send: Callable[..., LabSend],
) -> None:
    conductor = AsyncMock(spec=TopicTurnConductor)
    send = make_lab_send(send_id=5, lab_id=LAB_ID, topic_thread_id=THREAD_ID)
    await _run(_message("@labbot posmotri anketu"), conductor, send)

    conductor.submit.assert_awaited_once()
    assert conductor.submit.await_args.kwargs["urgent"] is True


async def test_a_line_that_did_not_enter_still_kept_the_room_alive(
    make_lab_send: Callable[..., LabSend],
) -> None:
    """lab-one §4.1: somebody writing in her topic IS the room being alive. The
    quiet clock must not start ticking because Claude was not addressed."""
    conductor = AsyncMock(spec=TopicTurnConductor)
    send = make_lab_send(send_id=5, lab_id=LAB_ID, topic_thread_id=THREAD_ID)
    repo = _repo(send)
    state = AsyncMock(spec=FSMContext)
    state.get_data.return_value = {}

    await submit_lab_dialog_line(
        _message(), state, _REGISTRY, repo, conductor, AsyncMock()
    )

    repo.touch_activity.assert_awaited_once_with(5)  # type: ignore[attr-defined]
