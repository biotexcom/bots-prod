"""BoardService — topic open/rebuild, jump-link, the board keyboard.

queue №10 retired the [📋] toggle with the HTML caption: the card is a rich
message whose three groups the CLIENT expands, so `toggle_list` /
`toggle_topic_card` and the persisted `board_expanded` are gone and what is
left of them is `board_keyboard` — the confirm back-out still needs the action
row put back.
"""

from collections.abc import Callable
from unittest.mock import AsyncMock, MagicMock

import pytest
from aiogram import Bot

from apps.lab.config import LabConfig
from apps.lab.features.board.render import (
    card_keyboard,
    force_lang,
    jump_url_for,
)
from apps.lab.features.board.rich_card import build_rich_card
from apps.lab.models.enums import LabProgram
from apps.lab.models.send import LabSend
from apps.lab.models.snapshot import build_initial_snapshot
from apps.lab.repositories.lab_repo import LabRepository
from apps.lab.services.board_service import BoardService
from apps.lab.services.lab_send_watchman import drain_pending_anchor_tasks
from libs.telegram.group_sender import GroupSender
from libs.topics.topic_service import TopicService
from tests.apps.lab.conftest import one_room
from tests.apps.lab.services.conftest import _instant

LAB_ID = 7
GROUP_ID = -1001234567890
BOARD_TOPIC_ID = 2


def _collapsed_groups(rich: object) -> list[str]:
    """The card's three checklist groups, which always travel WITH it now.

    Before queue №10 a freshly posted card carried no checklist at all until
    the operator pressed [📋]; today it carries all three, collapsed, and the
    assertions that read «is the panel hidden?» read «is it collapsed?».
    """
    payload = rich.model_dump(exclude_none=True)  # type: ignore[attr-defined]
    return [
        str(b["summary"])
        for b in payload["blocks"]
        if b.get("type") == "details" and b.get("is_open") is False
    ]


@pytest.fixture
def registry() -> dict[int, LabConfig]:
    return {
        LAB_ID: LabConfig(
            lab_id=LAB_ID,
            name="Lab",
            rooms=one_room(GROUP_ID),
        )
    }


def _service(
    registry: dict[int, LabConfig],
    repo: LabRepository,
    bot: Bot,
    topics: TopicService,
) -> BoardService:
    return BoardService(
        repo=repo,
        topic_service=topics,
        sender=GroupSender(bot, sleeper=_instant),
        registry=registry,
        delivered=AsyncMock(),
    )


async def test_first_open_posts_and_pins_passport(
    registry: dict[int, LabConfig], make_lab_send: Callable[..., LabSend]
) -> None:
    repo = AsyncMock(spec=LabRepository)
    repo.came_at.return_value = None
    repo.get.side_effect = [
        make_lab_send(send_id=5, lab_id=LAB_ID, status="arrived", topic_thread_id=None),
        # fix-3 §4.16: the background anchor re-reads the row the press bound.
        make_lab_send(send_id=5, lab_id=LAB_ID, status="arrived", topic_thread_id=88),
    ]
    repo.read_snapshot.return_value = build_initial_snapshot(LabProgram.SURROGATE, "X")
    repo.has_event.return_value = False  # no prior topic_created → first create
    bot = AsyncMock(spec=Bot)
    bot.send_rich_message.return_value = MagicMock(message_id=70)
    topics = AsyncMock(spec=TopicService)
    topics.ensure_personal_topic.return_value = 88

    svc = _service(registry, repo, bot, topics)
    thread = await svc.open_topic(5, operator_id=111)
    await drain_pending_anchor_tasks()

    assert thread == 88
    # the pinned anchor IS the unified card: photo + card caption + keyboard
    bot.send_rich_message.assert_awaited_once()
    assert bot.send_rich_message.call_args.kwargs["reply_markup"] is not None
    # item 5, in its queue №10 form: the checklist travels WITH the card and
    # every group arrives collapsed.
    assert (
        len(_collapsed_groups(bot.send_rich_message.call_args.kwargs["rich_message"]))
        == 3
    )
    bot.pin_chat_message.assert_awaited_once()
    repo.set_header_message_id.assert_awaited_once_with(5, 70)
    repo.set_topic_thread.assert_awaited_once_with(
        5, 88, restored=False, created_by=111
    )


