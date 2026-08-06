"""Receive renders (1d §D-4.3): 🔵 came/waiting, 🟢 deviations accordion /
clean-panel line, 🔴 lab no-show + bare-fact accordion, idle 🔴, the RETIRED
pending-identity banner (queue №2 — it must never render again), and the
removed ACTIVE accordion gate (C8)."""

from __future__ import annotations

from collections.abc import Iterator
from datetime import UTC, date, datetime

import pytest

from apps.potential.features.potential_pipeline.render.idle_line import (
    build_idle_line,
)
from apps.potential.features.potential_pipeline.render.main_card import (
    _build_card_body,
)
from apps.potential.features.potential_pipeline.render.sub_track_b_menu import (
    build_sub_track_b_menu_text,
)
from apps.potential.features.potential_pipeline.render.track_b_analyses_line import (
    build_analyses_lines,
)
from apps.potential.features.potential_pipeline.templates.analysis_templates import (
    ReceiveTemplates,
)
from apps.potential.models.analyses_state import AnalysesState, Deviation
from apps.potential.models.candidate_event import CandidateEvent
from apps.potential.models.card_data import PotentialCardData
from apps.potential.models.enums import (
    CardMode,
    EventType,
    PriorityGroup,
    TrackBStageKind,
    TrackStateKind,
)
from apps.potential.models.list_page import CandidateRow
from apps.potential.models.track_state import (
    CokeState,
    DifTrackState,
    OtherTrackState,
    PeriodState,
)
from apps.potential.services.track_state.fold import fold_card_states
from libs.core.i18n import _lang_var
from libs.models.contact import Contact

_TODAY = date(2026, 7, 9)

_DEVIATION = Deviation(
    panel_item="tsh",
    name="ТТГ",
    value="9.1",
    unit="мкМЕ/мл",
    reference="0.4–4.0",
    flag="above",
)

_FINDING = Deviation(
    panel_item="us_pelvis_afc",
    name="",
    value="",
    unit="",
    reference="",
    flag=None,
    kind="finding",
    label="УЗИ малого таза",
    finding_text="аденомиоз матки",
)


def test_deviation_line_finding_render() -> None:
    # ф3 §4.4: a finding renders `⚠️ {label}: {finding_text}`, same string both
    # langs (form-verbatim medical text).
    expected = "⚠️ УЗИ малого таза: аденомиоз матки"
    for lang in ("ru", "uz"):
        t = _lang_var.set(lang)
        try:
            assert ReceiveTemplates.deviation_line(_FINDING) == expected
        finally:
            _lang_var.reset(t)


def test_deviation_line_finding_render_empty_text_no_dangling_colon() -> None:
    # has_finding=True but no conclusion text (schema marks conclusion optional) →
    # the label renders alone, never a bare `⚠️ {label}: ` with a dangling colon.
    empty = Deviation(
        panel_item="us_pelvis_afc",
        name="",
        value="",
        unit="",
        reference="",
        flag=None,
        kind="finding",
        label="УЗИ малого таза",
        finding_text="",
    )
    assert ReceiveTemplates.deviation_line(empty) == "⚠️ УЗИ малого таза"


def test_closed_success_accordion_mixes_numeric_and_finding() -> None:
    state = AnalysesState(
        kind=TrackBStageKind.CLOSED_SUCCESS,
        closed_at=_TODAY,
        send_id=5,
        deviations=(_DEVIATION, _FINDING),
    )
    lines = build_analyses_lines(state, _TODAY)
    assert len(lines) == 1
    block = lines[0].full_ru
    assert "ТТГ" in block  # the numeric line
    assert "⚠️ УЗИ малого таза: аденомиоз матки" in block  # the finding line


@pytest.fixture
def uz() -> Iterator[None]:
    t = _lang_var.set("uz")
    try:
        yield
    finally:
        _lang_var.reset(t)


