"""dialog_collapse — the standing ending of every brain dialog (1c §4.2):
edit the last bot message into a fresh anchor card, bulk-delete the rest,
persist the anchor msg-id; dead edit falls back to a repost."""

from __future__ import annotations

from unittest.mock import AsyncMock, MagicMock

from aiogram.exceptions import TelegramBadRequest

from libs.flows.dialog_collapse import CollapsePolicy, collapse_dialog


def _as_mock(obj: object) -> AsyncMock:
    """The policy bundle carries runtime AsyncMocks behind Callable field types —
    narrow explicitly so strict mypy sees the mock assertion surface."""
    assert isinstance(obj, AsyncMock)
    return obj


async def test_happy_path_edits_last_and_deletes_rest() -> None:
    bot = AsyncMock()
    policy = CollapsePolicy(
        edit_into_anchor=AsyncMock(),
        repost_anchor=AsyncMock(return_value=999),
        save_anchor_msg_id=AsyncMock(),
    )
    await collapse_dialog(
        bot,
        chat_id=1,
        dialog_msg_ids=[10, 11, 12],
        last_bot_msg_id=12,
        policy=policy,
    )
    _as_mock(policy.edit_into_anchor).assert_awaited_once_with(12)
    _as_mock(policy.save_anchor_msg_id).assert_awaited_once_with(12)
    _as_mock(policy.repost_anchor).assert_not_awaited()
    bot.delete_messages.assert_awaited_once_with(1, [10, 11])


async def test_dead_edit_falls_back_to_repost() -> None:
    bot = AsyncMock()
    policy = CollapsePolicy(
        edit_into_anchor=AsyncMock(
            side_effect=TelegramBadRequest(method=MagicMock(), message="dead")
        ),
        repost_anchor=AsyncMock(return_value=999),
        save_anchor_msg_id=AsyncMock(),
    )
    await collapse_dialog(
        bot, chat_id=1, dialog_msg_ids=[10, 12], last_bot_msg_id=12, policy=policy
    )
    _as_mock(policy.save_anchor_msg_id).assert_awaited_once_with(999)
    bot.delete_messages.assert_awaited_once_with(1, [10, 12])  # dead anchor deleted too


async def test_no_last_bot_msg_reposts() -> None:
    bot = AsyncMock()
    policy = CollapsePolicy(
        edit_into_anchor=AsyncMock(),
        repost_anchor=AsyncMock(return_value=777),
        save_anchor_msg_id=AsyncMock(),
    )
    await collapse_dialog(
        bot, chat_id=1, dialog_msg_ids=[10, 11], last_bot_msg_id=None, policy=policy
    )
    _as_mock(policy.edit_into_anchor).assert_not_awaited()
    _as_mock(policy.save_anchor_msg_id).assert_awaited_once_with(777)
    bot.delete_messages.assert_awaited_once_with(1, [10, 11])


async def test_empty_dialog_no_delete_call() -> None:
    bot = AsyncMock()
    policy = CollapsePolicy(
        edit_into_anchor=AsyncMock(),
        repost_anchor=AsyncMock(return_value=1),
        save_anchor_msg_id=AsyncMock(),
    )
    await collapse_dialog(
        bot, chat_id=1, dialog_msg_ids=[5], last_bot_msg_id=5, policy=policy
    )
    # the anchor itself is excluded → nothing left to delete
    bot.delete_messages.assert_not_awaited()
