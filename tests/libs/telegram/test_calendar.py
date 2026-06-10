"""StyledCalendar — colored calendar for date-picker flows."""

from __future__ import annotations

import calendar as cal_mod

from aiogram.types import InlineKeyboardButton

from libs.common.timezone import business_today
from libs.telegram.calendar import CalendarCallback

_WEEKDAYS_RU = ["Пн", "Вт", "Ср", "Чт", "Пт", "Сб", "Вс"]
_WEEKDAYS_UZ = ["Du", "Se", "Cho", "Pa", "Ju", "Sha", "Ya"]
_MONTHS_RU = [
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
]
_MONTHS_UZ = [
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
]


def _btn_style(btn: InlineKeyboardButton) -> str | None:
    return getattr(btn, "style", None)


def _unpack(btn: InlineKeyboardButton) -> CalendarCallback | None:
    if not btn.callback_data:
        return None
    try:
        return CalendarCallback.unpack(btn.callback_data)
    except (ValueError, KeyError):
        return None


def _unpack_strict(btn: InlineKeyboardButton) -> CalendarCallback:
    cb = _unpack(btn)
    assert cb is not None
    return cb


class TestStartCalendarStructure:
    """Row structure: [year_row, month_row, weekday_row, ...day_rows]."""

    async def test_first_row_is_year_with_arrows(self) -> None:
        from libs.telegram.calendar import StyledCalendar

        cal = StyledCalendar(lang="ru")
        markup = await cal.start_calendar(2025, 1)
        year_row = markup.inline_keyboard[0]
        assert len(year_row) == 3
        assert year_row[0].text == "◀◀"
        assert "2025" in year_row[1].text
        assert year_row[2].text == "▶▶"

    async def test_second_row_is_month_with_arrows(self) -> None:
        from libs.telegram.calendar import StyledCalendar

        cal = StyledCalendar(lang="ru")
        markup = await cal.start_calendar(2025, 1)
        month_row = markup.inline_keyboard[1]
        assert len(month_row) == 3
        assert month_row[0].text == "◀"
        assert month_row[2].text == "▶"

    async def test_third_row_is_weekday_headers(self) -> None:
        from libs.telegram.calendar import StyledCalendar

        cal = StyledCalendar(lang="ru")
        markup = await cal.start_calendar(2025, 1)  # non-current month
        wd_row = markup.inline_keyboard[2]
        assert len(wd_row) == 7
        texts = [btn.text for btn in wd_row]
        assert texts == _WEEKDAYS_RU

    async def test_day_rows_match_calendar_module(self) -> None:
        from libs.telegram.calendar import StyledCalendar

        cal = StyledCalendar(lang="ru")
        markup = await cal.start_calendar(2026, 5)
        day_rows = markup.inline_keyboard[3:]
        weeks = cal_mod.monthcalendar(2026, 5)
        assert len(day_rows) == len(weeks)
        for row, week in zip(day_rows, weeks, strict=True):
            assert len(row) == 7
            for btn, day_num in zip(row, week, strict=True):
                if day_num == 0:
                    assert btn.text == " "
                else:
                    assert str(day_num) in btn.text

    async def test_no_cancel_today_row(self) -> None:
        from libs.telegram.calendar import StyledCalendar

        cal = StyledCalendar(lang="ru")
        markup = await cal.start_calendar(2026, 5)
        all_texts = [btn.text for row in markup.inline_keyboard for btn in row]
        assert "Cancel" not in all_texts
        assert "Today" not in all_texts