async def test_open_topic_posts_collapsed_card(
    registry: dict[int, LabConfig], make_lab_send: Callable[..., LabSend]
) -> None:
    # item 5: the pinned topic card opens with its groups COLLAPSED — the
    # client, not the bot, expands them (queue №10).
    repo = AsyncMock(spec=LabRepository)
    repo.came_at.return_value = None
    send = make_lab_send(
        send_id=5, lab_id=LAB_ID, status="arrived", topic_thread_id=None
    )
    # fix-3 §4.16: the background anchor re-reads the row the press bound, and
    # THAT row is what the card is built from.
    bound = make_lab_send(
        send_id=5, lab_id=LAB_ID, status="arrived", topic_thread_id=88
    )
    repo.get.side_effect = [send, bound]
    snap = build_initial_snapshot(LabProgram.SURROGATE, "X")
    repo.read_snapshot.return_value = snap
    repo.manager_pseudonym.return_value = None
    repo.has_event.return_value = False
    bot = AsyncMock(spec=Bot)
    bot.send_rich_message.return_value = MagicMock(message_id=70)
    topics = AsyncMock(spec=TopicService)
    topics.ensure_personal_topic.return_value = 88

    svc = _service(registry, repo, bot, topics)
    await svc.open_topic(5, operator_id=111)
    await drain_pending_anchor_tasks()

    force_lang("uz")
    posted = bot.send_rich_message.call_args.kwargs["rich_message"]
    # The passport is stored under a non-photo id here, so it may not ride an
    # `InputRichBlockPhoto` and the card carries no top image (queue №3's rule).
    assert posted == build_rich_card(bound, snap, manager=None, photo_file_id=None)
    assert len(_collapsed_groups(posted)) == 3


async def test_open_existing_live_topic_does_not_repost(
    registry: dict[int, LabConfig], make_lab_send: Callable[..., LabSend]
) -> None:
    repo = AsyncMock(spec=LabRepository)
    repo.came_at.return_value = None
    repo.get.return_value = make_lab_send(
        send_id=5, lab_id=LAB_ID, status="arrived", topic_thread_id=88
    )
    repo.read_snapshot.return_value = build_initial_snapshot(LabProgram.SURROGATE, "X")
    repo.manager_pseudonym.return_value = None
    bot = AsyncMock(spec=Bot)
    topics = AsyncMock(spec=TopicService)
    topics.ensure_personal_topic.return_value = 88

    svc = _service(registry, repo, bot, topics)
    thread = await svc.open_topic(5, operator_id=111)
    await drain_pending_anchor_tasks()

    assert thread == 88
    bot.send_rich_message.assert_not_awaited()
    repo.touch_activity.assert_awaited_once_with(5)
    repo.set_topic_thread.assert_not_awaited()


async def test_open_after_sweep_rebuilds_and_marks_restored(
    registry: dict[int, LabConfig], make_lab_send: Callable[..., LabSend]
) -> None:
    # A rebuild restores the card in the CURRENT state (marks from the snapshot)
    # and re-pins — no separate passport-files replay (the card IS the anchor).
    repo = AsyncMock(spec=LabRepository)
    repo.came_at.return_value = None
    repo.get.side_effect = [
        make_lab_send(send_id=5, lab_id=LAB_ID, status="arrived", topic_thread_id=None),
        # fix-3 §4.16: the background anchor re-reads the row the press bound.
        make_lab_send(send_id=5, lab_id=LAB_ID, status="arrived", topic_thread_id=88),
    ]
    snap = build_initial_snapshot(LabProgram.SURROGATE, "X")
    snap = snap.model_copy(
        update={
            "slots": [
                snap.slots[0].model_copy(update={"filled": True}),
                *snap.slots[1:],
            ]
        }
    )
    repo.read_snapshot.return_value = snap
    repo.has_event.return_value = True  # prior topic_created exists → rebuild
    bot = AsyncMock(spec=Bot)
    bot.send_rich_message.return_value = MagicMock(message_id=71)
    topics = AsyncMock(spec=TopicService)
    topics.ensure_personal_topic.return_value = 99

    svc = _service(registry, repo, bot, topics)
    thread = await svc.open_topic(5, operator_id=111)
    await drain_pending_anchor_tasks()

    assert thread == 99
    bot.send_rich_message.assert_awaited_once()
    # item 5: the rebuilt card opens collapsed — the restored marks are in the
    # snapshot (restored=True below) and ride the tree's checkboxes.
    assert (
        len(_collapsed_groups(bot.send_rich_message.call_args.kwargs["rich_message"]))
        == 3
    )
    bot.pin_chat_message.assert_awaited_once()
    repo.set_header_message_id.assert_awaited_once_with(5, 71)
    repo.set_topic_thread.assert_awaited_once_with(5, 99, restored=True, created_by=111)


