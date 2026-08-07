"""T32 (queue §12 (7)): her two cards are twins, and each links to the other.

The board card has carried «📂 Топик» since the board existed. What was missing
is the way BACK: somebody reading the pinned card inside her topic had no way to
reach the board card, which is where the arrival buttons live. Both links are
green URL buttons — a callback would be a second way to create what already
exists (T30).
"""

from __future__ import annotations

from collections.abc import Callable
from typing import Any
from unittest.mock import AsyncMock, MagicMock

from aiogram import Bot
from aiogram.exceptions import TelegramNotFound
from aiogram.types import InlineKeyboardMarkup

from apps.lab.config import LabConfig
from apps.lab.features.board.card_sync import CardSyncDeps, sync_card_copies
from apps.lab.features.board.render import card_keyboard, card_url_for, jump_url_for
from apps.lab.features.board.templates import BoardTemplates
from apps.lab.models.enums import LabProgram
from apps.lab.models.send import LabSend
from apps.lab.models.snapshot import LabSnapshot, build_initial_snapshot
from apps.lab.repositories.lab_repo import LabRepository
from apps.lab.repositories.lab_rooms_repo import LabRoomsRepository, SendSurface
from apps.lab.services.board_service import BoardService
from libs.core.i18n import _lang_var
from libs.telegram.group_sender import GroupSender
from libs.topics.topic_service import TopicService
from tests.apps.lab.conftest import two_rooms
from tests.apps.lab.services.conftest import _instant

GROUP_ID = -1_001_234_567_890
BOARD_MSG = 42
TOPIC_MSG = 99
THREAD_ID = 7
LAB_ID = 7


def _send(make_lab_send: Callable[..., LabSend], **overrides: Any) -> LabSend:
    return make_lab_send(
        send_id=5,
        lab_id=LAB_ID,
        status="arrived",
        program="surrogate",
        board_message_id=BOARD_MSG,
        topic_thread_id=THREAD_ID,
        **overrides,
    )


def _snapshot(*, header: int | None = TOPIC_MSG) -> LabSnapshot:
    base = build_initial_snapshot(LabProgram.SURROGATE, "KARIMOVA AZIZA")
    return base.model_copy(update={"header_message_id": header})


def _repo(send: LabSend) -> AsyncMock:
    repo = AsyncMock(spec=LabRepository)
    repo.get.return_value = send
    repo.manager_pseudonym.return_value = "Дана"
    repo.came_at.return_value = None
    repo.closed_at.return_value = None
    return repo


def _urls(kb: InlineKeyboardMarkup) -> list[str | None]:
    return [b.url for row in kb.inline_keyboard for b in row]


def _labels(kb: InlineKeyboardMarkup) -> list[str]:
    return [b.text for row in kb.inline_keyboard for b in row]


def test_topic_card_links_to_the_board_card(
    make_lab_send: Callable[..., LabSend],
) -> None:
    _lang_var.set("ru")
    kb = card_keyboard(
        _send(make_lab_send),
        place="topic",
        collected=False,
        jump_url=None,
        card_url=card_url_for(GROUP_ID, BOARD_MSG),
    )

    assert _labels(kb) == [BoardTemplates.card()]
    assert _urls(kb) == [card_url_for(GROUP_ID, BOARD_MSG)]


def test_a_topic_card_whose_board_copy_is_unknown_carries_no_link(
    make_lab_send: Callable[..., LabSend],
) -> None:
    # The board card is posted first, so this is a transient state — and an
    # absent button is honest where a dead one would not be.
    kb = card_keyboard(
        _send(make_lab_send), place="topic", collected=False, jump_url=None
    )

    assert kb.inline_keyboard == []


def test_board_card_links_to_the_topic(make_lab_send: Callable[..., LabSend]) -> None:
    _lang_var.set("ru")
    send = _send(make_lab_send)
    kb = card_keyboard(
        send,
        place="board",
        collected=False,
        jump_url=jump_url_for(GROUP_ID, send),
    )

    assert BoardTemplates.topic() in _labels(kb)
    assert jump_url_for(GROUP_ID, send) in _urls(kb)


def test_both_buttons_are_green_url_buttons(
    make_lab_send: Callable[..., LabSend],
) -> None:
    send = _send(make_lab_send)
    topic_kb = card_keyboard(
        send,
        place="topic",
        collected=False,
        jump_url=None,
        card_url=card_url_for(GROUP_ID, BOARD_MSG),
    )
    board_kb = card_keyboard(
        send, place="board", collected=False, jump_url=jump_url_for(GROUP_ID, send)
    )

    twin_buttons = [
        b
        for kb in (topic_kb, board_kb)
        for row in kb.inline_keyboard
        for b in row
        if b.url is not None
    ]
    assert len(twin_buttons) == 2
    for button in twin_buttons:
        assert button.style == "success"
        assert button.callback_data is None


