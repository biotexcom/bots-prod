"""Tests for MainMessageService — anchor + main coordinator (Phase S5c)."""

from __future__ import annotations

from unittest.mock import AsyncMock, MagicMock, call

import pytest
from aiogram import Bot
from aiogram.exceptions import (
    TelegramBadRequest,
    TelegramForbiddenError,
    TelegramNotFound,
)
from aiogram.types import InlineKeyboardMarkup

from apps.call_bot.repositories.redis_session import RedisTraineeSession
from apps.call_bot.services.main_message_service import (
    MainMessageService,
    _anchor_text,
)


@pytest.fixture
def session_mock() -> AsyncMock:
    s = AsyncMock(spec=RedisTraineeSession)
    s.get_active_tab = AsyncMock(return_value="obzvon")
    s.save_active_tab = AsyncMock()
    s.save_main_msg_id = AsyncMock()
    s.save_anchor_msg_id = AsyncMock()
    s.get_anchor_msg_id = AsyncMock(return_value=None)
    s.track_cleanup_msg_id = AsyncMock()
    return s


@pytest.fixture
def bot_mock() -> MagicMock:
    b = MagicMock(spec=Bot)
    b.send_message = AsyncMock()
    b.edit_message_text = AsyncMock()
    b.edit_message_reply_markup = AsyncMock()
    b.delete_message = AsyncMock()
    b.pin_chat_message = AsyncMock()
    return b


def _msg(message_id: int) -> MagicMock:
    m = MagicMock()
    m.message_id = message_id
    return m


# ---------- install_main ----------


async def test_install_main_sends_anchor_then_main(
    session_mock: AsyncMock, bot_mock: MagicMock
) -> None:
    bot_mock.send_message.side_effect = [_msg(1001), _msg(1002)]
    svc = MainMessageService(session_mock, bot_mock)

    anchor_id, main_id = await svc.install_main(
        42, content_text="HELLO", content_kb=None
    )

    assert (anchor_id, main_id) == (1001, 1002)
    assert bot_mock.send_message.await_count == 2
    # anchor first, with the anchor text
    first_call = bot_mock.send_message.await_args_list[0]
    assert first_call.kwargs["text"] == _anchor_text()
    # main second, with content text
    second_call = bot_mock.send_message.await_args_list[1]
    assert second_call.kwargs["text"] == "HELLO"


async def test_install_main_tracks_both_ids_in_cleanup_list(
    session_mock: AsyncMock, bot_mock: MagicMock
) -> None:
    bot_mock.send_message.side_effect = [_msg(1001), _msg(1002)]
    svc = MainMessageService(session_mock, bot_mock)

    await svc.install_main(42, content_text="x", content_kb=None)

    assert session_mock.track_cleanup_msg_id.await_args_list == [
        call(42, 1001),
        call(42, 1002),
    ]


async def test_install_main_persists_anchor_main_active_tab(
    session_mock: AsyncMock, bot_mock: MagicMock
) -> None:
    bot_mock.send_message.side_effect = [_msg(1001), _msg(1002)]
    svc = MainMessageService(session_mock, bot_mock)

    await svc.install_main(42, content_text="x", content_kb=None)

    session_mock.save_anchor_msg_id.assert_awaited_once_with(42, 1001)
    session_mock.save_main_msg_id.assert_awaited_once_with(42, 1002)
    session_mock.save_active_tab.assert_awaited_once_with(42, "obzvon")


async def test_install_main_uses_provided_active_tab(
    session_mock: AsyncMock, bot_mock: MagicMock
) -> None:
    bot_mock.send_message.side_effect = [_msg(1001), _msg(1002)]
    svc = MainMessageService(session_mock, bot_mock)

    await svc.install_main(
        42, active_tab="potential", content_text="x", content_kb=None
    )

    session_mock.save_active_tab.assert_awaited_once_with(42, "potential")


async def test_install_main_anchor_uses_inline_keyboard(
    session_mock: AsyncMock, bot_mock: MagicMock
) -> None:
    bot_mock.send_message.side_effect = [_msg(1001), _msg(1002)]
    svc = MainMessageService(session_mock, bot_mock)

    await svc.install_main(42, content_text="x", content_kb=None)

    anchor_kwargs = bot_mock.send_message.await_args_list[0].kwargs
    markup = anchor_kwargs["reply_markup"]
    assert isinstance(markup, InlineKeyboardMarkup)
    assert len(markup.inline_keyboard) == 1
    assert len(markup.inline_keyboard[0]) == 3


