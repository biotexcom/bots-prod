"""§20: sub-cards with LLM-derived events show full_ru/full_uz in blockquote."""

from __future__ import annotations

from collections.abc import Generator
from datetime import date, datetime

import pytest

from call_bot.models.contact import Contact
from libs.i18n import _lang_var
from potential.models.card_data import PotentialCardData
from potential.models.enums import TrackStateKind
from potential.models.period_enums import CokeKind, PeriodKind
from potential.models.track_state import (
    AnalysisTrackState,
    OtherTrackState,
    PeriodTrackState,
)


@pytest.fixture(autouse=True)
def _lang() -> Generator[None]:
    token = _lang_var.set("ru")
    yield
    _lang_var.reset(token)


def _card(**kwargs: object) -> PotentialCardData:
    defaults: dict[str, object] = {
        "contact": Contact.model_validate(
            {
                "id": 1,
                "name": "Тест",
                "created_at": datetime(2026, 5, 1),
                "updated_at": datetime(2026, 5, 1),
            }
        ),
        "phones": [],
        "events": [],
        "track_a": PeriodTrackState(),
        "track_b": AnalysisTrackState(kind=TrackStateKind.EMPTY),
        "track_c": OtherTrackState(kind=TrackStateKind.EMPTY),
    }
    defaults.update(kwargs)
    return PotentialCardData(**defaults)  # type: ignore[arg-type]


class TestSubPeriodBlockquote:
    def test_full_text_renders_blockquote(self) -> None:
        from potential.features.potential_pipeline.render.sub_period import (
            build_sub_period_text,
        )

        state = PeriodTrackState(
            period_kind=PeriodKind.WAITING,
            expected=date(2026, 6, 1),
            period_full_ru="Перенесли из-за болезни",
            period_full_uz="Kasallik tufayli ko'chirildi",
        )
        text = build_sub_period_text(
            card=_card(track_a=state), state=state, now=date(2026, 5, 12)
        )
        assert "<blockquote expandable>" in text
        assert "Перенесли из-за болезни" in text

    def test_no_full_text_no_blockquote(self) -> None:
        from potential.features.potential_pipeline.render.sub_period import (
            build_sub_period_text,
        )

        state = PeriodTrackState(
            period_kind=PeriodKind.WAITING,
            expected=date(2026, 6, 1),
        )
        text = build_sub_period_text(
            card=_card(track_a=state), state=state, now=date(2026, 5, 12)
        )
        assert "<blockquote" not in text


class TestSubCokeBlockquote:
    def test_full_text_renders_blockquote(self) -> None:
        from potential.features.potential_pipeline.render.sub_coke import (
            build_sub_coke_text,
        )

        state = PeriodTrackState(
            period_kind=PeriodKind.STARTED,
            coke_kind=CokeKind.ACTIVE,
            coke_start=date(2026, 5, 1),
            coke_day=10,
            coke_full_ru="Продлили по просьбе врача",
            coke_full_uz="Shifokor so'rovi bo'yicha uzaytirildi",
        )
        text = build_sub_coke_text(
            card=_card(track_a=state), state=state, now=date(2026, 5, 11)
        )
        assert "<blockquote expandable>" in text
        assert "Продлили по просьбе врача" in text


class TestSubAnalysesWaitingBlockquote:
    def test_full_text_renders_blockquote(self) -> None:
        from potential.features.potential_pipeline.render.sub_analyses_waiting import (
            build_sub_analyses_waiting_text,
        )

        state = AnalysisTrackState(
            kind=TrackStateKind.ANALYSIS_ACTIVE,
            appointment_date=date(2026, 6, 1),
            full_ru="Перезаписали в другую клинику",
            full_uz="Boshqa klinikaga yozildi",
        )
        text = build_sub_analyses_waiting_text(
            card=_card(track_b=state), state=state, now=date(2026, 5, 12)
        )
        assert "<blockquote expandable>" in text
        assert "Перезаписали в другую клинику" in text


class TestSubDonorVerdictBlockquote:
    def test_full_text_renders_blockquote(self) -> None:
        from potential.features.potential_pipeline.render.sub_donor_verdict import (
            build_sub_donor_verdict_text,
        )

        state = AnalysisTrackState(
            kind=TrackStateKind.WAITING_DONOR_VERDICT,
            donor_verdict_at=date(2026, 6, 1),
            full_ru="Врач попросил подождать",
            full_uz="Shifokor kutishni so'radi",
        )
        text = build_sub_donor_verdict_text(
            card=_card(track_b=state), state=state, now=date(2026, 5, 12)
        )
        assert "<blockquote expandable>" in text
        assert "Врач попросил подождать" in text
