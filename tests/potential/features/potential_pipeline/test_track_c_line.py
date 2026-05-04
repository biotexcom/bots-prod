"""Phase S14 §7.7 Rule 9 — Track C track-line in Y-format.

Snapshot all Track C states bilingual (RU + UZ). The blockquote
`<blockquote expandable>{full_*}</blockquote>` is NOT part of this
output — it's appended by the main-card body builder via
`format_full_text_block`.

Field mapping per `compute_track_c`:
* OTHER_ACTIVE     → `end_date` for the date, `description_*` for «short»
* CLOSED_SUCCESS   → `closed_at` for the date, no «short»
* CLOSED_NEGATIVE  → `closed_at` for the date, `closed_reason_*` for «short»
"""

from __future__ import annotations

from collections.abc import Iterator
from datetime import date

import pytest

from libs.i18n import _lang_var
from potential.features.potential_pipeline.render.track_c_line import (
    build_track_c_line,
)
from potential.models.enums import ReasonCode, TrackStateKind
from potential.models.track_state import OtherTrackState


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
    assert build_track_c_line(OtherTrackState()) == ""


def test_empty_returns_empty_string_uz(uz_lang: None) -> None:
    _ = uz_lang
    assert build_track_c_line(OtherTrackState()) == ""


# ─────────────────────────────────────────────────────────────────────────
# OTHER_ACTIVE — `🔖 <b>Другое</b> {date}\n«{short}»` (description_*)
# ─────────────────────────────────────────────────────────────────────────


def test_active_renders_with_short_ru(ru_lang: None) -> None:
    _ = ru_lang
    state = OtherTrackState(
        kind=TrackStateKind.OTHER_ACTIVE,
        end_date=date(2026, 5, 31),
        description_ru="Кредит закрыть",
        description_uz="Kredit",
    )
    assert build_track_c_line(state) == "🔖 <b>Другое</b> 31 мая\n«Кредит закрыть»"


def test_active_uz_uses_boshqa(uz_lang: None) -> None:
    _ = uz_lang
    state = OtherTrackState(
        kind=TrackStateKind.OTHER_ACTIVE,
        end_date=date(2026, 5, 31),
        description_ru="Кредит закрыть",
        description_uz="Kredit",
    )
    out = build_track_c_line(state)
    assert "<b>Boshqa</b>" in out
    assert "31 may" in out
    assert "«Kredit»" in out


def test_active_returns_empty_when_end_date_missing(ru_lang: None) -> None:
    _ = ru_lang
    state = OtherTrackState(
        kind=TrackStateKind.OTHER_ACTIVE,
        end_date=None,
        description_ru="Кредит",
        description_uz="Kredit",
    )
    assert build_track_c_line(state) == ""


# ─────────────────────────────────────────────────────────────────────────
# CLOSED_SUCCESS — `✅ <b>Другое</b> {date}` (no «short»)
# ─────────────────────────────────────────────────────────────────────────


def test_closed_success_ru(ru_lang: None) -> None:
    _ = ru_lang
    state = OtherTrackState(
        kind=TrackStateKind.CLOSED_SUCCESS,
        closed_at=date(2026, 5, 31),
        closed_reason_code=ReasonCode.DONE.value,
        description_ru="Кредит",
        description_uz="Kredit",
    )
    assert build_track_c_line(state) == "✅ <b>Другое</b> 31 мая"


def test_closed_success_uz(uz_lang: None) -> None:
    _ = uz_lang
    state = OtherTrackState(
        kind=TrackStateKind.CLOSED_SUCCESS,
        closed_at=date(2026, 5, 31),
        closed_reason_code=ReasonCode.DONE.value,
    )
    assert build_track_c_line(state) == "✅ <b>Boshqa</b> 31 may"


def test_closed_success_returns_empty_when_closed_at_missing(ru_lang: None) -> None:
    _ = ru_lang
    state = OtherTrackState(
        kind=TrackStateKind.CLOSED_SUCCESS,
        closed_at=None,
        closed_reason_code=ReasonCode.DONE.value,
    )
    assert build_track_c_line(state) == ""


# ─────────────────────────────────────────────────────────────────────────
# CLOSED_NEGATIVE — `❌ <b>Другое</b> {date}\n«{short}»` (closed_reason_*)
# ─────────────────────────────────────────────────────────────────────────


def test_closed_negative_ru_shows_short(ru_lang: None) -> None:
    _ = ru_lang
    state = OtherTrackState(
        kind=TrackStateKind.CLOSED_NEGATIVE,
        closed_at=date(2026, 4, 18),
        closed_reason_code=ReasonCode.OTHER_CANCELLED.value,
        closed_reason_ru="передумала",
        closed_reason_uz="fikrini ozgartirdi",
    )
    assert build_track_c_line(state) == "❌ <b>Другое</b> 18 апреля\n«передумала»"


def test_closed_negative_uz_shows_short(uz_lang: None) -> None:
    _ = uz_lang
    state = OtherTrackState(
        kind=TrackStateKind.CLOSED_NEGATIVE,
        closed_at=date(2026, 4, 18),
        closed_reason_code=ReasonCode.OTHER_CANCELLED.value,
        closed_reason_ru="передумала",
        closed_reason_uz="fikrini ozgartirdi",
    )
    line = build_track_c_line(state)
    assert "❌ <b>Boshqa</b>" in line
    assert "18 aprel" in line
    assert "«fikrini ozgartirdi»" in line


def test_closed_negative_returns_empty_when_closed_at_missing(ru_lang: None) -> None:
    _ = ru_lang
    state = OtherTrackState(
        kind=TrackStateKind.CLOSED_NEGATIVE,
        closed_at=None,
        closed_reason_code=ReasonCode.OTHER_CANCELLED.value,
        closed_reason_ru="передумала",
        closed_reason_uz="fikrini ozgartirdi",
    )
    assert build_track_c_line(state) == ""


# ─────────────────────────────────────────────────────────────────────────
# HTML-escape on user-supplied short — both active and closed_negative
# ─────────────────────────────────────────────────────────────────────────


def test_active_short_escapes_html_metachars(ru_lang: None) -> None:
    _ = ru_lang
    state = OtherTrackState(
        kind=TrackStateKind.OTHER_ACTIVE,
        end_date=date(2026, 5, 31),
        description_ru="<script>alert(1)</script>",
        description_uz="<script>",
    )
    line = build_track_c_line(state)
    assert "<script>" not in line
    assert "&lt;script&gt;" in line


def test_closed_negative_short_escapes_html_metachars(ru_lang: None) -> None:
    _ = ru_lang
    state = OtherTrackState(
        kind=TrackStateKind.CLOSED_NEGATIVE,
        closed_at=date(2026, 5, 5),
        closed_reason_code=ReasonCode.OTHER_CANCELLED.value,
        closed_reason_ru="<b>fake</b>",
        closed_reason_uz="<b>fake</b>",
    )
    line = build_track_c_line(state)
    # The action `<b>Другое</b>` is part of the template, so we cannot just
    # search for `<b>`. Instead assert the metachars from the user data are
    # escaped while the template's bold tag is intact.
    assert "<b>Другое</b>" in line
    assert "<b>fake</b>" not in line
    assert "&lt;b&gt;fake&lt;/b&gt;" in line
