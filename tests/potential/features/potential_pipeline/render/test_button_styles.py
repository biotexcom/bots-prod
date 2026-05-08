"""Three-color button system: blue (primary), green (success), red (danger)."""

from __future__ import annotations

from collections.abc import Generator
from datetime import date, datetime

import pytest

from call_bot.models.contact import Contact
from libs.i18n import _lang_var
from potential.features.potential_pipeline.render.main_card import (
    build_main_card_keyboard,
)
from potential.models.candidate_event import CandidateEvent
from potential.models.card_data import PotentialCardData
from potential.models.enums import CardMode, EventType, TrackStateKind
from potential.models.finale import FinalePreconditions
from potential.models.track_state import (
    AnalysisTrackState,
    DifTrackState,
    OtherTrackState,
    PeriodTrackState,
)


@pytest.fixture(autouse=True)
def _lang() -> Generator[None]:
    token = _lang_var.set("ru")
    yield
    _lang_var.reset(token)


def _contact() -> Contact:
    return Contact(
        id=1,
        name="Тест",
        created_at=datetime(2026, 5, 1),
        updated_at=datetime(2026, 5, 1),
    )


def _style_for_action(card: PotentialCardData, action_substr: str) -> str | None:
    kb = build_main_card_keyboard(card)
    for row in kb.inline_keyboard:
        for btn in row:
            if btn.callback_data and action_substr in btn.callback_data:
                return getattr(btn, "style", None)
    return None


def _extract_track_buttons(card: PotentialCardData) -> dict[str, str | None]:
    kb = build_main_card_keyboard(card)
    result: dict[str, str | None] = {}
    for row in kb.inline_keyboard[:2]:
        for btn in row:
            if btn.callback_data:
                result[btn.callback_data] = getattr(btn, "style", None)
    return result


class TestGreenActiveButtons:
    def test_period_waiting_green(self) -> None:
        card = PotentialCardData(
            contact=_contact(),
            phones=[],
            events=[],
            track_a=PeriodTrackState(
                kind=TrackStateKind.WAITING_PERIOD,
                expected=date(2026, 5, 15),
            ),
            track_b=AnalysisTrackState(),
            track_c=OtherTrackState(),
            final=None,
            mode=CardMode.NORMAL,
        )
        assert _style_for_action(card, "period") == "success"

    def test_coke_active_green(self) -> None:
        card = PotentialCardData(
            contact=_contact(),
            phones=[],
            events=[],
            track_a=PeriodTrackState(
                kind=TrackStateKind.COKE_ACTIVE,
                coke_start=date(2026, 5, 1),
                coke_day=5,
            ),
            track_b=AnalysisTrackState(),
            track_c=OtherTrackState(),
            final=None,
            mode=CardMode.NORMAL,
        )
        assert _style_for_action(card, "period") == "success"

    def test_analysis_active_green(self) -> None:
        card = PotentialCardData(
            contact=_contact(),
            phones=[],
            events=[],
            track_a=PeriodTrackState(),
            track_b=AnalysisTrackState(
                kind=TrackStateKind.ANALYSIS_ACTIVE,
                appointment_date=date(2026, 5, 20),
                substage="appointment",
            ),
            track_c=OtherTrackState(),
            final=None,
            mode=CardMode.NORMAL,
        )
        assert _style_for_action(card, "analyses") == "success"

    def test_treatment_active_green(self) -> None:
        card = PotentialCardData(
            contact=_contact(),
            phones=[],
            events=[],
            track_a=PeriodTrackState(),
            track_b=AnalysisTrackState(
                kind=TrackStateKind.TREATMENT_ACTIVE,
                substage="treatment",
                treatment_end_date=date(2026, 6, 1),
            ),
            track_c=OtherTrackState(),
            final=None,
            mode=CardMode.NORMAL,
        )
        assert _style_for_action(card, "analyses") == "success"

    def test_other_active_green(self) -> None:
        card = PotentialCardData(
            contact=_contact(),
            phones=[],
            events=[],
            track_a=PeriodTrackState(),
            track_b=AnalysisTrackState(),
            track_c=OtherTrackState(
                kind=TrackStateKind.OTHER_ACTIVE,
                end_date=date(2026, 5, 30),
            ),
            final=None,
            mode=CardMode.NORMAL,
        )
        assert _style_for_action(card, "other") == "success"

    def test_dif_rescheduled_green(self) -> None:
        card = PotentialCardData(
            contact=Contact(
                id=1,
                name="Тест",
                program_type="surrogate",
                created_at=datetime(2026, 5, 1),
                updated_at=datetime(2026, 5, 1),
            ),
            phones=[],
            events=[],
            track_a=PeriodTrackState(),
            track_b=AnalysisTrackState(),
            track_c=OtherTrackState(),
            track_d=DifTrackState(
                dif_phase="rescheduled",
                dif_date=date(2026, 6, 10),
            ),
            final=None,
            mode=CardMode.NORMAL,
            finale_preconditions=FinalePreconditions(
                met=True,
                previous_coke_event_id=1,
                previous_analysis_event_id=2,
            ),
        )
        assert _style_for_action(card, "dif") == "success"


