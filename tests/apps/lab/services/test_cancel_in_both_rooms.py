"""A cancel must reach EVERY room, not just the lab's own-language one.

The bug this pins, found 2026-08-07 after E3 merged: `cancel_send` wrote the
tombstone with ONE direct card edit into `cfg.primary_room`, and the comment
justifying that said the twin copy's fate «belongs to the topic (the sweep
removes it)» — the sweep T43 had deleted in the very same phase. So a cancelled
round kept a LIVE arrival keyboard in the Russian room, and pressing it there
resurrected the round (`_transition` carries no closed-round precondition).

The owner's rule the fix restores: the two rooms are the same room said twice —
identical in everything, differing only by language.
"""

from __future__ import annotations

from collections.abc import Callable
from unittest.mock import AsyncMock

from aiogram import Bot

from apps.lab.config import LabConfig
from apps.lab.models.enums import LabProgram
from apps.lab.models.send import LabSend
from apps.lab.models.snapshot import build_initial_snapshot
from apps.lab.repositories.lab_repo import LabRepository
from apps.lab.repositories.lab_rooms_repo import LabRoomsRepository, SendSurface
from apps.lab.services.send_service import SendService, SurfaceDeps
from libs.telegram.group_sender import GroupSender
from libs.topics.topic_service import TopicService
from tests.apps.lab.conftest import rich_text, two_rooms
from tests.apps.lab.services.conftest import _instant

LAB_ID = 7
UZ_GROUP = -1_001_000_000_001
RU_GROUP = -1_001_000_000_002
UZ_CARD = 900
RU_CARD = 901


def _registry() -> dict[int, LabConfig]:
    return {
        LAB_ID: LabConfig(
            lab_id=LAB_ID, name="Lab", rooms=two_rooms(UZ_GROUP, RU_GROUP)
        )
    }


def _pair_repo(make_lab_send: Callable[..., LabSend]) -> AsyncMock:
    """A repo whose second `get` sees the flipped status, as production does.

    `cancel_send` reads the row, marks it cancelled, then repaints — the repaint
    must paint from the FRESH row, which is what makes the card terminal.
    """
    repo = AsyncMock(spec=LabRepository)
    repo.read_snapshot.return_value = build_initial_snapshot(LabProgram.SURROGATE, None)
    repo.manager_pseudonym.return_value = None
    repo.came_at.return_value = None
    repo.closed_at.return_value = None
    repo.get.side_effect = [
        make_lab_send(
            send_id=5,
            lab_id=LAB_ID,
            status="announced",
            board_message_id=UZ_CARD,
            topic_thread_id=42,
        ),
        make_lab_send(
            send_id=5,
            lab_id=LAB_ID,
            status="cancelled",
            board_message_id=UZ_CARD,
            topic_thread_id=42,
        ),
        make_lab_send(
            send_id=5,
            lab_id=LAB_ID,
            status="cancelled",
            board_message_id=UZ_CARD,
            topic_thread_id=42,
        ),
    ]
    return repo


async def test_a_cancel_tombstones_the_card_in_every_room(
    make_lab_send: Callable[..., LabSend],
) -> None:
    repo = _pair_repo(make_lab_send)
    rooms = AsyncMock(spec=LabRoomsRepository)
    rooms.surfaces_for.return_value = [
        SendSurface(5, 1, 42, UZ_CARD, None),
        SendSurface(5, 2, 77, RU_CARD, None),
    ]
    bot = AsyncMock(spec=Bot)
    sender = GroupSender(bot, sleeper=_instant)
    svc = SendService(
        repo=repo,
        sender=sender,
        registry=_registry(),
        topic_service=AsyncMock(spec=TopicService),
        surfaces=SurfaceDeps(rooms=rooms),
    )
    try:
        await svc.cancel_send(5, reason="closed_by_manager")
    finally:
        await sender.stop()

    painted = {
        c.kwargs["chat_id"]: c.kwargs for c in bot.edit_message_text.await_args_list
    }
    assert set(painted) == {UZ_GROUP, RU_GROUP}, (
        "the cancel reached only one room — the twin still shows a live card"
    )
    assert painted[UZ_GROUP]["message_id"] == UZ_CARD
    assert painted[RU_GROUP]["message_id"] == RU_CARD
    for group_id, kwargs in painted.items():
        markup = kwargs["reply_markup"]
        buttons = [] if markup is None else list(markup.inline_keyboard)
        assert not buttons, (
            f"room {group_id} kept a pressable keyboard on a cancelled round"
        )
    # Each copy says it in its OWN language — the pair differs only by that.
    assert "Bekor qilindi" in rich_text(painted[UZ_GROUP]["rich_message"])
    assert "Отменено" in rich_text(painted[RU_GROUP]["rich_message"])
