"""№7/№7a: ONE seam repaints EVERY copy of a send's card.

Owner's live ruling 2026-08-05 (queue §7): «any change to a girl repaints BOTH
lab cards AT ONCE — the manager must never press anything to see the truth».
Before T7 the four `SendService` tails (came · no-show · rename · program switch)
edited the BOARD copy only, so the pinned topic card kept showing yesterday's
state until somebody re-opened the topic.

C24 records the deliberate consequence: those four tails now inherit the F2-62
lost-twin RECREATE they never had. Both halves are pinned below.
"""

from __future__ import annotations

from collections.abc import Callable
from typing import Any
from unittest.mock import AsyncMock, MagicMock

import pytest
from aiogram import Bot
from aiogram.exceptions import TelegramNotFound

from apps.lab.features.board.card_sync import CardSyncDeps, sync_card_copies
from apps.lab.features.board.templates import BoardTemplates
from apps.lab.models.enums import LabProgram
from apps.lab.models.send import LabSend
from apps.lab.models.snapshot import LabSnapshot, build_initial_snapshot
from apps.lab.repositories.lab_repo import LabRepository
from libs.telegram.group_sender import GroupSender
from tests.apps.lab.services.conftest import _instant

GROUP_ID = -1001234567890
BOARD_MSG = 42
TOPIC_MSG = 99


def _snapshot(*, header: int | None = TOPIC_MSG) -> LabSnapshot:
    base = build_initial_snapshot(LabProgram.SURROGATE, "KARIMOVA AZIZA")
    return base.model_copy(update={"header_message_id": header})


def _deps(bot: AsyncMock, repo: AsyncMock) -> CardSyncDeps:
    return CardSyncDeps(sender=GroupSender(bot, sleeper=_instant), repo=repo)


def _repo(send: LabSend) -> AsyncMock:
    repo = AsyncMock(spec=LabRepository)
    repo.get.return_value = send
    repo.manager_pseudonym.return_value = "Дана"
    repo.came_at.return_value = None
    repo.closed_at.return_value = None
    return repo


def _send(make_lab_send: Callable[..., LabSend], **overrides: Any) -> LabSend:
    return make_lab_send(
        send_id=5,
        lab_id=7,
        status="arrived",
        program="surrogate",
        board_message_id=BOARD_MSG,
        topic_thread_id=7,
        **overrides,
    )


async def _sync(
    bot: AsyncMock, repo: AsyncMock, snapshot: LabSnapshot | None = None
) -> None:
    deps = _deps(bot, repo)
    try:
        await sync_card_copies(
            deps, send_id=5, group_id=GROUP_ID, snapshot=snapshot or _snapshot()
        )
    finally:
        await deps.sender.stop()


def _edited_ids(bot: AsyncMock) -> list[int]:
    return [c.kwargs["message_id"] for c in bot.edit_message_text.await_args_list]


async def test_a_status_transition_repaints_both_copies(
    make_lab_send: Callable[..., LabSend],
) -> None:
    """The came / no-show / rename / program-switch shape: one seam call, TWO
    edits, each on its own message id and each carrying its own keyboard.

    The BOARD copy goes first since T32: the topic card's 🗂 link carries the
    board card's message id, so a board copy that had to be re-posted has to be
    painted before the copy that links to it."""
    bot = AsyncMock(spec=Bot)
    await _sync(bot, _repo(_send(make_lab_send)))

    assert _edited_ids(bot) == [BOARD_MSG, TOPIC_MSG]
    for call in bot.edit_message_text.await_args_list:
        assert call.kwargs["reply_markup"] is not None