class TestBlueDefaultButtons:
    def test_empty_tracks_with_coke_active_are_primary(self) -> None:
        card = PotentialCardData(
            contact=_contact(),
            phones=[],
            events=[],
            track_a=PeriodTrackState(
                kind=TrackStateKind.COKE_ACTIVE,
                coke_start=date(2026, 5, 1),
                coke_day=10,
            ),
            track_b=AnalysisTrackState(),
            track_c=OtherTrackState(),
            final=None,
            mode=CardMode.NORMAL,
        )
        style = _style_for_action(card, "analyses")
        assert style is None or style == "primary"

    def test_analyses_danger_when_no_coke(self) -> None:
        card = PotentialCardData(
            contact=_contact(),
            phones=[],
            events=[],
            track_a=PeriodTrackState(),
            track_b=AnalysisTrackState(),
            track_c=OtherTrackState(),
            final=None,
            mode=CardMode.NORMAL,
        )
        assert _style_for_action(card, "analyses") == "danger"


class TestRedBlockedButtons:
    def test_doctor_rejected_all_track_buttons_danger(self) -> None:
        card = PotentialCardData(
            contact=_contact(),
            phones=[],
            events=[],
            track_a=PeriodTrackState(),
            track_b=AnalysisTrackState(
                kind=TrackStateKind.CLOSED_NEGATIVE,
                substage="doctor_1st",
                closed_at=date(2026, 4, 25),
            ),
            track_c=OtherTrackState(),
            final=None,
            mode=CardMode.NORMAL,
        )
        styles = _extract_track_buttons(card)
        for cb, style in styles.items():
            assert style == "danger", f"Button {cb} not danger: {style}"

    def test_other_active_blocks_period_and_analyses_red(self) -> None:
        card = PotentialCardData(
            contact=_contact(),
            phones=[],
            events=[],
            track_a=PeriodTrackState(),
            track_b=AnalysisTrackState(),
            track_c=OtherTrackState(
                kind=TrackStateKind.OTHER_ACTIVE,
                end_date=date(2026, 5, 30),
            ),
            final=None,
            mode=CardMode.NORMAL,
        )
        assert _style_for_action(card, "period") == "danger"
        assert _style_for_action(card, "analyses") == "danger"

    def test_track_a_active_blocks_other_red(self) -> None:
        card = PotentialCardData(
            contact=_contact(),
            phones=[],
            events=[],
            track_a=PeriodTrackState(
                kind=TrackStateKind.WAITING_PERIOD,
                expected=date(2026, 5, 15),
            ),
            track_b=AnalysisTrackState(),
            track_c=OtherTrackState(),
            final=None,
            mode=CardMode.NORMAL,
        )
        assert _style_for_action(card, "other") == "danger"


class TestCokeBoundaryButtonStyle:
    """Kill mutant: coke_day < 6 → coke_day <= 6 in _compute_track_b_style."""

    def test_coke_day_5_analyses_danger(self) -> None:
        card = PotentialCardData(
            contact=_contact(),
            phones=[],
            events=[],
            track_a=PeriodTrackState(
                kind=TrackStateKind.COKE_ACTIVE,
                coke_start=date(2026, 5, 1),
                coke_day=5,
            ),
            track_b=AnalysisTrackState(),
            track_c=OtherTrackState(),
            final=None,
            mode=CardMode.NORMAL,
        )
        assert _style_for_action(card, "analyses") == "danger"

    def test_coke_day_6_analyses_primary(self) -> None:
        card = PotentialCardData(
            contact=_contact(),
            phones=[],
            events=[],
            track_a=PeriodTrackState(
                kind=TrackStateKind.COKE_ACTIVE,
                coke_start=date(2026, 5, 1),
                coke_day=6,
            ),
            track_b=AnalysisTrackState(),
            track_c=OtherTrackState(),
            final=None,
            mode=CardMode.NORMAL,
        )
        style = _style_for_action(card, "analyses")
        assert style is None or style == "primary"

    def test_analyses_primary_after_treatment(self) -> None:
        treatment = CandidateEvent(
            id=1,
            contact_id=1,
            event_type=EventType.ANALYSIS_RESULT,
            payload={"verdict": "treatment_needed"},
            created_at=datetime(2026, 4, 10),
            created_by=99,
        )
        card = PotentialCardData(
            contact=_contact(),
            phones=[],
            events=[treatment],
            track_a=PeriodTrackState(),
            track_b=AnalysisTrackState(),
            track_c=OtherTrackState(),
            final=None,
            mode=CardMode.NORMAL,
        )
        style = _style_for_action(card, "analyses")
        assert style is None or style == "primary"


