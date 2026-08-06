"""T33 (queue §9a iii, C7): a reschedule reuses her card and her topic.

Until now a reschedule DELETED the board card and let `create_send` post a
replacement, and the old topic was left to the sweep while a brand-new one
opened beside it. The girl is the same girl and the round is the same round —
only the DATE moved — so the surfaces stay and change owner instead. That also
retires the 📅 glyph: a rescheduled send never shows a closed title at all.
"""

from __future__ import annotations

from collections.abc import Callable
from datetime import date
from unittest.mock import AsyncMock, MagicMock

import pytest
from aiogram import Bot

from apps.lab.config import LabConfig
from apps.lab.features.board.render import ClosedGlyph, status_glyph
from apps.lab.models.enums import LabProgram, LabSendStatus
from apps.lab.models.send import LabSend
from apps.lab.models.snapshot import build_initial_snapshot
from apps.lab.repositories.lab_repo import LabRepository
from apps.lab.repositories.lab_rooms_repo import LabRoomsRepository
from apps.lab.services.board_service import BoardService
from apps.lab.services.lab_send_watchman import drain_pending_surface_tasks
from apps.lab.services.send_service import SendService, SurfaceDeps
from libs.telegram.group_sender import GroupSender
from libs.topics.topic_service import TopicService
from tests.apps.lab.conftest import one_room
from tests.apps.lab.services.conftest import _instant

LAB_ID = 7
GROUP_ID = -1_001_234_567_890
OLD_SEND, NEW_SEND = 5, 6
BOARD_MSG, THREAD_ID = 42, 77


@pytest.fixture
def registry() -> dict[int, LabConfig]:
    return {LAB_ID: LabConfig(lab_id=LAB_ID, name="Lab", rooms=one_room(GROUP_ID))}


def _service(
    registry: dict[int, LabConfig],
    repo: LabRepository,
    bot: Bot,
    *,
    rooms: LabRoomsRepository | None = None,
) -> SendService:
    return SendService(
        repo=repo,
        sender=GroupSender(bot, sleeper=_instant),
        registry=registry,
        topic_service=AsyncMock(spec=TopicService),
        surfaces=SurfaceDeps(board=AsyncMock(spec=BoardService), rooms=rooms),
    )


def _repo(
    make_lab_send: Callable[..., LabSend], *, status: str = "announced"
) -> AsyncMock:
    repo = AsyncMock(spec=LabRepository)
    repo.get.return_value = make_lab_send(
        send_id=OLD_SEND,
        lab_id=LAB_ID,
        status=status,
        board_message_id=BOARD_MSG,
        topic_thread_id=THREAD_ID,
    )
    repo.read_snapshot.return_value = build_initial_snapshot(LabProgram.DONOR, "X")
    repo.manager_pseudonym.return_value = None
    repo.came_at.return_value = None
    repo.closed_at.return_value = None
    return repo


async def test_a_reschedule_keeps_the_same_card_and_topic(
    registry: dict[int, LabConfig], make_lab_send: Callable[..., LabSend]
) -> None:
    bot = AsyncMock(spec=Bot)
    repo = _repo(make_lab_send)

    svc = _service(registry, repo, bot)
    await svc.cancel_send(OLD_SEND, reason="rescheduled")

    bot.delete_messages.assert_not_awaited()
    bot.delete_message.assert_not_awaited()
    bot.send_rich_message.assert_not_awaited()
    # No tombstone either: the card belongs to the replacement round now.
    bot.edit_message_text.assert_not_awaited()
    # The title is NOT closed — the topic is being handed over, not ended.
    bot.edit_forum_topic.assert_not_awaited()


async def test_a_terminal_close_still_tombstones(
    registry: dict[int, LabConfig], make_lab_send: Callable[..., LabSend]
) -> None:
    bot = AsyncMock(spec=Bot)
    repo = _repo(make_lab_send)

    svc = _service(registry, repo, bot)
    await svc.cancel_send(OLD_SEND, reason="closed_by_manager")

    bot.edit_message_text.assert_awaited()  # the tombstone
    bot.edit_forum_topic.assert_awaited()  # the ❌ title