# ---------- update_anchor_tab ----------


async def test_update_anchor_tab_calls_edit_reply_markup(
    session_mock: AsyncMock, bot_mock: MagicMock
) -> None:
    session_mock.get_anchor_msg_id = AsyncMock(return_value=1001)
    svc = MainMessageService(session_mock, bot_mock)

    await svc.update_anchor_tab(42, active_tab="potential")

    bot_mock.edit_message_reply_markup.assert_awaited_once()
    kwargs = bot_mock.edit_message_reply_markup.await_args.kwargs
    assert kwargs["chat_id"] == 42
    assert kwargs["message_id"] == 1001
    markup = kwargs["reply_markup"]
    assert isinstance(markup, InlineKeyboardMarkup)
    assert len(markup.inline_keyboard) == 1
    assert len(markup.inline_keyboard[0]) == 3


async def test_update_anchor_tab_persists_active_tab(
    session_mock: AsyncMock, bot_mock: MagicMock
) -> None:
    session_mock.get_anchor_msg_id = AsyncMock(return_value=1001)
    svc = MainMessageService(session_mock, bot_mock)

    await svc.update_anchor_tab(42, active_tab="potential")

    session_mock.save_active_tab.assert_awaited_once_with(42, "potential")


async def test_update_anchor_tab_swallows_not_modified_and_persists_tab(
    session_mock: AsyncMock, bot_mock: MagicMock
) -> None:
    session_mock.get_anchor_msg_id = AsyncMock(return_value=1001)
    bot_mock.edit_message_reply_markup.side_effect = TelegramBadRequest(
        method=MagicMock(),
        message="Bad Request: message is not modified",
    )
    svc = MainMessageService(session_mock, bot_mock)

    await svc.update_anchor_tab(42, active_tab="obzvon")
    # idempotent re-tap — active_tab still persisted
    session_mock.save_active_tab.assert_awaited_once_with(42, "obzvon")


async def test_update_anchor_tab_other_bad_request_does_not_persist_tab(
    session_mock: AsyncMock, bot_mock: MagicMock
) -> None:
    session_mock.get_anchor_msg_id = AsyncMock(return_value=1001)
    bot_mock.edit_message_reply_markup.side_effect = TelegramBadRequest(
        method=MagicMock(),
        message="BUTTON_DATA_INVALID",
    )
    svc = MainMessageService(session_mock, bot_mock)

    await svc.update_anchor_tab(42, active_tab="potential")
    session_mock.save_active_tab.assert_not_awaited()


async def test_update_anchor_tab_not_found_does_not_persist_tab(
    session_mock: AsyncMock, bot_mock: MagicMock
) -> None:
    session_mock.get_anchor_msg_id = AsyncMock(return_value=1001)
    bot_mock.edit_message_reply_markup.side_effect = TelegramNotFound(
        method=MagicMock(),
        message="not found",
    )
    svc = MainMessageService(session_mock, bot_mock)

    await svc.update_anchor_tab(42, active_tab="potential")
    session_mock.save_active_tab.assert_not_awaited()


async def test_update_anchor_tab_propagates_forbidden_error(
    session_mock: AsyncMock, bot_mock: MagicMock
) -> None:
    """PM-S5c-5: TelegramForbiddenError MUST propagate (not be swallowed)."""
    session_mock.get_anchor_msg_id = AsyncMock(return_value=1001)
    bot_mock.edit_message_reply_markup.side_effect = TelegramForbiddenError(
        method=MagicMock(),
        message="bot was blocked by the user",
    )
    svc = MainMessageService(session_mock, bot_mock)

    with pytest.raises(TelegramForbiddenError):
        await svc.update_anchor_tab(42, active_tab="potential")


async def test_update_anchor_tab_no_anchor_id_logs_and_returns(
    session_mock: AsyncMock, bot_mock: MagicMock
) -> None:
    session_mock.get_anchor_msg_id = AsyncMock(return_value=None)
    svc = MainMessageService(session_mock, bot_mock)

    await svc.update_anchor_tab(42, active_tab="potential")

    bot_mock.edit_message_reply_markup.assert_not_awaited()
    session_mock.save_active_tab.assert_not_awaited()


