"""Custom calendar renderer with colored buttons.

Replaces aiogram-calendar entirely. Own CalendarCallback + CalendarAct
with wire-compatible prefix ``simple_calendar``. Prefix is retained for
wire compatibility — existing FSM data in Redis and in-flight
callback_data strings reference it. Do NOT rename.
"""

from __future__ import annotations

import asyncio
import calendar
import contextlib
from datetime import date, datetime, timedelta
from enum import Enum

import structlog
from aiogram.exceptions import TelegramBadRequest, TelegramNotFound
from aiogram.filters.callback_data import CallbackData
from aiogram.types import (
    CallbackQuery,
    InlineKeyboardButton,
    InlineKeyboardMarkup,
)

from libs.common.timezone import business_today
from libs.telegram.colored_button import ButtonStyle, styled_button

logger = structlog.get_logger(__name__)


class CalendarAct(str, Enum):  # noqa: UP042
    ignore = "IGNORE"
    prev_y = "PREV-YEAR"
    next_y = "NEXT-YEAR"
    prev_m = "PREV-MONTH"
    next_m = "NEXT-MONTH"
    day = "DAY"


class CalendarCallback(CallbackData, prefix="simple_calendar"):
    act: CalendarAct
    year: int | None = None
    month: int | None = None
    day: int | None = None


_WEEKDAYS: dict[str, list[str]] = {
    "ru": ["Пн", "Вт", "Ср", "Чт", "Пт", "Сб", "Вс"],
    "uz": ["Du", "Se", "Cho", "Pa", "Ju", "Sha", "Ya"],
}

_MONTHS: dict[str, list[str]] = {
    "ru": [
        "января",
        "февраля",
        "марта",
        "апреля",
        "мая",
        "июня",
        "июля",
        "августа",
        "сентября",
        "октября",
        "ноября",
        "декабря",
    ],
    "uz": [
        "yanvar",
        "fevral",
        "mart",
        "aprel",
        "may",
        "iyun",
        "iyul",
        "avgust",
        "sentyabr",
        "oktyabr",
        "noyabr",
        "dekabr",
    ],
}

_IGNORE_CB = CalendarCallback(act=CalendarAct.ignore).pack()

_pending_calendar_edits: set[asyncio.Task[None]] = set()


def _on_calendar_edit_done(task: asyncio.Task[None]) -> None:
    _pending_calendar_edits.discard(task)
    if not task.cancelled() and task.exception() is not None:
        logger.warning(
            "calendar_nav_edit_failed",
            task_name=task.get_name(),
            error=repr(task.exception()),
        )


async def drain_pending_calendar_edits() -> None:
    if _pending_calendar_edits:
        await asyncio.gather(*_pending_calendar_edits, return_exceptions=True)


def _highlight(text: str | int) -> str:
    return f"[{text}]"