async def test_the_replacement_adopts_the_surfaces(
    registry: dict[int, LabConfig], make_lab_send: Callable[..., LabSend]
) -> None:
    """C7: the ids move in ONE step and the old send keeps none — two live sends
    pointing at one message id is what makes a repaint hit the wrong card."""
    bot = AsyncMock(spec=Bot)
    repo = _repo(make_lab_send)
    repo.create_send.return_value = NEW_SEND
    rooms = AsyncMock(spec=LabRoomsRepository)

    svc = _service(registry, repo, bot, rooms=rooms)
    new_id = await svc.create_send(
        lab_id=LAB_ID,
        program=LabProgram.DONOR,
        passport_file_id="pX",
        appointment_date=date(2026, 8, 20),
        reschedule_of=OLD_SEND,
    )
    await drain_pending_surface_tasks()

    assert new_id == NEW_SEND
    repo.adopt_surfaces.assert_awaited_once_with(OLD_SEND, NEW_SEND)
    rooms.transfer_surfaces.assert_awaited_once_with(OLD_SEND, NEW_SEND)
    # Nothing is POSTED — the card and the topic already exist.
    bot.send_rich_message.assert_not_awaited()


async def test_a_reschedule_restores_the_waiting_glyph_and_the_arrival_buttons(
    registry: dict[int, LabConfig], make_lab_send: Callable[..., LabSend]
) -> None:
    bot = AsyncMock(spec=Bot)
    repo = _repo(make_lab_send)
    repo.create_send.return_value = NEW_SEND
    # After the adoption the fresh row is the NEW send, ANNOUNCED, holding the
    # surfaces it inherited.
    repo.get.return_value = make_lab_send(
        send_id=NEW_SEND,
        lab_id=LAB_ID,
        status="announced",
        board_message_id=BOARD_MSG,
        topic_thread_id=THREAD_ID,
    )

    svc = _service(registry, repo, bot, rooms=AsyncMock(spec=LabRoomsRepository))
    await svc.create_send(
        lab_id=LAB_ID,
        program=LabProgram.DONOR,
        passport_file_id="pX",
        appointment_date=date(2026, 8, 20),
        reschedule_of=OLD_SEND,
    )
    await drain_pending_surface_tasks()

    edit = bot.edit_message_text.await_args_list[-1]
    assert edit.kwargs["message_id"] == BOARD_MSG
    labels = [
        b.text for row in edit.kwargs["reply_markup"].inline_keyboard for b in row
    ]
    assert any("Keldi" in label or "Пришла" in label for label in labels)
    # ⏳ is back in the topic title.
    assert bot.edit_forum_topic.await_args.kwargs["name"].startswith("⏳")


async def test_a_normal_create_still_posts_its_own_card(
    registry: dict[int, LabConfig], make_lab_send: Callable[..., LabSend]
) -> None:
    """The adoption is reschedule-only — a first dispatch is untouched."""
    bot = AsyncMock(spec=Bot)
    bot.send_rich_message.return_value = MagicMock(message_id=99)
    repo = _repo(make_lab_send)
    repo.create_send.return_value = NEW_SEND
    repo.get.return_value = make_lab_send(
        send_id=NEW_SEND, lab_id=LAB_ID, status="announced", board_message_id=None
    )

    svc = _service(registry, repo, bot)
    await svc.create_send(
        lab_id=LAB_ID, program=LabProgram.DONOR, passport_file_id="pX"
    )
    await drain_pending_surface_tasks()

    repo.adopt_surfaces.assert_not_awaited()
    bot.send_rich_message.assert_awaited_once()


def test_the_calendar_glyph_is_gone() -> None:
    """A rescheduled round never renders a closed title any more, so the glyph
    that said «closed, and it was a reschedule» has nothing left to say."""
    assert "📅" not in {g.value for g in ClosedGlyph}
    # `status_glyph` stays TOTAL: a cancel is a cancel, and the reason it once
    # branched on is gone from the signature entirely.
    assert (
        status_glyph(LabSendStatus.CANCELLED, collected=False)
        == ClosedGlyph.CANCELLED.value
    )
    assert status_glyph(LabSendStatus.ANNOUNCED, collected=False) == "⏳"
