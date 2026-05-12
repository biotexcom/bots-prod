"""§11 calendar tests: extra_rows preservation and fire-and-forget navigation."""

from __future__ import annotations

import asyncio
from datetime import datetime
from unittest.mock import AsyncMock, MagicMock

import pytest
from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup

from libs.telegram.calendar import StyledCalendar, drain_pending_calendar_edits


class TestExtraRows:
    async def test_start_calendar_appends_extra_rows(self) -> None:
        cal = StyledCalendar(lang="ru")
        cancel_row = [InlineKeyboardButton(text="❌ Отмена", callback_data="cancel")]
        kb = await cal.start_calendar(year=2026, month=5, extra_rows=[cancel_row])
        last_row = kb.inline_keyboard[-1]
        assert len(last_row) == 1
        assert last_row[0].text == "❌ Отмена"
        assert last_row[0].callback_data == "cancel"

    async def test_start_calendar_without_extra_rows(self) -> None:
        cal = StyledCalendar(lang="ru")
        kb = await cal.start_calendar(year=2026, month=5)
        last_row = kb.inline_keyboard[-1]
        assert all(btn.text != "❌ Отмена" for btn in last_row)

    async def test_extra_rows_multiple(self) -> None:
        cal = StyledCalendar(lang="ru")
        row1 = [InlineKeyboardButton(text="A", callback_data="a")]
        row2 = [InlineKeyboardButton(text="B", callback_data="b")]
        kb = await cal.start_calendar(year=2026, month=5, extra_rows=[row1, row2])
        assert kb.inline_keyboard[-2][0].text == "A"
        assert kb.inline_keyboard[-1][0].text == "B"


class TestCalendarFireAndForget:
    async def test_update_calendar_does_not_block_on_edit(self) -> None:
        """§11.2: navigation edit is fire-and-forget, handler does not block."""
        cal = StyledCalendar(lang="ru")
        edit_called = asyncio.Event()

        async def slow_edit(**kwargs: object) -> None:
            edit_called.set()
            await asyncio.sleep(10)

        mock_msg = MagicMock()
        mock_msg.reply_markup = await cal.start_calendar(year=2026, month=5)
        mock_msg.edit_reply_markup = slow_edit
        mock_msg.message_thread_id = None

        query = MagicMock()
        query.message = mock_msg

        await asyncio.wait_for(
            cal._update_calendar(query, datetime(2026, 6, 1)),
            timeout=1.0,
        )
        await asyncio.sleep(0)
        assert edit_called.is_set()


class TestUpdateCalendarPreservesRows:
    async def test_navigation_preserves_cancel_row(self) -> None:
        cal = StyledCalendar(lang="ru")
        cancel_row = [InlineKeyboardButton(text="❌ Отмена", callback_data="cancel")]
        initial_kb = await cal.start_calendar(year=2026, month=5, extra_rows=[cancel_row])

        mock_msg = MagicMock()
        mock_msg.reply_markup = initial_kb
        mock_msg.message_thread_id = None
        mock_msg.edit_reply_markup = AsyncMock()

        query = MagicMock()
        query.message = mock_msg

        await cal._update_calendar(query, datetime(2026, 6, 1))
        await drain_pending_calendar_edits()
        call_args = mock_msg.edit_reply_markup.call_args
        new_kb = call_args.kwargs["reply_markup"]
        last_row = new_kb.inline_keyboard[-1]
        assert last_row[0].text == "❌ Отмена"