class TestButtonColors:
    """Color rules from S21 design §6."""

    async def test_year_button_is_green(self) -> None:
        from libs.telegram.calendar import StyledCalendar

        cal = StyledCalendar(lang="ru")
        markup = await cal.start_calendar(2026, 5)
        year_btn = markup.inline_keyboard[0][1]
        assert _btn_style(year_btn) == "success"

    async def test_month_button_is_green(self) -> None:
        from libs.telegram.calendar import StyledCalendar

        cal = StyledCalendar(lang="ru")
        markup = await cal.start_calendar(2026, 5)
        month_btn = markup.inline_keyboard[1][1]
        assert _btn_style(month_btn) == "success"

    async def test_today_date_is_green(self) -> None:
        from libs.telegram.calendar import CalendarAct, StyledCalendar

        now = business_today()
        cal = StyledCalendar(lang="ru")
        markup = await cal.start_calendar(now.year, now.month)
        found_green = False
        for row in markup.inline_keyboard[3:]:
            for btn in row:
                cb = _unpack(btn)
                if cb and cb.act == CalendarAct.day and cb.day == now.day:
                    assert _btn_style(btn) == "success"
                    found_green = True
        assert found_green

    async def test_non_today_dates_are_blue(self) -> None:
        from libs.telegram.calendar import CalendarAct, StyledCalendar

        now = business_today()
        cal = StyledCalendar(lang="ru")
        markup = await cal.start_calendar(now.year, now.month)
        for row in markup.inline_keyboard[3:]:
            for btn in row:
                cb = _unpack(btn)
                if cb and cb.act == CalendarAct.day and cb.day != now.day:
                    assert _btn_style(btn) == "primary"

    async def test_no_green_date_on_different_month(self) -> None:
        from libs.telegram.calendar import CalendarAct, StyledCalendar

        now = business_today()
        other_month = (now.month % 12) + 1
        other_year = now.year if other_month > 1 else now.year + 1
        cal = StyledCalendar(lang="ru")
        markup = await cal.start_calendar(other_year, other_month)
        for row in markup.inline_keyboard[3:]:
            for btn in row:
                if _btn_style(btn) == "success":
                    cb = _unpack(btn)
                    assert cb is None or cb.act != CalendarAct.day

    async def test_arrow_buttons_are_blue(self) -> None:
        from libs.telegram.calendar import StyledCalendar

        cal = StyledCalendar(lang="ru")
        markup = await cal.start_calendar(2026, 5)
        arrows = [
            markup.inline_keyboard[0][0],  # ◀◀
            markup.inline_keyboard[0][2],  # ▶▶
            markup.inline_keyboard[1][0],  # ◀
            markup.inline_keyboard[1][2],  # ▶
        ]
        for btn in arrows:
            assert _btn_style(btn) == "primary"

    async def test_today_weekday_is_green(self) -> None:
        from libs.telegram.calendar import StyledCalendar

        now = business_today()
        cal = StyledCalendar(lang="ru")
        markup = await cal.start_calendar(now.year, now.month)
        wd_row = markup.inline_keyboard[2]
        today_wd_idx = now.weekday()  # 0=Mon ... 6=Sun
        assert _btn_style(wd_row[today_wd_idx]) == "success"

    async def test_other_weekdays_have_no_style(self) -> None:
        from libs.telegram.calendar import StyledCalendar

        now = business_today()
        cal = StyledCalendar(lang="ru")
        markup = await cal.start_calendar(now.year, now.month)
        wd_row = markup.inline_keyboard[2]
        for i, btn in enumerate(wd_row):
            if i != now.weekday():
                assert _btn_style(btn) is None

    async def test_no_green_weekday_on_different_month(self) -> None:
        from libs.telegram.calendar import StyledCalendar

        now = business_today()
        other_month = (now.month % 12) + 1
        other_year = now.year if other_month > 1 else now.year + 1
        cal = StyledCalendar(lang="ru")
        markup = await cal.start_calendar(other_year, other_month)
        for btn in markup.inline_keyboard[2]:
            assert _btn_style(btn) is None

    async def test_empty_cells_have_no_style(self) -> None:
        from libs.telegram.calendar import StyledCalendar

        cal = StyledCalendar(lang="ru")
        markup = await cal.start_calendar(2026, 5)
        for row in markup.inline_keyboard[3:]:
            for btn in row:
                if btn.text == " ":
                    assert _btn_style(btn) is None