def _ev(
    event_type: EventType,
    payload: dict[str, object],
    *,
    ev_id: int,
) -> CandidateEvent:
    return CandidateEvent(
        id=ev_id,
        contact_id=42,
        event_type=event_type,
        payload=payload,
        created_at=datetime(2026, 7, 5, tzinfo=UTC),
        created_by=1,
    )


def _card_from_events(events: list[CandidateEvent]) -> PotentialCardData:
    """Build the card the way `TraineeCardService.fetch_card` does — events go
    through the shared fold, so a render test sees exactly what production
    renders. Keep the field list in step with `card_service.py`."""
    f = fold_card_states(events, now=_TODAY)
    return PotentialCardData(
        contact=Contact(
            id=42,
            name="Маша Иванова",
            created_at=datetime(2026, 4, 1),
            updated_at=datetime(2026, 4, 1),
        ),
        phones=[],
        events=events,
        period=f.period,
        coke=f.coke,
        analyses=f.analyses,
        treatment=f.treatment,
        doctor_1st=f.doctor_1st,
        doctor_2nd=f.doctor_2nd,
        track_c=f.track_c,
        track_d=f.track_d,
        final=f.final,
        mode=f.mode,
        unseen_lab_msgs=f.unseen_lab_msgs,
        unseen_doctor_msgs=f.unseen_doctor_msgs,
        verdict_plan=f.verdict_plan,
        question=f.question,
    )


def _row(analyses: AnalysesState) -> CandidateRow:
    return CandidateRow(
        id=1,
        name="row",
        pipeline_added_at=datetime(2026, 4, 1),
        period=PeriodState(),
        coke=CokeState(),
        track_c=OtherTrackState(kind=TrackStateKind.EMPTY),
        final=None,
        card_mode=CardMode.NORMAL,
        priority_group=PriorityGroup.NEW,
        sort_key=(0, 0, 0.0, 0),
        track_d=DifTrackState(),
        analyses=analyses,
    )


# ---- ACTIVE branches ---------------------------------------------------------


def test_active_came_today_blue() -> None:
    state = AnalysesState(
        kind=TrackBStageKind.ACTIVE,
        appointment_date=_TODAY,
        send_id=5,
        came_on=_TODAY,
    )
    (line,) = build_analyses_lines(state, _TODAY)
    assert line.text.startswith("🔵 🧪")
    assert ReceiveTemplates.taking_analyses() in line.text


def test_active_waiting_days_line() -> None:
    state = AnalysesState(
        kind=TrackBStageKind.ACTIVE,
        appointment_date=date(2026, 7, 6),
        send_id=5,
        came_on=date(2026, 7, 6),  # 3 days ago
    )
    (line,) = build_analyses_lines(state, _TODAY)
    assert line.text.startswith("🔵 🧪")
    assert "3" in line.text  # «ждём результат 3 дн.»


def test_active_accordion_no_longer_gated() -> None:
    # C8 (probe-proven red): full_* used to be blanked while extension_count
    # was 0 — the brain-composed dispatch fact-sheet must ALWAYS show.
    state = AnalysesState(
        kind=TrackBStageKind.ACTIVE,
        appointment_date=_TODAY,
        full_ru="Суррогатство, Зилола",
        full_uz="Surrogatlik, Zilola",
    )
    (line,) = build_analyses_lines(state, _TODAY)
    assert line.full_ru == "Суррогатство, Зилола"
    assert line.full_uz == "Surrogatlik, Zilola"


# ---- CLOSED branches ---------------------------------------------------------


def test_closed_success_deviation_block() -> None:
    state = AnalysesState(
        kind=TrackBStageKind.CLOSED_SUCCESS,
        closed_at=date(2026, 7, 8),
        send_id=5,
        deviations=(_DEVIATION,),
    )
    (line,) = build_analyses_lines(state, _TODAY)
    assert line.text.startswith("🟢 🧪")
    assert "ТТГ" in line.full_ru
    assert "9.1" in line.full_ru
    assert "↑" in line.full_ru  # colour-free direction word/arrow