async def test_post_topic_anchor_pins_and_persists(
    registry: dict[int, LabConfig], make_lab_send: Callable[..., LabSend]
) -> None:
    # item 6a: the extracted anchor posts the pinned card + persists the header id —
    # the reusable tail called from open_topic (F2-32: the only topic-open path).
    # The caller owns the set_topic_thread bind (so topic_created fires once), so
    # the anchor never binds.
    repo = AsyncMock(spec=LabRepository)
    repo.came_at.return_value = None
    send = make_lab_send(send_id=5, lab_id=LAB_ID, status="arrived")
    snap = build_initial_snapshot(LabProgram.SURROGATE, "X")
    bot = AsyncMock(spec=Bot)
    bot.send_rich_message.return_value = MagicMock(message_id=70)
    svc = _service(registry, repo, bot, AsyncMock(spec=TopicService))
    cfg = registry[LAB_ID]

    await svc.post_topic_anchor(send, cfg, 88, snap, None, restored=True)

    bot.send_rich_message.assert_awaited_once()
    bot.pin_chat_message.assert_awaited_once()
    repo.set_header_message_id.assert_awaited_once_with(5, 70)
    repo.set_topic_thread.assert_not_awaited()  # the caller owns the bind


def test_jump_link(registry: dict[int, LabConfig]) -> None:
    svc = _service(registry, AsyncMock(), AsyncMock(), AsyncMock())
    assert svc.jump_link(GROUP_ID, 55) == "https://t.me/c/1234567890/55"


async def test_create_passes_program_icon(
    registry: dict[int, LabConfig], make_lab_send: Callable[..., LabSend]
) -> None:
    # A DONOR send's topic is created with the 👶 program icon (design §4.12).
    repo = AsyncMock(spec=LabRepository)
    repo.came_at.return_value = None
    repo.get.return_value = make_lab_send(
        send_id=5,
        lab_id=LAB_ID,
        status="arrived",
        program=LabProgram.DONOR,
        topic_thread_id=None,
    )
    repo.read_snapshot.return_value = build_initial_snapshot(LabProgram.DONOR, "X")
    repo.manager_pseudonym.return_value = None
    repo.has_event.return_value = False
    bot = AsyncMock(spec=Bot)
    bot.send_rich_message.return_value = MagicMock(message_id=70)
    topics = AsyncMock(spec=TopicService)
    topics.ensure_personal_topic.return_value = 88

    svc = _service(registry, repo, bot, topics)
    await svc.open_topic(5, operator_id=1)
    # `open_topic` fires a supervised anchor task; leaving it pending strands it
    # in the module-level set once this loop closes (see the drain's own guard
    # test in test_lab_send_watchman.py).
    await drain_pending_anchor_tasks()
    kwargs = topics.ensure_personal_topic.await_args.kwargs
    assert kwargs["icon_custom_emoji_id"] == "5377675010259297233"  # 👶