async def test_both_copies_now_render_identically(
    make_lab_send: Callable[..., LabSend],
) -> None:
    """queue №10 removed the difference. The pinned topic card used to render
    EXPANDED while the board card kept the operator's persisted state (F2-54);
    the card is a rich message now and the CLIENT expands a collapsed group, so
    the two trees are the same and only the KEYBOARDS differ — the topic copy
    carries none, because it already lives inside the topic."""
    bot = AsyncMock(spec=Bot)
    await _sync(bot, _repo(_send(make_lab_send)))

    board_call, topic_call = bot.edit_message_text.await_args_list
    assert topic_call.kwargs["rich_message"] == board_call.kwargs["rich_message"]
    # The topic copy's ONLY button is T32's 🗂 link back to the board card.
    assert [
        b.text for row in topic_call.kwargs["reply_markup"].inline_keyboard for b in row
    ] == [BoardTemplates.card()]
    assert board_call.kwargs["reply_markup"].inline_keyboard != []


async def test_a_send_with_no_topic_copy_yet_repaints_only_the_board(
    make_lab_send: Callable[..., LabSend],
) -> None:
    """A send whose topic anchor was never posted is the normal pre-surface
    state — not a lost twin, so nothing is recreated."""
    bot = AsyncMock(spec=Bot)
    await _sync(bot, _repo(_send(make_lab_send)), _snapshot(header=None))

    assert _edited_ids(bot) == [BOARD_MSG]
    bot.send_rich_message.assert_not_awaited()


async def test_a_lost_topic_copy_is_recreated_and_the_board_copy_still_repaints(
    make_lab_send: Callable[..., LabSend],
) -> None:
    """C24 + F2-62: the four `SendService` tails inherit the recreate. A topic
    card that no longer edits is re-posted, rebound and re-pinned, and the board
    copy's own repaint is NOT skipped by that work."""
    bot = AsyncMock(spec=Bot)
    bot.send_rich_message.return_value = MagicMock(message_id=1234)
    # T32 order: the board edit lands first, the topic edit then fails.
    bot.edit_message_text.side_effect = [
        MagicMock(),
        TelegramNotFound(method=MagicMock(), message="message to edit not found"),
    ]
    repo = _repo(_send(make_lab_send))

    await _sync(bot, repo)

    assert _edited_ids(bot) == [BOARD_MSG, TOPIC_MSG]  # the board one still ran
    bot.send_rich_message.assert_awaited_once()
    repo.set_header_message_id.assert_awaited_once_with(5, 1234)
    bot.pin_chat_message.assert_awaited_once()


async def test_a_lost_board_copy_is_recreated_and_rebound(
    make_lab_send: Callable[..., LabSend],
) -> None:
    bot = AsyncMock(spec=Bot)
    bot.send_rich_message.return_value = MagicMock(message_id=4321)
    # T32 order: the BOARD edit runs first, so its failure is the first effect.
    bot.edit_message_text.side_effect = [
        TelegramNotFound(method=MagicMock(), message="message to edit not found"),
        MagicMock(),
    ]
    repo = _repo(_send(make_lab_send))

    await _sync(bot, repo)

    repo.set_board_message_id.assert_awaited_once_with(5, 4321)
    bot.pin_chat_message.assert_not_awaited()  # only the topic copy is pinned


async def test_a_failed_recreate_degrades_instead_of_breaking_the_caller(
    make_lab_send: Callable[..., LabSend],
) -> None:
    """A repaint runs AFTER a committed transition — it may never turn that
    transition into an exception (error-handling.md §5)."""
    bot = AsyncMock(spec=Bot)
    bot.edit_message_text.side_effect = TelegramNotFound(
        method=MagicMock(), message="message to edit not found"
    )
    bot.send_rich_message.side_effect = TelegramNotFound(
        method=MagicMock(), message="chat not found"
    )

    await _sync(bot, _repo(_send(make_lab_send)))  # must not raise


async def test_a_vanished_send_is_loud_not_silent(
    make_lab_send: Callable[..., LabSend],
) -> None:
    """The seam repaints from the freshest row; if the row is gone the caller is
    holding a fiction and must hear about it."""
    bot = AsyncMock(spec=Bot)
    repo = _repo(_send(make_lab_send))
    repo.get.return_value = None

    with pytest.raises(ValueError, match="vanished"):
        await _sync(bot, repo)
