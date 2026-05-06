"""Phase S16b — Track D track-line in Y-format."""

from __future__ import annotations

from collections.abc import Iterator
from datetime import date

import pytest

from libs.i18n import _lang_var
from potential.features.potential_pipeline.render.track_d_line import (
    build_track_d_block,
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


# ── EMPTY → None ──


def test_empty_returns_none_ru(ru_lang: None) -> None:
    _ = ru_lang
    assert build_track_d_block(DifTrackState()) is None


def test_empty_returns_none_uz(uz_lang: None) -> None:
    _ = uz_lang
    assert build_track_d_block(DifTrackState()) is None


# ── DIF rescheduled (no LLM) ──


def test_dif_rescheduled_no_llm_ru(ru_lang: None) -> None:
    _ = ru_lang
    state = DifTrackState(dif_phase="rescheduled", dif_date=date(2026, 5, 15))
    block = build_track_d_block(state)
    assert block is not None
    assert "💉" in block
    assert "<b>ДИФ</b>" in block
    assert "15 мая" in block


def test_dif_rescheduled_no_llm_uz(uz_lang: None) -> None:
    _ = uz_lang
    state = DifTrackState(dif_phase="rescheduled", dif_date=date(2026, 5, 15))
    block = build_track_d_block(state)
    assert block is not None
    assert "<b>DIF</b>" in block


# ── DIF rescheduled (with LLM) ──


def test_dif_rescheduled_with_llm_ru(ru_lang: None) -> None:
    _ = ru_lang
    state = DifTrackState(
        dif_phase="rescheduled",
        dif_date=date(2026, 5, 15),
        dif_short_ru="ждём анализы",
        dif_short_uz="tahlillar kutamiz",
        dif_full_ru="врач попросил пересдать",
        dif_full_uz="qayta topshirishni",
    )
    block = build_track_d_block(state)
    assert block is not None
    assert "«ждём анализы»" in block
    assert "<blockquote expandable>" in block
    assert "врач попросил пересдать" in block


# ── DIF injected ──


def test_dif_injected_ru(ru_lang: None) -> None:
    _ = ru_lang
    state = DifTrackState(dif_phase="injected", dif_date=date(2026, 5, 6))
    block = build_track_d_block(state)
    assert block is not None
    assert "✅" in block
    assert "<b>ДИФ</b>" in block
    assert "6 мая" in block
    assert "<blockquote" not in block


# ── DIF skipped ──


def test_dif_skipped_ru(ru_lang: None) -> None:
    _ = ru_lang
    state = DifTrackState(
        dif_phase="skipped",
        dif_date=date(2026, 5, 6),
        dif_short_ru="передумала",
        dif_short_uz="fikrdan qaytdi",
        dif_full_ru="боится побочных эффектов",
        dif_full_uz="yon ta'sirlardan qo'rqadi",
    )
    block = build_track_d_block(state)
    assert block is not None
    assert "❌" in block
    assert "«передумала»" in block
    assert "<blockquote expandable>" in block


# ── Flight rescheduled (no LLM) ──


def test_flight_rescheduled_no_llm_ru(ru_lang: None) -> None:
    _ = ru_lang
    state = DifTrackState(
        flight_phase="rescheduled",
        flight_date=date(2026, 5, 20),
    )
    block = build_track_d_block(state)
    assert block is not None
    assert "✈️" in block
    assert "<b>Улёт</b>" in block
    assert "20 мая" in block


# ── Flight rescheduled (with LLM) ──


def test_flight_rescheduled_with_llm_ru(ru_lang: None) -> None:
    _ = ru_lang
    state = DifTrackState(
        flight_phase="rescheduled",
        flight_date=date(2026, 5, 20),
        flight_short_ru="перенос рейса",
        flight_short_uz="reys ko'chirildi",
        flight_full_ru="билеты дорогие",
        flight_full_uz="chiptalar qimmat",
    )
    block = build_track_d_block(state)
    assert block is not None
    assert "«перенос рейса»" in block
    assert "<blockquote expandable>" in block


# ── Flight not_flown ──


def test_flight_not_flown_ru(ru_lang: None) -> None:
    _ = ru_lang
    state = DifTrackState(
        flight_phase="not_flown",
        flight_date=date(2026, 5, 15),
        flight_short_ru="отменили",
        flight_short_uz="bekor qilindi",
        flight_full_ru="проблемы с документами",
        flight_full_uz="hujjatlar bilan muammo",
    )
    block = build_track_d_block(state)
    assert block is not None
    assert "❌" in block
    assert "<b>Улёт</b>" in block
    assert "«отменили»" in block


# ── Both DIF + Flight ──


def test_both_dif_injected_and_flight_rescheduled_ru(ru_lang: None) -> None:
    _ = ru_lang
    state = DifTrackState(
        dif_phase="injected",
        dif_date=date(2026, 5, 10),
        flight_phase="rescheduled",
        flight_date=date(2026, 5, 25),
    )
    block = build_track_d_block(state)
    assert block is not None
    assert "✅" in block
    assert "<b>ДИФ</b>" in block
    assert "✈️" in block
    assert "<b>Улёт</b>" in block


# ── HTML-escape on user-supplied short ──


def test_dif_short_escapes_html_metachars(ru_lang: None) -> None:
    _ = ru_lang
    state = DifTrackState(
        dif_phase="skipped",
        dif_date=date(2026, 5, 6),
        dif_short_ru="<script>",
        dif_short_uz="<script>",
    )
    block = build_track_d_block(state)
    assert block is not None
    assert "<script>" not in block
    assert "&lt;script&gt;" in block