class StyledCalendar:
    __slots__ = ("_lang", "_today")

    def __init__(self, lang: str, today: date | None = None) -> None:
        self._lang = lang
        # `today` drives default month + today-highlight. Defaults to the
        # business timezone via libs (business_today = Asia/Tashkent); callers
        # may override for another timezone. No naive process clock is used.
        # See .claude/rules/timezone.md.
        self._today = today

    async def start_calendar(
        self,
        year: int | None = None,
        month: int | None = None,
        extra_rows: list[list[InlineKeyboardButton]] | None = None,
    ) -> InlineKeyboardMarkup:
        now = self._today if self._today is not None else business_today()
        if year is None:
            year = now.year
        if month is None:
            month = now.month

        is_current = now.year == year and now.month == month
        weekdays = _WEEKDAYS.get(self._lang, _WEEKDAYS["ru"])
        months = _MONTHS.get(self._lang, _MONTHS["ru"])

        kb: list[list[InlineKeyboardButton]] = []

        year_text = _highlight(year) if year == now.year else str(year)
        kb.append(
            [
                styled_button(
                    "◀◀",
                    CalendarCallback(
                        act=CalendarAct.prev_y,
                        year=year,
                        month=month,
                        day=1,
                    ).pack(),
                    style="primary",
                ),
                styled_button(year_text, _IGNORE_CB, style="success"),
                styled_button(
                    "▶▶",
                    CalendarCallback(
                        act=CalendarAct.next_y,
                        year=year,
                        month=month,
                        day=1,
                    ).pack(),
                    style="primary",
                ),
            ]
        )

        month_name = months[month - 1]
        month_text = _highlight(month_name) if is_current else month_name
        kb.append(
            [
                styled_button(
                    "◀",
                    CalendarCallback(
                        act=CalendarAct.prev_m,
                        year=year,
                        month=month,
                        day=1,
                    ).pack(),
                    style="primary",
                ),
                styled_button(month_text, _IGNORE_CB, style="success"),
                styled_button(
                    "▶",
                    CalendarCallback(
                        act=CalendarAct.next_m,
                        year=year,
                        month=month,
                        day=1,
                    ).pack(),
                    style="primary",
                ),
            ]
        )

        today_wd = now.weekday() if is_current else -1
        wd_row: list[InlineKeyboardButton] = []
        for i, wd in enumerate(weekdays):
            if i == today_wd:
                wd_row.append(
                    styled_button(wd, _IGNORE_CB, style="success"),
                )
            else:
                wd_row.append(
                    InlineKeyboardButton(text=wd, callback_data=_IGNORE_CB),
                )
        kb.append(wd_row)

        for week in calendar.monthcalendar(year, month):
            row: list[InlineKeyboardButton] = []
            for day_num in week:
                if day_num == 0:
                    row.append(
                        InlineKeyboardButton(text=" ", callback_data=_IGNORE_CB),
                    )
                    continue
                is_today = is_current and day_num == now.day
                day_text = _highlight(day_num) if is_today else str(day_num)
                style: ButtonStyle = "success" if is_today else "primary"
                row.append(
                    styled_button(
                        day_text,
                        CalendarCallback(
                            act=CalendarAct.day,
                            year=year,
                            month=month,
                            day=day_num,
                        ).pack(),
                        style=style,
                    ),
                )
            kb.append(row)

        if extra_rows:
            kb.extend(extra_rows)

        return InlineKeyboardMarkup(inline_keyboard=kb)

    async def _update_calendar(
        self,
        query: CallbackQuery,
        with_date: datetime,
    ) -> None:
        assert query.message is not None
        old_kb = getattr(query.message, "reply_markup", None)
        extra_rows: list[list[InlineKeyboardButton]] | None = None
        if old_kb and old_kb.inline_keyboard:
            trailing: list[list[InlineKeyboardButton]] = []
            for row in reversed(old_kb.inline_keyboard):
                is_calendar_row = any(
                    btn.callback_data
                    and btn.callback_data.startswith("simple_calendar:")
                    for btn in row
                    if btn.callback_data
                )
                if is_calendar_row:
                    break
                trailing.append(row)
            if trailing:
                extra_rows = list(reversed(trailing))
        new_kb = await self.start_calendar(
            with_date.year,
            with_date.month,
            extra_rows=extra_rows,
        )

        async def _do_edit() -> None:
            with contextlib.suppress(TelegramBadRequest, TelegramNotFound):
                await query.message.edit_reply_markup(reply_markup=new_kb)  # type: ignore[union-attr]

        task = asyncio.create_task(_do_edit(), name="calendar-nav-edit")
        _pending_calendar_edits.add(task)
        task.add_done_callback(_on_calendar_edit_done)

    async def process_selection(
        self,
        query: CallbackQuery,
        data: CalendarCallback,
    ) -> tuple[bool, datetime | None]:
        if data.act == CalendarAct.ignore:
            await query.answer(cache_time=60)
            return False, None

        assert data.year is not None
        assert data.month is not None

        if data.act == CalendarAct.day:
            assert data.day is not None
            assert query.message is not None
            chosen = datetime(data.year, data.month, data.day)
            try:
                await query.message.delete_reply_markup()  # type: ignore[union-attr]
            except (TelegramBadRequest, TelegramNotFound) as e:
                logger.debug(
                    "calendar_day_delete_markup_failed",
                    error=type(e).__name__,
                )
            return True, chosen

        first_of_month = datetime(data.year, data.month, 1)

        if data.act == CalendarAct.prev_y:
            await self._update_calendar(
                query,
                datetime(data.year - 1, data.month, 1),
            )
        elif data.act == CalendarAct.next_y:
            await self._update_calendar(
                query,
                datetime(data.year + 1, data.month, 1),
            )
        elif data.act == CalendarAct.prev_m:
            await self._update_calendar(query, first_of_month - timedelta(days=1))
        elif data.act == CalendarAct.next_m:
            await self._update_calendar(query, first_of_month + timedelta(days=31))

        return False, None