class TestTrackDBlocksOther:
    """Kill mutant: remove is_track_d_active from _compute_track_c_style."""

    def test_track_d_active_blocks_other_red(self) -> None:
        card = PotentialCardData(
            contact=Contact(
                id=1,
                name="Тест",
                program_type="surrogate",
                created_at=datetime(2026, 5, 1),
                updated_at=datetime(2026, 5, 1),
            ),
            phones=[],
            events=[],
            track_a=PeriodTrackState(),
            track_b=AnalysisTrackState(),
            track_c=OtherTrackState(),
            track_d=DifTrackState(dif_phase="rescheduled", dif_date=date(2026, 6, 1)),
            final=None,
            mode=CardMode.NORMAL,
            finale_preconditions=FinalePreconditions(
                met=True,
                previous_coke_event_id=1,
                previous_analysis_event_id=2,
            ),
        )
        assert _style_for_action(card, "other") == "danger"


class TestFinalePreconditionsStyle:
    """Kill mutant: remove finale_preconditions.met from _compute_track_d_style."""

    def test_preconditions_not_met_danger(self) -> None:
        card = PotentialCardData(
            contact=Contact(
                id=1,
                name="Тест",
                program_type="surrogate",
                created_at=datetime(2026, 5, 1),
                updated_at=datetime(2026, 5, 1),
            ),
            phones=[],
            events=[],
            track_a=PeriodTrackState(),
            track_b=AnalysisTrackState(),
            track_c=OtherTrackState(),
            track_d=DifTrackState(),
            final=None,
            mode=CardMode.NORMAL,
            finale_preconditions=FinalePreconditions(
                met=False,
                previous_coke_event_id=None,
                previous_analysis_event_id=None,
            ),
        )
        assert _style_for_action(card, "dif") == "danger"


class TestTrackDLabel:
    """§10 — dynamic Track D button label: 💉 ДИФ ↔ ✈️ Вылет."""

    def test_surrogate_dif_not_done_shows_dif(self) -> None:
        card = PotentialCardData(
            contact=Contact(
                id=1,
                name="Тест",
                program_type="surrogate",
                created_at=datetime(2026, 5, 1),
                updated_at=datetime(2026, 5, 1),
            ),
            phones=[],
            events=[],
            track_a=PeriodTrackState(),
            track_b=AnalysisTrackState(),
            track_c=OtherTrackState(),
            track_d=DifTrackState(),
            final=None,
            mode=CardMode.NORMAL,
        )
        kb = build_main_card_keyboard(card)
        btn_texts = [b.text for r in kb.inline_keyboard for b in r]
        assert "💉 ДИФ" in btn_texts

    def test_surrogate_dif_done_shows_flight(self) -> None:
        card = PotentialCardData(
            contact=Contact(
                id=1,
                name="Тест",
                program_type="surrogate",
                created_at=datetime(2026, 5, 1),
                updated_at=datetime(2026, 5, 1),
            ),
            phones=[],
            events=[],
            track_a=PeriodTrackState(),
            track_b=AnalysisTrackState(),
            track_c=OtherTrackState(),
            track_d=DifTrackState(dif_phase="injected"),
            final=None,
            mode=CardMode.NORMAL,
        )
        kb = build_main_card_keyboard(card)
        btn_texts = [b.text for r in kb.inline_keyboard for b in r]
        assert "✈️ Вылет" in btn_texts


class TestEditButtonAllModes:
    """§14 — ✏️ Изменить visible on ALL card modes."""

    @pytest.mark.parametrize("mode", list(CardMode))
    def test_edit_button_present(self, mode: CardMode) -> None:
        card = PotentialCardData(
            contact=_contact(),
            phones=[],
            events=[],
            track_a=PeriodTrackState(),
            track_b=AnalysisTrackState(),
            track_c=OtherTrackState(),
            final=None,
            mode=mode,
        )
        kb = build_main_card_keyboard(card, webapp_url="https://example.com/webapp")
        btn_texts = [b.text for r in kb.inline_keyboard for b in r]
        assert any("Изменить" in t for t in btn_texts), (
            f"Edit button missing in mode {mode.value}: {btn_texts}"
        )
