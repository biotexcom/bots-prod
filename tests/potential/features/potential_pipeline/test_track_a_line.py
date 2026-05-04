"""Phase S14 §7.6 — Track A track-line in Y-format.

Snapshot all Track A states bilingual (RU + UZ). The blockquote
`<blockquote expandable>{full_*}</blockquote>` is NOT part of this
output — it's appended by the main-card body builder via
`format_full_text_block`.
"""

from __future__ import annotations

from collections.abc import Iterator
from datetime import date

import pytest

from libs.i18n import _lang_var
from potential.features.potential_pipeline.render.track_a_line import (
    build_track_a_line,
)
from potential.models.enums import ReasonCode, TrackStateKind
from potential.models.track_state import PeriodTrackState


@pytest.fixture
def ru_lang() -> Iterator[None]:
    token = _lang_var.set("ru")
    try:
        yield
    finally:
        _lang_var.reset(token)


@pytest.fixture
def uz_lang() -> Iterator[None]:
    token = _lang_var.set("uz")
    try:
        yield
    finally:
        _lang_var.reset(token)


# ─────────────────────────────────────────────────────────────────────────
# EMPTY → "" (rendered nothing)
# ─────────────────────────────────────────────────────────────────────────


def test_empty_returns_empty_string_ru(ru_lang: None) -> None:
    _ = ru_lang
    assert build_track_a_line(PeriodTrackState()) == ""


def test_empty_returns_empty_string_uz(uz_lang: None) -> None:
    _ = uz_lang
    assert build_track_a_line(PeriodTrackState()) == ""


# ─────────────────────────────────────────────────────────────────────────
# WAITING_PERIOD — same icon for in-time & overdue (manager compares date)
# ─────────────────────────────────────────────────────────────────────────


def test_waiting_in_time_ru(ru_lang: None) -> None:
    _ = ru_lang
    state = PeriodTrackState(
        kind=TrackStateKind.WAITING_PERIOD,
        expected=date(2026, 5, 12),
    )
    assert build_track_a_line(state) == "🌙 <b>Месячные</b> 12 мая"


def test_waiting_overdue_same_format_ru(ru_lang: None) -> None:
    _ = ru_lang
    state = PeriodTrackState(
        kind=TrackStateKind.WAITING_PERIOD,
        expected=date(2026, 5, 1),
        overdue_days=4,
    )
    assert build_track_a_line(state) == "🌙 <b>Месячные</b> 1 мая"


def test_waiting_uz(uz_lang: None) -> None:
    _ = uz_lang
    state = PeriodTrackState(
        kind=TrackStateKind.WAITING_PERIOD,
        expected=date(2026, 5, 12),
    )
    out = build_track_a_line(state)
    assert "<b>Oylik</b>" in out
    assert "12 may" in out


# ─────────────────────────────────────────────────────────────────────────
# COKE_ACTIVE — date is the cycle's expected end day (start + 20)
# ─────────────────────────────────────────────────────────────────────────


def test_coke_active_renders_end_date_ru(ru_lang: None) -> None:
    _ = ru_lang
    state = PeriodTrackState(
        kind=TrackStateKind.COKE_ACTIVE,
        coke_start=date(2026, 5, 5),
        coke_day=7,
    )
    # End day = 5 May + 20 days = 25 May.
    assert build_track_a_line(state) == "💊 <b>Коки</b> 25 мая"


def test_coke_active_uz(uz_lang: None) -> None:
    _ = uz_lang
    state = PeriodTrackState(
        kind=TrackStateKind.COKE_ACTIVE,
        coke_start=date(2026, 5, 5),
        coke_day=7,
    )
    out = build_track_a_line(state)
    assert "<b>Koki</b>" in out


# ─────────────────────────────────────────────────────────────────────────
# CLOSED_SUCCESS — coke finished
# ─────────────────────────────────────────────────────────────────────────


def test_closed_success_ru(ru_lang: None) -> None:
    _ = ru_lang
    state = PeriodTrackState(
        kind=TrackStateKind.CLOSED_SUCCESS,
        coke_start=date(2026, 4, 25),
        closed_at=date(2026, 5, 25),
        coke_total_days=21,
        closed_reason_code=ReasonCode.COKE_COURSE_FINISHED.value,
    )
    assert build_track_a_line(state) == "✅ <b>Коки</b> 25 мая"


# ─────────────────────────────────────────────────────────────────────────
# CLOSED_NEGATIVE — stopped coke / cancelled period
# ─────────────────────────────────────────────────────────────────────────


def test_closed_stopped_coke_ru_shows_short(ru_lang: None) -> None:
    _ = ru_lang
    state = PeriodTrackState(
        kind=TrackStateKind.CLOSED_NEGATIVE,
        coke_start=date(2026, 4, 25),
        closed_at=date(2026, 5, 5),
        coke_total_days=11,
        closed_reason_code=ReasonCode.STOPPED_COKE.value,
        closed_reason_ru="побочки",
        closed_reason_uz="yon ta'sir",
    )
    assert build_track_a_line(state) == "❌ <b>Коки</b> 5 мая\n«побочки»"


def test_closed_period_cancelled_ru_shows_short(ru_lang: None) -> None:
    _ = ru_lang
    state = PeriodTrackState(
        kind=TrackStateKind.CLOSED_NEGATIVE,
        expected=date(2026, 4, 15),
        closed_at=date(2026, 4, 18),
        closed_reason_code=ReasonCode.PERIOD_CANCELLED.value,
        closed_reason_ru="передумала",
        closed_reason_uz="fikrini o'zgartirdi",
    )
    assert build_track_a_line(state) == "❌ <b>Месячные</b> 18 апреля\n«передумала»"


def test_closed_stopped_coke_uz_shows_short(uz_lang: None) -> None:
    _ = uz_lang
    state = PeriodTrackState(
        kind=TrackStateKind.CLOSED_NEGATIVE,
        coke_start=date(2026, 4, 25),
        closed_at=date(2026, 5, 5),
        coke_total_days=11,
        closed_reason_code=ReasonCode.STOPPED_COKE.value,
        closed_reason_ru="побочки",
        closed_reason_uz="yon tasiri",  # apostrophe-free to keep assertion simple
    )
    line = build_track_a_line(state)
    assert "❌ <b>Koki</b>" in line
    assert "«yon tasiri»" in line


# ─────────────────────────────────────────────────────────────────────────
# Defensive: closed_negative with unknown reason_code
# ─────────────────────────────────────────────────────────────────────────


def test_closed_negative_unknown_code_returns_empty(ru_lang: None) -> None:
    _ = ru_lang
    state = PeriodTrackState(
        kind=TrackStateKind.CLOSED_NEGATIVE,
        closed_at=date(2026, 5, 5),
        closed_reason_code="unknown",
    )
    assert build_track_a_line(state) == ""


# ─────────────────────────────────────────────────────────────────────────
# HTML-escape on user-supplied short
# ─────────────────────────────────────────────────────────────────────────


def test_short_escapes_html_metachars(ru_lang: None) -> None:
    _ = ru_lang
    state = PeriodTrackState(
        kind=TrackStateKind.CLOSED_NEGATIVE,
        coke_start=date(2026, 4, 25),
        closed_at=date(2026, 5, 5),
        coke_total_days=11,
        closed_reason_code=ReasonCode.STOPPED_COKE.value,
        closed_reason_ru="<script>",
        closed_reason_uz="<script>",
    )
    line = build_track_a_line(state)
    assert "<script>" not in line
    assert "&lt;script&gt;" in line
