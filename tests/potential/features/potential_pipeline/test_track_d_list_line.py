"""Phase S16b — Track D list-mode line with relative dates."""

from __future__ import annotations

from collections.abc import Iterator
from datetime import date

import pytest

from libs.i18n import _lang_var
from potential.features.potential_pipeline.render.track_d_list_line import (
    build_track_d_list_line,
)
from potential.models.track_state import DifTrackState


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


def test_empty_returns_empty_string(ru_lang: None) -> None:
    _ = ru_lang
    assert build_track_d_list_line(DifTrackState(), date(2026, 5, 6)) == ""


def test_dif_rescheduled_future_ru(ru_lang: None) -> None:
    _ = ru_lang
    state = DifTrackState(dif_phase="rescheduled", dif_date=date(2026, 5, 20))
    line = build_track_d_list_line(state, date(2026, 5, 6))
    assert "💉" in line
    assert "14" in line


def test_dif_injected_ru(ru_lang: None) -> None:
    _ = ru_lang
    state = DifTrackState(dif_phase="injected", dif_date=date(2026, 5, 5))
    line = build_track_d_list_line(state, date(2026, 5, 6))
    assert "✅" in line
    assert "ДИФ" in line


def test_dif_skipped_ru(ru_lang: None) -> None:
    _ = ru_lang
    state = DifTrackState(
        dif_phase="skipped",
        dif_date=date(2026, 5, 5),
        dif_short_ru="передумала",
        dif_short_uz="fikrdan qaytdi",
    )
    line = build_track_d_list_line(state, date(2026, 5, 6))
    assert "❌" in line
    assert "ДИФ" in line


def test_flight_rescheduled_future_ru(ru_lang: None) -> None:
    _ = ru_lang
    state = DifTrackState(
        flight_phase="rescheduled",
        flight_date=date(2026, 5, 25),
    )
    line = build_track_d_list_line(state, date(2026, 5, 6))
    assert "✈️" in line


def test_flight_not_flown_ru(ru_lang: None) -> None:
    _ = ru_lang
    state = DifTrackState(
        flight_phase="not_flown",
        flight_date=date(2026, 5, 5),
        flight_short_ru="проблемы",
        flight_short_uz="muammo",
    )
    line = build_track_d_list_line(state, date(2026, 5, 6))
    assert "❌" in line


def test_both_dif_and_flight_returns_flight_line_ru(ru_lang: None) -> None:
    """When both sub-tracks exist, list view shows the most recent (flight)."""
    _ = ru_lang
    state = DifTrackState(
        dif_phase="injected",
        dif_date=date(2026, 5, 10),
        flight_phase="rescheduled",
        flight_date=date(2026, 5, 25),
    )
    line = build_track_d_list_line(state, date(2026, 5, 12))
    assert "✈️" in line


def test_uz_language(uz_lang: None) -> None:
    _ = uz_lang
    state = DifTrackState(dif_phase="rescheduled", dif_date=date(2026, 5, 15))
    line = build_track_d_list_line(state, date(2026, 5, 6))
    assert "💉" in line
    assert line