def test_closed_success_clean_panel_line() -> None:
    state = AnalysesState(
        kind=TrackBStageKind.CLOSED_SUCCESS,
        closed_at=date(2026, 7, 8),
        send_id=5,  # a lab-collected close
        deviations=(),
    )
    (line,) = build_analyses_lines(state, _TODAY)
    assert line.full_ru == ReceiveTemplates.no_deviations()


def test_closed_success_legacy_keeps_full_text() -> None:
    # A legacy manual ANALYSIS_SUBMITTED close (send_id None) keeps full_*.
    state = AnalysesState(
        kind=TrackBStageKind.CLOSED_SUCCESS,
        closed_at=date(2026, 7, 8),
        send_id=None,
        full_ru="сдала всё",
        full_uz="hammasini topshirdi",
    )
    (line,) = build_analyses_lines(state, _TODAY)
    assert line.full_ru == "сдала всё"


def test_closed_lab_no_show_red_line_and_fact_accordion() -> None:
    state = AnalysesState(
        kind=TrackBStageKind.CLOSED_NEGATIVE,
        closed_at=date(2026, 7, 7),
        closed_reason_code="lab_no_show",
        send_id=5,
    )
    (line,) = build_analyses_lines(state, _TODAY)
    assert line.text.startswith("🔴 🧪")
    assert line.full_ru == ReceiveTemplates.lab_no_show_fact()


def test_closed_negative_other_reason_stays_cross() -> None:
    state = AnalysesState(
        kind=TrackBStageKind.CLOSED_NEGATIVE,
        closed_at=date(2026, 7, 7),
        closed_reason_code="no_show",
        full_ru="уехала",
        full_uz="ketdi",
    )
    (line,) = build_analyses_lines(state, _TODAY)
    assert line.text.startswith("❌ 🧪")
    assert line.full_ru == "уехала"


# ---- idle line (C9 — probe: today renders 💤 ❌ 🧪) ---------------------------


def test_idle_lab_no_show_red() -> None:
    row = _row(
        AnalysesState(
            kind=TrackBStageKind.CLOSED_NEGATIVE,
            closed_at=date(2026, 7, 7),
            closed_reason_code="lab_no_show",
            send_id=5,
        )
    )
    line, _full = build_idle_line(row, _TODAY)
    assert line.startswith("💤 🔴 🧪")


def test_idle_reasoned_no_show_stays_cross() -> None:
    row = _row(
        AnalysesState(
            kind=TrackBStageKind.CLOSED_NEGATIVE,
            closed_at=date(2026, 7, 7),
            closed_reason_code="no_show",
        )
    )
    line, _full = build_idle_line(row, _TODAY)
    assert line.startswith("💤 ❌ 🧪")


# ---- pending identity: the banner is GONE from both surfaces -----------------


def test_no_pending_identity_banner_on_card_or_submenu() -> None:
    """№2 (queue §2, owner «это не надо ни в списке ни в карточке — он зайдёт
    ещё раз…»): an unanswered same-girl question never reaches the card body or
    the track-B submenu. The event and `identity_search`'s `pending` flag stay
    alive — the reminder lives in the DIALOG now, not on the card."""
    card = _card_from_events(
        [
            _ev(
                EventType.IDENTITY_CHECK_PENDING,
                {"other_contact_id": 777, "matched_on": ["phone"]},
                ev_id=1,
            )
        ]
    )
    body = _build_card_body(card, today=_TODAY)
    submenu = build_sub_track_b_menu_text(card, today=_TODAY)
    for surface in (body, submenu):
        assert "жду ответа" not in surface
        assert "777" not in surface


# ---- UZ branches (templates.md §11) ------------------------------------------


def test_uz_branch(uz: None) -> None:
    _ = uz
    assert ReceiveTemplates.taking_analyses() != ""
    assert "kun" in ReceiveTemplates.waiting_results(3)
    assert ReceiveTemplates.lab_no_show_fact() != ""
    assert ReceiveTemplates.no_deviations() != ""
    assert "norma" in ReceiveTemplates.deviation_line(_DEVIATION)
