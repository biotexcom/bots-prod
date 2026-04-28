"""Phase S11 — Track A list-mode line with relative dates (spec §1.4).

Pure presentation: returns one bilingual string per active Track A state.
Reads `_lang_var` ContextVar; never mutates anything. Distinct from
`build_track_a_line` (main-card absolute-date variant) — both stay alive.
"""

from __future__ import annotations

from datetime import date

from libs.i18n import _t
from potential.features.potential_pipeline.render.relative_date import (
    days_word,
    relative_date_phrase,
)
from potential.models.enums import TrackStateKind
from potential.models.track_state import PeriodTrackState


def build_track_a_list_line(state: PeriodTrackState, today: date) -> str:
    if state.kind == TrackStateKind.WAITING_PERIOD and state.expected is not None:
        offset = (state.expected - today).days
        if offset >= 0:
            return _t(
                ru=f"🌙 М {relative_date_phrase(offset)}",
                uz=f"🌙 Oylik {relative_date_phrase(offset)}",
            )
        n = -offset
        return _t(
            ru=f"🌙 задержка {n} {days_word(n)}",
            uz=f"🌙 kechikish {n} {days_word(n)}",
        )

    if state.kind == TrackStateKind.COKE_ACTIVE:
        if 1 <= state.coke_day <= 21:
            return _t(
                ru=f"💊 Коки день {state.coke_day}/21",
                uz=f"💊 Koki kun {state.coke_day}/21",
            )
        n = state.coke_day - 21
        return _t(
            ru=f"💊 закончилось {n} {days_word(n)} назад",
            uz=f"💊 {n} {days_word(n)} oldin tugadi",
        )

    # Defensive default — caller selected this state but it isn't active.
    return ""