async def test_her_topic_is_anchored_in_every_room(
    make_lab_send: Callable[..., LabSend],
) -> None:
    """T30 opened her topic in every room but pinned a card only in the primary
    one, so the twin room's topic stood empty — and an empty topic has nowhere
    to put T32's 🗂 link. The anchor is per-room now, idempotent per (send, room),
    and each copy links to the board card of ITS OWN room."""
    bot = AsyncMock(spec=Bot)
    bot.send_rich_message.side_effect = [
        MagicMock(message_id=111),
        MagicMock(message_id=222),
    ]
    repo = _repo(_send(make_lab_send))
    repo.read_snapshot.return_value = _snapshot(header=None)
    repo.has_event.return_value = False
    rooms = AsyncMock(spec=LabRoomsRepository)
    rooms.surfaces_for.return_value = [
        SendSurface(5, 1, THREAD_ID, 900, None),
        SendSurface(5, 2, 77, 901, None),
    ]
    uz_group, ru_group = -1_001_000_000_001, -1_001_000_000_002
    registry = {
        LAB_ID: LabConfig(
            lab_id=LAB_ID, name="Lab", rooms=two_rooms(uz_group, ru_group)
        )
    }
    sender = GroupSender(bot, sleeper=_instant)
    svc = BoardService(
        repo=repo,
        topic_service=AsyncMock(spec=TopicService),
        sender=sender,
        registry=registry,
        delivered=AsyncMock(),
        rooms=rooms,
    )
    try:
        await svc.ensure_topic_anchor(5)
    finally:
        await sender.stop()

    posted = {
        c.kwargs["chat_id"]: c.kwargs["message_thread_id"]
        for c in bot.send_rich_message.await_args_list
    }
    assert posted == {uz_group: THREAD_ID, ru_group: 77}
    links = [
        b.url
        for c in bot.send_rich_message.await_args_list
        for row in c.kwargs["reply_markup"].inline_keyboard
        for b in row
    ]
    # `rooms_in_order` sorts by language, so the RU room is visited first.
    assert links == [card_url_for(ru_group, 901), card_url_for(uz_group, 900)]
    # Only the PRIMARY (the lab's own-language) room's anchor rides the
    # backwards-read column.
    repo.set_header_message_id.assert_awaited_once_with(5, 222)


async def test_a_room_already_anchored_is_not_anchored_twice(
    make_lab_send: Callable[..., LabSend],
) -> None:
    bot = AsyncMock(spec=Bot)
    bot.send_rich_message.return_value = MagicMock(message_id=222)
    repo = _repo(_send(make_lab_send))
    repo.read_snapshot.return_value = _snapshot(header=None)
    repo.has_event.return_value = False
    rooms = AsyncMock(spec=LabRoomsRepository)
    rooms.surfaces_for.return_value = [
        SendSurface(5, 1, THREAD_ID, 900, 555),  # the UZ room already has its card
        SendSurface(5, 2, 77, 901, None),
    ]
    uz_group, ru_group = -1_001_000_000_001, -1_001_000_000_002
    sender = GroupSender(bot, sleeper=_instant)
    svc = BoardService(
        repo=repo,
        topic_service=AsyncMock(spec=TopicService),
        sender=sender,
        registry={
            LAB_ID: LabConfig(
                lab_id=LAB_ID, name="Lab", rooms=two_rooms(uz_group, ru_group)
            )
        },
        delivered=AsyncMock(),
        rooms=rooms,
    )
    try:
        await svc.ensure_topic_anchor(5)
    finally:
        await sender.stop()

    assert [c.kwargs["chat_id"] for c in bot.send_rich_message.await_args_list] == [
        ru_group
    ]


async def test_a_recreated_board_card_rewrites_the_topic_side_link(
    make_lab_send: Callable[..., LabSend],
) -> None:
    """The link is a URL, so a re-posted board card leaves the topic pointing at
    a message that no longer exists. The seam repaints the board copy FIRST and
    the topic copy from its CURRENT id, so the rewrite happens in the same
    operation rather than waiting for the next unrelated change."""
    bot = AsyncMock(spec=Bot)
    bot.send_rich_message.return_value = MagicMock(message_id=4321)
    # The board edit fails (its card is gone); the topic edit lands.
    bot.edit_message_text.side_effect = [
        TelegramNotFound(method=MagicMock(), message="message to edit not found"),
        MagicMock(),
    ]
    rooms = AsyncMock(spec=LabRoomsRepository)
    rooms.surfaces_for.return_value = [
        SendSurface(5, 1, THREAD_ID, BOARD_MSG, TOPIC_MSG)
    ]
    registry = {
        LAB_ID: LabConfig(
            lab_id=LAB_ID, name="Lab", rooms={"uz": two_rooms(GROUP_ID, -1)["uz"]}
        )
    }
    deps = CardSyncDeps(
        sender=GroupSender(bot, sleeper=_instant),
        repo=_repo(_send(make_lab_send)),
        rooms=rooms,
        registry=registry,
    )
    try:
        await sync_card_copies(deps, send_id=5, group_id=GROUP_ID, snapshot=_snapshot())
    finally:
        await deps.sender.stop()

    topic_edit = bot.edit_message_text.await_args_list[-1]
    assert topic_edit.kwargs["message_id"] == TOPIC_MSG
    assert _urls(topic_edit.kwargs["reply_markup"]) == [card_url_for(GROUP_ID, 4321)]


