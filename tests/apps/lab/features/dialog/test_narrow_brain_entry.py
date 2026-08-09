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
import structlog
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

    await _run(_message(reply_to_message=_quoted(from_bot=True)), conductor, send)

    conductor.submit.assert_awaited_once()
    assert conductor.submit.await_args.kwargs["urgent"] is True


async def test_a_reply_to_another_human_does_not_enter(
    make_lab_send: Callable[..., LabSend],
) -> None:
    """Two people talking to each other is the whole thing this narrowing is
    about — the quoted message's AUTHOR is what decides, not its content."""
    conductor = AsyncMock(spec=TopicTurnConductor)
    send = make_lab_send(send_id=5, lab_id=LAB_ID, topic_thread_id=THREAD_ID)

    await _run(_message(reply_to_message=_quoted(from_bot=False)), conductor, send)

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


async def test_claude_lives_in_the_labs_own_room_and_nowhere_else() -> None:
    """Owner 2026-08-07: «они не будут к боту обращаться, они только писать
    могут как диалог с узбекской — в этом вся логика».

    The second room is a copy people who do not read Uzbek can write into. Their
    words reach the operator through the mirror; the OPERATOR is the one who
    talks to Claude. So a line there never enters the conductor — not even one
    that addresses the bot by name.

    The same outcome already happened by accident (the send lookup reads the
    primary room's thread column and found nothing). This asserts the DECISION,
    so it survives those columns moving onto the per-room surface rows.
    """
    conductor = AsyncMock()
    repo = AsyncMock(spec=LabRepository)
    state = AsyncMock(spec=FSMContext)
    state.get_data.return_value = {}
    msg = _message(
        "@labbot qachon tayyor?",
        chat=Chat(id=RU_GROUP, type="supergroup"),
        message_thread_id=77,
    )

    with structlog.testing.capture_logs() as logs:
        await submit_lab_dialog_line(
            msg, state, _REGISTRY, repo, conductor, AsyncMock()
        )

    conductor.submit.assert_not_awaited()
    # …and it says so: the old road logged «plain group chatter», which was not
    # true and would have hidden the day somebody started relying on it.
    assert any(e["event"] == "lab_dialog_line_not_in_primary_room" for e in logs)
    # The send is never even looked up — the room decides first.
    repo.by_thread.assert_not_awaited()


# -- owner 2026-08-09: the brain answers ONLY this lab's own operators -------


async def _run_with_roster(
    msg: Message, conductor: AsyncMock, send: LabSend, role: object
) -> None:
    from libs.rooms.roster import RoomRoster

    state = AsyncMock(spec=FSMContext)
    state.get_data.return_value = {}
    roster = AsyncMock(spec=RoomRoster)
    roster.role_of.return_value = role
    await submit_lab_dialog_line(
        msg, state, _REGISTRY, _repo(send), conductor, AsyncMock(), roster
    )


async def test_an_operators_addressed_line_enters(
    make_lab_send: Callable[..., LabSend],
) -> None:
    from libs.models.enums import SpeakerRole

    conductor = AsyncMock(spec=TopicTurnConductor)
    send = make_lab_send(send_id=5, lab_id=LAB_ID, topic_thread_id=THREAD_ID)
    await _run_with_roster(
        _message(reply_to_message=_quoted(from_bot=True)),
        conductor,
        send,
        SpeakerRole.LAB_OPERATOR,
    )
    conductor.submit.assert_awaited_once()


async def test_a_managers_addressed_line_never_wakes_the_brain(
    make_lab_send: Callable[..., LabSend],
) -> None:
    # Mirrored like any line — but the dialog belongs to the lab's operators.
    from libs.models.enums import SpeakerRole

    conductor = AsyncMock(spec=TopicTurnConductor)
    send = make_lab_send(send_id=5, lab_id=LAB_ID, topic_thread_id=THREAD_ID)
    await _run_with_roster(
        _message(reply_to_message=_quoted(from_bot=True)),
        conductor,
        send,
        SpeakerRole.MANAGER,
    )
    conductor.submit.assert_not_awaited()


async def test_a_non_member_never_wakes_the_brain(
    make_lab_send: Callable[..., LabSend],
) -> None:
    conductor = AsyncMock(spec=TopicTurnConductor)
    send = make_lab_send(send_id=5, lab_id=LAB_ID, topic_thread_id=THREAD_ID)
    await _run_with_roster(
        _message(reply_to_message=_quoted(from_bot=True)), conductor, send, None
    )
    conductor.submit.assert_not_awaited()
