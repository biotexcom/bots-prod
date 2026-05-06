"""Phase S16b — Track D list-mode line with relative dates.

In list view, Track D shows the most advanced sub-track:
  - If flight_phase is set → show flight line
  - Else if dif_phase is set → show DIF line
  - Else → empty string
"""

from __future__ import annotations

from datetime import date

from libs.i18n import _t
from potential.features.potential_pipeline.render.relative_date import (
    days_word,
    relative_date_phrase,
)
from potential.models.track_state import DifTrackState


def _dif_list_line(state: DifTrackState, today: date) -> str:
    if state.dif_phase is None or state.dif_date is None:
        return ""

    if state.dif_phase == "rescheduled":
        offset = (state.dif_date - today).days
        if offset >= 0:
            return _t(
                ru=f"💉 ДИФ {relative_date_phrase(offset)}",
                uz=f"💉 DIF {relative_date_phrase(offset)}",
            )
        n = -offset
        return _t(
            ru=f"💉 ДИФ просрочен {n} {days_word(n)}",
            uz=f"💉 DIF {n} {days_word(n)} kechikkan",
        )

    if state.dif_phase == "injected":
        n = max(0, (today - state.dif_date).days)
        if n == 0:
            return _t(ru="✅ ДИФ сегодня", uz="✅ DIF bugun")
        return _t(
            ru=f"✅ ДИФ {n} {days_word(n)} назад",
            uz=f"✅ DIF {n} {days_word(n)} oldin",
        )

    if state.dif_phase == "skipped":
        n = max(0, (today - state.dif_date).days)
        if n == 0:
            return _t(ru="❌ ДИФ сегодня", uz="❌ DIF bugun")
        return _t(
            ru=f"❌ ДИФ {n} {days_word(n)} назад",
            uz=f"❌ DIF {n} {days_word(n)} oldin",
        )

    return ""


def _flight_list_line(state: DifTrackState, today: date) -> str:
    if state.flight_phase is None or state.flight_date is None:
        return ""

    if state.flight_phase == "rescheduled":
        offset = (state.flight_date - today).days
        if offset >= 0:
            return _t(
                ru=f"✈️ Улёт {relative_date_phrase(offset)}",
                uz=f"✈️ Uchish {relative_date_phrase(offset)}",
            )
        n = -offset
        return _t(
            ru=f"✈️ Улёт просрочен {n} {days_word(n)}",
            uz=f"✈️ Uchish {n} {days_word(n)} kechikkan",
        )

    if state.flight_phase == "not_flown":
        n = max(0, (today - state.flight_date).days)
        if n == 0:
            return _t(ru="❌ ✈️ Улёт сегодня", uz="❌ ✈️ Uchish bugun")
        return _t(
            ru=f"❌ ✈️ Улёт {n} {days_word(n)} назад",
            uz=f"❌ ✈️ Uchish {n} {days_word(n)} oldin",
        )

    return ""


def build_track_d_list_line(state: DifTrackState, today: date) -> str:
    """Most advanced sub-track wins: flight > DIF."""
    flight = _flight_list_line(state, today)
    if flight:
        return flight
    return _dif_list_line(state, today)
