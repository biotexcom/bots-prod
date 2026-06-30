"""Phase S18a — Track D list-mode line: active DIF/Flight only, absolute dates."""

from __future__ import annotations

from collections.abc import Iterator
from datetime import date

import pytest

from apps.potential.features.potential_pipeline.render.track_d_list_line import (
    build_track_d_list_line,
)
from apps.potential.models.track_state import DifTrackState
from libs.core.i18n import _lang_var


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


def test_empty_returns_none(ru_lang: None) -> None:
    _ = ru_lang
    assert build_track_d_list_line(DifTrackState(), date(2026, 5, 6)) is None


def test_dif_rescheduled_future_ru(ru_lang: None) -> None:
    _ = ru_lang
    state = DifTrackState(dif_phase="rescheduled", dif_date=date(2026, 5, 20))
    result = build_track_d_list_line(state, date(2026, 5, 6))
    assert result is not None
    assert result.text == "💉 20 мая через 14 дн."


def test_dif_injected_returns_none(ru_lang: None) -> None:
    _ = ru_lang
    state = DifTrackState(dif_phase="injected", dif_date=date(2026, 5, 5))
    assert build_track_d_list_line(state, date(2026, 5, 6)) is None


def test_dif_skipped_returns_none(ru_lang: None) -> None:
    _ = ru_lang
    state = DifTrackState(dif_phase="skipped", dif_date=date(2026, 5, 5))
    assert build_track_d_list_line(state, date(2026, 5, 6)) is None


def test_flight_rescheduled_future_ru(ru_lang: None) -> None:
    _ = ru_lang
    state = DifTrackState(
        flight_phase="rescheduled",
        flight_date=date(2026, 5, 25),
    )
    result = build_track_d_list_line(state, date(2026, 5, 6))
    assert result is not None
    assert result.text == "✈️ 25 мая через 19 дн."


def test_flight_not_flown_returns_none(ru_lang: None) -> None:
    _ = ru_lang
    state = DifTrackState(
        flight_phase="not_flown",
        flight_date=date(2026, 5, 5),
    )
    assert build_track_d_list_line(state, date(2026, 5, 6)) is None


def test_both_dif_and_flight_returns_flight_line_ru(ru_lang: None) -> None:
    _ = ru_lang
    state = DifTrackState(
        dif_phase="injected",
        dif_date=date(2026, 5, 10),
        flight_phase="rescheduled",
        flight_date=date(2026, 5, 25),
    )
    result = build_track_d_list_line(state, date(2026, 5, 12))
    assert result is not None
    assert result.text == "✈️ 25 мая через 13 дн."


def test_uz_language(uz_lang: None) -> None:
    _ = uz_lang
    state = DifTrackState(dif_phase="rescheduled", dif_date=date(2026, 5, 15))
    result = build_track_d_list_line(state, date(2026, 5, 6))
    assert result is not None
    assert result.text == "💉 15 may 9 k. keyin"
