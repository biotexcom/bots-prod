"""S55 bugfix 6 — doctor rejection uses NOT_TREATED + preserves expandable."""

from __future__ import annotations

from datetime import UTC, date, datetime
from typing import cast
from unittest.mock import AsyncMock

import pytest

from call_bot.models.contact import Contact
from call_bot.models.enums import ContactStatus
from potential.models.card_data import PotentialCardData
from potential.models.enums import (
    ReasonCode,
    TrackBStageKind,
    TrackStateKind,
)
from potential.models.track_state import (
    AnalysisTrackState,
    CokeState,
    OtherTrackState,
    PeriodState,
)
from potential.models.treatment_state import TreatmentState
from potential.services.analysis_service import AnalysisService

_NOW = datetime(2026, 5, 27, tzinfo=UTC)


def _make_card(treatment: TreatmentState) -> PotentialCardData:
    return PotentialCardData(
        contact=Contact(
            id=1,
            name="Test",
            status=ContactStatus.HOT,
            created_at=_NOW,
            updated_at=_NOW,
        ),
        phones=[],
        events=[],
        period=PeriodState(),
        coke=CokeState(),
        track_b=AnalysisTrackState(kind=TrackStateKind.TREATMENT_ACTIVE),
        track_c=OtherTrackState(),
        treatment=treatment,
    )


class TestDoctorRejectionTreatment:
    @pytest.fixture
    def service(self) -> AnalysisService:
        return AnalysisService(
            writer=AsyncMock(),
            bulk=AsyncMock(),
            program_type_writer=AsyncMock(),
        )

    async def test_rejection_uses_not_treated(self, service: AnalysisService) -> None:
        card = _make_card(
            TreatmentState(
                kind=TrackBStageKind.ACTIVE,
                treatment_end_date=date(2026, 6, 1),
                full_ru="Антибиотики 7 дней",
                full_uz="Antibiotik 7 kun",
            )
        )
        bulk_mock = cast(AsyncMock, service._bulk)
        bulk_mock.append_many.return_value = [1, 2, 3]

        await service.global_stop_on_doctor_rejection(
            contact_id=1,
            telegram_id=42,
            rejection_date=date(2026, 5, 27),
            full_ru="ИМТ слишком высокий",
            full_uz="TVI juda baland",
            doctor_event_id=10,
            card=card,
        )

        events = bulk_mock.append_many.call_args[0][0]
        treatment_event = next(
            e
            for e in events
            if e.get("payload", {}).get("reason_code")
            in ("not_treated", "treatment_completed")
        )
        assert treatment_event["payload"]["reason_code"] == ReasonCode.NOT_TREATED.value
        assert treatment_event["payload"]["full_ru"] == "Антибиотики 7 дней"
        assert treatment_event["payload"]["full_uz"] == "Antibiotik 7 kun"

    async def test_rejection_no_treatment_no_treatment_event(
        self, service: AnalysisService
    ) -> None:
        card = _make_card(TreatmentState(kind=TrackBStageKind.EMPTY))
        bulk_mock = cast(AsyncMock, service._bulk)
        bulk_mock.append_many.return_value = [1, 2]

        await service.global_stop_on_doctor_rejection(
            contact_id=1,
            telegram_id=42,
            rejection_date=date(2026, 5, 27),
            full_ru="ИМТ",
            full_uz="TVI",
            doctor_event_id=10,
            card=card,
        )

        events = bulk_mock.append_many.call_args[0][0]
        reason_codes = [e["payload"].get("reason_code") for e in events]
        assert "not_treated" not in reason_codes
        assert "treatment_completed" not in reason_codes