# ---------- render_main ----------


async def test_render_main_when_tab_unchanged_only_edits_main(
    session_mock: AsyncMock, bot_mock: MagicMock
) -> None:
    session_mock.get_active_tab = AsyncMock(return_value="obzvon")
    svc = MainMessageService(session_mock, bot_mock)

    await svc.render_main(
        42,
        active_tab="obzvon",
        main_msg_id=4242,
        content_text="x",
        content_kb=None,
    )

    bot_mock.edit_message_text.assert_awaited_once()
    bot_mock.edit_message_reply_markup.assert_not_awaited()
    session_mock.save_active_tab.assert_not_awaited()


async def test_render_main_on_tab_flip_also_updates_anchor(
    session_mock: AsyncMock, bot_mock: MagicMock
) -> None:
    session_mock.get_active_tab = AsyncMock(return_value="obzvon")
    session_mock.get_anchor_msg_id = AsyncMock(return_value=1001)
    svc = MainMessageService(session_mock, bot_mock)

    await svc.render_main(
        42,
        active_tab="potential",
        main_msg_id=4242,
        content_text="x",
        content_kb=None,
    )

    bot_mock.edit_message_text.assert_awaited_once()
    bot_mock.edit_message_reply_markup.assert_awaited_once()
    session_mock.save_active_tab.assert_awaited_with(42, "potential")


async def test_render_main_network_error_does_not_flip_anchor_or_persist_tab(
    session_mock: AsyncMock, bot_mock: MagicMock
) -> None:
    """Transient network error during the main edit must NOT flip the anchor
    nor persist active_tab — Redis must mirror what the trainee actually sees."""
    from aiogram.exceptions import TelegramNetworkError

    session_mock.get_active_tab = AsyncMock(return_value="obzvon")
    session_mock.get_anchor_msg_id = AsyncMock(return_value=1001)
    bot_mock.edit_message_text.side_effect = TelegramNetworkError(
        method=MagicMock(),
        message="timeout",
    )
    svc = MainMessageService(session_mock, bot_mock)

    await svc.render_main(
        42,
        active_tab="potential",
        main_msg_id=4242,
        content_text="x",
        content_kb=None,
    )

    bot_mock.edit_message_reply_markup.assert_not_awaited()
    session_mock.save_active_tab.assert_not_awaited()


# ---------- set_anchor_block (S48) ----------


async def test_set_anchor_block_delegates_to_update(
    session_mock: AsyncMock,
    bot_mock: AsyncMock,
) -> None:
    session_mock.get_active_tab.return_value = "potential"
    session_mock.get_anchor_msg_id.return_value = 555
    svc = MainMessageService(session_mock, bot_mock)

    await svc.set_anchor_block(42, blocked_tabs=frozenset({"obzvon"}))

    bot_mock.edit_message_reply_markup.assert_awaited_once()


async def test_set_anchor_block_skips_when_no_active_tab(
    session_mock: AsyncMock,
    bot_mock: AsyncMock,
) -> None:
    session_mock.get_active_tab.return_value = None
    svc = MainMessageService(session_mock, bot_mock)

    await svc.set_anchor_block(42, blocked_tabs=frozenset({"obzvon"}))

    bot_mock.edit_message_reply_markup.assert_not_awaited()


async def test_set_anchor_block_clear_blocked(
    session_mock: AsyncMock,
    bot_mock: AsyncMock,
) -> None:
    session_mock.get_active_tab.return_value = "potential"
    session_mock.get_anchor_msg_id.return_value = 555
    svc = MainMessageService(session_mock, bot_mock)

    await svc.set_anchor_block(42, blocked_tabs=frozenset())

    bot_mock.edit_message_reply_markup.assert_awaited_once()


# ---------- sync_obzvon_anchor (Bug #1) ----------


async def test_sync_obzvon_anchor_card_open_blocks_red(
    session_mock: AsyncMock, bot_mock: MagicMock
) -> None:
    from unittest.mock import AsyncMock as AM
    from unittest.mock import patch

    session_mock.get_active_tab = AM(return_value="obzvon")
    session_mock.get_current_contact_id = AM(return_value=42)
    session_mock.get_adding_contact = AM(return_value=False)
    svc = MainMessageService(session_mock, bot_mock)

    with patch.object(MainMessageService, "set_anchor_block", AM()) as block:
        await svc.sync_obzvon_anchor(99)

    block.assert_awaited_once_with(99, blocked_tabs=frozenset({"potential", "qa"}))


