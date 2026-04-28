"""Phase S11 — Track C list-mode line with relative dates (spec §1.4).

Description is already LLM-shrunk to ≤20 chars at save time (PM-S11-2),
so no list-side truncation needed.
"""

from __future__ import annotations

from datetime import date

from libs.i18n import _lang_var, _t
from potential.features.potential_pipeline.render.relative_date import (
    days_word,
    relative_date_phrase,
)
from potential.models.enums import TrackStateKind
from potential.models.track_state import OtherTrackState


def build_track_c_list_line(state: OtherTrackState, today: date) -> str:
    if state.kind != TrackStateKind.OTHER_ACTIVE:
        return ""
    descr = state.description_uz if _lang_var.get() == "uz" else state.description_ru
    if state.end_date is None:
        return _t(ru=f"💭 {descr}", uz=f"💭 {descr}")
    offset = (state.end_date - today).days
    if offset > 0:
        return _t(
            ru=f"💭 {descr} · {relative_date_phrase(offset)}",
            uz=f"💭 {descr} · {relative_date_phrase(offset)}",
        )
    if offset == 0:
        return _t(
            ru=f"💭 {descr} · сегодня срок",
            uz=f"💭 {descr} · bugun muddat",
        )
    n = -offset
    return _t(
        ru=f"💭 {descr} · просрочено {n} {days_word(n)}",
        uz=f"💭 {descr} · {n} {days_word(n)} kechikkan",
    )
