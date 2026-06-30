"""S18a drift-locks per design §10 — DL-S18-1 through DL-S18-6."""

from __future__ import annotations

from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Any

from apps.potential.common.constants import PAGE_SIZE
from apps.potential.features.potential_pipeline.render.name_format import (
    format_list_name,
)
from apps.potential.models.analyses_state import AnalysesState
from apps.potential.models.enums import (
    CardMode,
    PriorityGroup,
    TrackBStageKind,
    TrackStateKind,
)
from apps.potential.models.list_page import CandidateRow
from apps.potential.models.period_enums import CokeKind, PeriodKind
from apps.potential.models.track_state import (
    CokeState,
    DifTrackState,
    OtherTrackState,
    PeriodState,
)
from apps.potential.services.track_state.priority import list_visible_tracks

_RENDER_DIR = Path("apps/potential/features/potential_pipeline/render")
_TEMPLATES_DIR = Path("apps/potential/features/potential_pipeline/templates")

_FORBIDDEN_RELATIVE_PHRASES = [
    "через",
    "задержка",
    "дней назад",
    "дня назад",
    "день назад",
    "oldin",
    "kechikish",
    "kechikkan",
    "relative_date_phrase",
    "days_word",
]


def test_dl_s18_1_no_relative_dates_in_list_lines() -> None:
    list_line_files = [
        _RENDER_DIR / "track_a_list_line.py",
        _RENDER_DIR / "track_b_stage_view.py",
        _RENDER_DIR / "track_c_list_line.py",
        _RENDER_DIR / "track_d_list_line.py",
        _RENDER_DIR / "idle_line.py",
    ]
    for fpath in list_line_files:
        src = fpath.read_text()
        for phrase in _FORBIDDEN_RELATIVE_PHRASES:
            assert phrase not in src, f"'{phrase}' found in {fpath.name}"


def test_dl_s18_2_track_c_uses_bookmark_not_thought_bubble() -> None:
    from apps.potential.features.potential_pipeline.render.action_icon import ActionIcon

    src = (_RENDER_DIR / "track_c_list_line.py").read_text()
    # The bookmark icon now lives ONLY in the ActionIcon registry (GROUP F sweep);
    # track_c references it via ActionIcon.OTHER and must never use 💭 (thought bubble).
    assert "ActionIcon.OTHER" in src
    assert "💭" not in src
    assert ActionIcon.OTHER.value == "🔖"


def test_dl_s18_3_format_list_name_returns_verbatim() -> None:
    assert format_list_name("Дилнора Ахмедова") == "Дилнора Ахмедова"
    assert (
        format_list_name("Камила Исраилова Каримовна") == "Камила Исраилова Каримовна"
    )
    two_word = format_list_name("Шахноза Хошимова")
    assert "." not in two_word


def test_dl_s18_4_page_size_is_5() -> None:
    assert PAGE_SIZE == 5


def test_dl_s18_5_list_visible_tracks_exclusivity() -> None:
    today = date(2026, 5, 6)

    def _r(**kw: object) -> CandidateRow:
        defaults: dict[str, Any] = {
            "id": 1,
            "name": "X",
            "pipeline_added_at": datetime(2026, 4, 1),
            "period": PeriodState(),
            "coke": CokeState(),
            "track_c": OtherTrackState(kind=TrackStateKind.EMPTY),
            "track_d": DifTrackState(),
            "final": None,
            "card_mode": CardMode.NORMAL,
            "priority_group": PriorityGroup.NEW,
            "sort_key": (0, 0, 0.0, 0),
            "analyses": AnalysesState(),
        }
        defaults.update(kw)
        return CandidateRow(**defaults)

    result = list_visible_tracks(
        _r(
            period=PeriodState(kind=PeriodKind.STARTED),
            coke=CokeState(
                kind=CokeKind.ACTIVE, coke_day=10, coke_start=today - timedelta(days=9)
            ),
            track_c=OtherTrackState(
                kind=TrackStateKind.OTHER_ACTIVE, end_date=today + timedelta(days=10)
            ),
        )
    )
    assert set(result) == {"A", "C"}

    result = list_visible_tracks(
        _r(
            period=PeriodState(kind=PeriodKind.STARTED),
            coke=CokeState(
                kind=CokeKind.ACTIVE, coke_day=17, coke_start=today - timedelta(days=16)
            ),
            track_d=DifTrackState(
                dif_phase="rescheduled", dif_date=today + timedelta(days=5)
            ),
        )
    )
    assert set(result) == {"A", "D"}

    assert list_visible_tracks(
        _r(
            track_d=DifTrackState(
                dif_phase="rescheduled", dif_date=today + timedelta(days=5)
            ),
        )
    ) == ["D"]

    result = list_visible_tracks(
        _r(
            period=PeriodState(
                kind=PeriodKind.WAITING, expected=today + timedelta(days=3)
            ),
            coke=CokeState(),
            analyses=AnalysesState(
                kind=TrackBStageKind.ACTIVE,
                appointment_date=today + timedelta(days=5),
            ),
        )
    )
    assert set(result) == {"A", "B"}

    assert list_visible_tracks(_r()) == []


def test_dl_s18_6_no_rejected_not_joined_in_list_code() -> None:
    list_code_files = [
        _RENDER_DIR / "list_view.py",
        _RENDER_DIR / "formatting.py",
        _RENDER_DIR / "idle_line.py",
        _RENDER_DIR / "track_a_list_line.py",
        _RENDER_DIR / "track_b_stage_view.py",
        _RENDER_DIR / "track_c_list_line.py",
        _RENDER_DIR / "track_d_list_line.py",
        _TEMPLATES_DIR / "list.py",
    ]
    forbidden = ["CardMode.REJECTED", "PriorityGroup.REJECTED"]
    for fpath in list_code_files:
        src = fpath.read_text()
        for pattern in forbidden:
            assert pattern not in src, f"'{pattern}' found in {fpath.name}"