async def test_sync_obzvon_anchor_adding_contact_blocks_red(
    session_mock: AsyncMock, bot_mock: MagicMock
) -> None:
    from unittest.mock import AsyncMock as AM
    from unittest.mock import patch

    session_mock.get_active_tab = AM(return_value="obzvon")
    session_mock.get_current_contact_id = AM(return_value=None)
    session_mock.get_adding_contact = AM(return_value=True)
    svc = MainMessageService(session_mock, bot_mock)

    with patch.object(MainMessageService, "set_anchor_block", AM()) as block:
        await svc.sync_obzvon_anchor(99)

    block.assert_awaited_once_with(99, blocked_tabs=frozenset({"potential", "qa"}))


async def test_sync_obzvon_anchor_both_clear_goes_blue(
    session_mock: AsyncMock, bot_mock: MagicMock
) -> None:
    from unittest.mock import AsyncMock as AM
    from unittest.mock import patch

    session_mock.get_active_tab = AM(return_value="obzvon")
    session_mock.get_current_contact_id = AM(return_value=None)
    session_mock.get_adding_contact = AM(return_value=False)
    svc = MainMessageService(session_mock, bot_mock)

    with patch.object(MainMessageService, "set_anchor_block", AM()) as block:
        await svc.sync_obzvon_anchor(99)

    block.assert_awaited_once_with(99, blocked_tabs=frozenset())


async def test_sync_obzvon_anchor_off_tab_is_noop(
    session_mock: AsyncMock, bot_mock: MagicMock
) -> None:
    from unittest.mock import AsyncMock as AM
    from unittest.mock import patch

    session_mock.get_active_tab = AM(return_value="potential")
    svc = MainMessageService(session_mock, bot_mock)

    with patch.object(MainMessageService, "set_anchor_block", AM()) as block:
        await svc.sync_obzvon_anchor(99)

    block.assert_not_awaited()


async def test_render_main_passes_blocked_tabs_to_anchor_on_flip(
    session_mock: AsyncMock, bot_mock: MagicMock
) -> None:
    from unittest.mock import AsyncMock as AM
    from unittest.mock import patch

    session_mock.get_active_tab = AM(return_value="obzvon")
    svc = MainMessageService(session_mock, bot_mock)

    with patch.object(MainMessageService, "update_anchor_tab", AM()) as upd:
        await svc.render_main(
            99,
            active_tab="potential",
            main_msg_id=4242,
            content_text="x",
            content_kb=None,
            blocked_tabs=frozenset({"obzvon"}),
        )

    upd.assert_awaited_once_with(
        99, active_tab="potential", blocked_tabs=frozenset({"obzvon"})
    )


# ---------- obzvon_blocked_tabs predicate (Bug #1 single source of truth) ----------


async def test_obzvon_blocked_tabs_card_open_is_red(
    session_mock: AsyncMock, bot_mock: MagicMock
) -> None:
    from unittest.mock import AsyncMock as AM

    session_mock.get_current_contact_id = AM(return_value=42)
    session_mock.get_adding_contact = AM(return_value=False)
    svc = MainMessageService(session_mock, bot_mock)

    assert await svc.obzvon_blocked_tabs(99) == frozenset({"potential", "qa"})


async def test_obzvon_blocked_tabs_adding_is_red(
    session_mock: AsyncMock, bot_mock: MagicMock
) -> None:
    from unittest.mock import AsyncMock as AM

    session_mock.get_current_contact_id = AM(return_value=None)
    session_mock.get_adding_contact = AM(return_value=True)
    svc = MainMessageService(session_mock, bot_mock)

    assert await svc.obzvon_blocked_tabs(99) == frozenset({"potential", "qa"})


async def test_obzvon_blocked_tabs_both_clear_is_blue(
    session_mock: AsyncMock, bot_mock: MagicMock
) -> None:
    from unittest.mock import AsyncMock as AM

    session_mock.get_current_contact_id = AM(return_value=None)
    session_mock.get_adding_contact = AM(return_value=False)
    svc = MainMessageService(session_mock, bot_mock)

    assert await svc.obzvon_blocked_tabs(99) == frozenset()