async def test_refresh_board_keyboard_blue_after_sweep(
    registry: dict[int, LabConfig], make_lab_send: Callable[..., LabSend]
) -> None:
    # After a sweep NULLs topic_thread_id, the repaint flips the Mavzu button to
    # the 🔵 callback (no green URL to a deleted topic).
    from apps.lab.features.board.callbacks import LabCardAction, LabCardCb

    repo = AsyncMock(spec=LabRepository)
    repo.came_at.return_value = None
    repo.get.return_value = make_lab_send(
        send_id=5,
        lab_id=LAB_ID,
        status="arrived",
        board_message_id=42,
        topic_thread_id=None,
    )
    repo.read_snapshot.return_value = build_initial_snapshot(LabProgram.DONOR, None)
    repo.has_event.return_value = False
    bot = AsyncMock(spec=Bot)
    svc = _service(registry, repo, bot, AsyncMock())
    await svc.refresh_board_keyboard(5)
    kb = bot.edit_message_reply_markup.await_args.kwargs["reply_markup"]
    (mavzu,) = kb.inline_keyboard[0]  # queue №10: Mavzu owns the top row alone
    assert mavzu.url is None
    assert LabCardCb.unpack(mavzu.callback_data).act is LabCardAction.TOPIC


async def test_refresh_board_keyboard_force_no_topic_flips_blue_before_null(
    registry: dict[int, LabConfig], make_lab_send: Callable[..., LabSend]
) -> None:
    # F4: the sweep repaints 🔵 BEFORE it NULLs the thread. force_no_topic renders the
    # 🔵 (recreate) button even while topic_thread_id is STILL set, so a repaint failure
    # self-heals on the next sweep instead of leaving a dangling green link.
    from apps.lab.features.board.callbacks import LabCardAction, LabCardCb

    repo = AsyncMock(spec=LabRepository)
    repo.came_at.return_value = None
    repo.get.return_value = make_lab_send(
        send_id=5,
        lab_id=LAB_ID,
        status="arrived",
        board_message_id=42,
        topic_thread_id=88,  # thread STILL set — not yet swept
    )
    repo.read_snapshot.return_value = build_initial_snapshot(LabProgram.DONOR, None)
    repo.has_event.return_value = False
    bot = AsyncMock(spec=Bot)
    svc = _service(registry, repo, bot, AsyncMock())
    await svc.refresh_board_keyboard(5, force_no_topic=True)
    kb = bot.edit_message_reply_markup.await_args.kwargs["reply_markup"]
    (mavzu,) = kb.inline_keyboard[0]  # queue №10: Mavzu owns the top row alone
    assert mavzu.url is None  # 🔵 callback, NOT a 🟢 link to the doomed topic
    assert LabCardCb.unpack(mavzu.callback_data).act is LabCardAction.TOPIC


async def test_board_keyboard_rebuilds_the_action_row_from_the_send(
    registry: dict[int, LabConfig], make_lab_send: Callable[..., LabSend]
) -> None:
    """What survived the [📋] toggle: the confirm back-out needs the board card's
    action row put back, and it must be the SAME row every other repaint paints
    — computed from the send, never remembered."""
    repo = AsyncMock(spec=LabRepository)
    repo.came_at.return_value = None
    repo.closed_at.return_value = None
    send = make_lab_send(
        send_id=5, lab_id=LAB_ID, status="arrived", program=LabProgram.DONOR
    )
    repo.get.return_value = send
    snap = build_initial_snapshot(LabProgram.DONOR, None)
    repo.read_snapshot.return_value = snap
    svc = _service(registry, repo, AsyncMock(), AsyncMock())

    kb = await svc.board_keyboard(5)

    assert kb == card_keyboard(
        send,
        place="board",
        collected=snap.collected,
        jump_url=jump_url_for(GROUP_ID, send),
    )


async def test_the_board_keyboard_never_writes_any_card_state(
    registry: dict[int, LabConfig], make_lab_send: Callable[..., LabSend]
) -> None:
    """queue №10's point, as behaviour: the card has NO bot-side expand state.
    `board_keyboard` reads the send and the snapshot and writes nothing — the
    old `toggle_list` persisted a `board_expanded` flag on every press."""
    repo = AsyncMock(spec=LabRepository)
    repo.came_at.return_value = None
    repo.closed_at.return_value = None
    repo.get.return_value = make_lab_send(
        send_id=5, lab_id=LAB_ID, status="announced", program=LabProgram.DONOR
    )
    repo.read_snapshot.return_value = build_initial_snapshot(LabProgram.DONOR, None)
    svc = _service(registry, repo, AsyncMock(), AsyncMock())

    await svc.board_keyboard(5)

    assert not [c for c in repo.mock_calls if "set_" in str(c)]