async def test_the_confirm_row_appears_on_the_card_in_every_room(
    make_lab_send: Callable[..., LabSend],
) -> None:
    """Owner 2026-08-07: «должен на обеих менять, они идентичны».

    The two rooms are the same room said twice, and that includes what the card
    looks like MID-decision. A manager watching the Russian card must see it go
    into the confirm and come back out, not sit on stale arrival buttons until
    somebody else finishes deciding.
    """
    bot = AsyncMock(spec=Bot)
    repo = _repo(_send(make_lab_send))
    repo.read_snapshot.return_value = _snapshot(header=None)
    rooms = AsyncMock(spec=LabRoomsRepository)
    rooms.surfaces_for.return_value = [
        SendSurface(5, 1, THREAD_ID, 900, None),
        SendSurface(5, 2, 77, 901, None),
    ]
    uz_group, ru_group = -1_001_000_000_001, -1_001_000_000_002
    sender = GroupSender(bot, sleeper=_instant)
    svc = BoardService(
        repo=repo,
        topic_service=AsyncMock(spec=TopicService),
        sender=sender,
        registry={
            LAB_ID: LabConfig(
                lab_id=LAB_ID, name="Lab", rooms=two_rooms(uz_group, ru_group)
            )
        },
        delivered=AsyncMock(),
        rooms=rooms,
    )
    try:
        # The press landed in the UZ room; the handler edited that message
        # itself, so only the RU card is this method's business.
        await svc.mirror_arrival_keyboard(
            5, origin_group_id=uz_group, confirm="came"
        )
    finally:
        await sender.stop()

    calls = bot.edit_message_reply_markup.await_args_list
    assert [c.kwargs["chat_id"] for c in calls] == [ru_group]
    assert calls[0].kwargs["message_id"] == 901
    labels = [
        b.text for row in calls[0].kwargs["reply_markup"].inline_keyboard for b in row
    ]
    # …and in the RUSSIAN room's own words.
    assert labels == ["✅ Да, пришла", "◀ Нет"]


async def test_backing_out_of_the_confirm_restores_every_room(
    make_lab_send: Callable[..., LabSend],
) -> None:
    """◀ Нет puts the action row back — in the twin too, or the Russian card is
    left frozen on a decision nobody made."""
    bot = AsyncMock(spec=Bot)
    # ANNOUNCED — the only state whose card carries the arrival pair, so it is
    # the only one whose back-out has something to restore.
    repo = _repo(
        make_lab_send(
            send_id=5,
            lab_id=LAB_ID,
            status="announced",
            program="surrogate",
            board_message_id=BOARD_MSG,
            topic_thread_id=THREAD_ID,
        )
    )
    repo.read_snapshot.return_value = _snapshot(header=None)
    rooms = AsyncMock(spec=LabRoomsRepository)
    rooms.surfaces_for.return_value = [
        SendSurface(5, 1, THREAD_ID, 900, None),
        SendSurface(5, 2, 77, 901, None),
    ]
    uz_group, ru_group = -1_001_000_000_001, -1_001_000_000_002
    sender = GroupSender(bot, sleeper=_instant)
    svc = BoardService(
        repo=repo,
        topic_service=AsyncMock(spec=TopicService),
        sender=sender,
        registry={
            LAB_ID: LabConfig(
                lab_id=LAB_ID, name="Lab", rooms=two_rooms(uz_group, ru_group)
            )
        },
        delivered=AsyncMock(),
        rooms=rooms,
    )
    try:
        await svc.mirror_arrival_keyboard(5, origin_group_id=uz_group, confirm=None)
    finally:
        await sender.stop()

    calls = bot.edit_message_reply_markup.await_args_list
    assert [c.kwargs["chat_id"] for c in calls] == [ru_group]
    labels = [
        b.text for row in calls[0].kwargs["reply_markup"].inline_keyboard for b in row
    ]
    assert "✅ Пришла" in labels and "❌ Не пришла" in labels
    assert "✅ Да, пришла" not in labels  # the confirm row is gone, not kept