class TestCallbackData:
    """All buttons must use CalendarCallback with prefix simple_calendar."""

    async def test_day_callback_data_format(self) -> None:
        from libs.telegram.calendar import CalendarAct, StyledCalendar

        cal = StyledCalendar(lang="ru")
        markup = await cal.start_calendar(2026, 5)
        for row in markup.inline_keyboard[3:]:
            for btn in row:
                if btn.text != " ":
                    cb = _unpack(btn)
                    assert cb is not None
                    assert cb.act == CalendarAct.day
                    assert cb.year == 2026
                    assert cb.month == 5

    async def test_nav_callback_data_acts(self) -> None:
        from libs.telegram.calendar import CalendarAct, StyledCalendar

        cal = StyledCalendar(lang="ru")
        markup = await cal.start_calendar(2026, 5)
        assert _unpack_strict(markup.inline_keyboard[0][0]).act == CalendarAct.prev_y
        assert _unpack_strict(markup.inline_keyboard[0][2]).act == CalendarAct.next_y
        assert _unpack_strict(markup.inline_keyboard[1][0]).act == CalendarAct.prev_m
        assert _unpack_strict(markup.inline_keyboard[1][2]).act == CalendarAct.next_m

    async def test_ignore_callback_for_weekdays_and_empty(self) -> None:
        from libs.telegram.calendar import CalendarAct, StyledCalendar

        cal = StyledCalendar(lang="ru")
        markup = await cal.start_calendar(2025, 1)  # non-current month
        for btn in markup.inline_keyboard[2]:
            cb = _unpack(btn)
            assert cb is not None
            assert cb.act == CalendarAct.ignore
        for row in markup.inline_keyboard[3:]:
            for btn in row:
                if btn.text == " ":
                    assert _unpack_strict(btn).act == CalendarAct.ignore

    async def test_wire_format_matches_old_prefix(self) -> None:
        from libs.telegram.calendar import CalendarAct, CalendarCallback

        packed = CalendarCallback(
            act=CalendarAct.day,
            year=2026,
            month=5,
            day=11,
        ).pack()
        assert packed == "simple_calendar:DAY:2026:5:11"


class TestBilingual:
    """Weekday and month names switch via lang parameter."""

    async def test_russian_weekdays(self) -> None:
        from libs.telegram.calendar import StyledCalendar

        cal = StyledCalendar(lang="ru")
        markup = await cal.start_calendar(2025, 1)  # non-current month
        texts = [btn.text for btn in markup.inline_keyboard[2]]
        assert texts == _WEEKDAYS_RU

    async def test_uzbek_weekdays(self) -> None:
        from libs.telegram.calendar import StyledCalendar

        cal = StyledCalendar(lang="uz")
        markup = await cal.start_calendar(2025, 1)  # non-current month
        texts = [btn.text for btn in markup.inline_keyboard[2]]
        assert texts == _WEEKDAYS_UZ

    async def test_russian_month_name(self) -> None:
        from libs.telegram.calendar import StyledCalendar

        cal = StyledCalendar(lang="ru")
        markup = await cal.start_calendar(2025, 5)
        month_btn = markup.inline_keyboard[1][1]
        assert "мая" in month_btn.text

    async def test_uzbek_month_name(self) -> None:
        from libs.telegram.calendar import StyledCalendar

        cal = StyledCalendar(lang="uz")
        markup = await cal.start_calendar(2025, 5)
        month_btn = markup.inline_keyboard[1][1]
        assert "may" in month_btn.text

    async def test_year_highlight_on_current_year(self) -> None:
        from libs.telegram.calendar import StyledCalendar

        now = business_today()
        cal = StyledCalendar(lang="ru")
        markup = await cal.start_calendar(now.year, 1)
        year_btn = markup.inline_keyboard[0][1]
        assert year_btn.text == f"[{now.year}]"

    async def test_year_no_highlight_on_other_year(self) -> None:
        from libs.telegram.calendar import StyledCalendar

        cal = StyledCalendar(lang="ru")
        markup = await cal.start_calendar(2025, 1)
        year_btn = markup.inline_keyboard[0][1]
        assert year_btn.text == "2025"
        assert "[" not in year_btn.text

    async def test_month_highlight_on_current_month(self) -> None:
        from libs.telegram.calendar import StyledCalendar

        now = business_today()
        cal = StyledCalendar(lang="ru")
        markup = await cal.start_calendar(now.year, now.month)
        month_btn = markup.inline_keyboard[1][1]
        expected = f"[{_MONTHS_RU[now.month - 1]}]"
        assert month_btn.text == expected

    async def test_month_no_highlight_on_other_month(self) -> None:
        from libs.telegram.calendar import StyledCalendar

        now = business_today()
        other_month = (now.month % 12) + 1
        other_year = now.year if other_month > 1 else now.year + 1
        cal = StyledCalendar(lang="ru")
        markup = await cal.start_calendar(other_year, other_month)
        month_btn = markup.inline_keyboard[1][1]
        assert month_btn.text == _MONTHS_RU[other_month - 1]
        assert "[" not in month_btn.text
