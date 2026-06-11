"""AnalysisService unit tests -- exact payload-shape assertions per method."""

from __future__ import annotations

from datetime import date
from unittest.mock import AsyncMock

import pytest

from potential.models.enums import EventType, ReasonCode
from potential.services.analysis_service import AnalysisService


@pytest.fixture
def writer() -> AsyncMock:
    m = AsyncMock()
    m.append = AsyncMock(return_value=42)
    return m


@pytest.fixture
def bulk() -> AsyncMock:
    m = AsyncMock()
    m.append_many = AsyncMock(return_value=[42, 43])
    return m


@pytest.fixture
def program_type_writer() -> AsyncMock:
    m = AsyncMock()
    m.set_program_type = AsyncMock(return_value=True)
    return m


@pytest.fixture
def service(
    writer: AsyncMock,
    bulk: AsyncMock,
    program_type_writer: AsyncMock,
) -> AnalysisService:
    return AnalysisService(
        writer=writer,
        bulk=bulk,
        program_type_writer=program_type_writer,
    )


async def test_save_analyses_appointment_initial(
    service: AnalysisService,
    writer: AsyncMock,
) -> None:
    eid = await service.save_analyses_appointment(
        contact_id=1,
        telegram_id=100,
        appointment_date=date(2026, 4, 22),
        is_retake=False,
    )
    assert eid == 42
    writer.append.assert_awaited_once_with(
        contact_id=1,
        event_type=EventType.ACTION_SCHEDULED,
        payload={
            "kind": "analysis",
            "appointment_date": "2026-04-22",
            "is_retake": False,
        },
        created_by=100,
    )


async def test_save_analyses_appointment_retake_with_treatment_ref(
    service: AnalysisService,
    writer: AsyncMock,
) -> None:
    eid = await service.save_analyses_appointment(
        contact_id=1,
        telegram_id=100,
        appointment_date=date(2026, 5, 5),
        is_retake=True,
        previous_treatment_event_id=12,
    )
    assert eid == 42
    writer.append.assert_awaited_once_with(
        contact_id=1,
        event_type=EventType.ACTION_SCHEDULED,
        payload={
            "kind": "analysis",
            "appointment_date": "2026-05-05",
            "is_retake": True,
            "previous_treatment_event_id": 12,
        },
        created_by=100,
    )


async def test_save_retake_without_previous_treatment_event_id_omits_field(
    service: AnalysisService,
    writer: AsyncMock,
) -> None:
    await service.save_analyses_appointment(
        contact_id=1,
        telegram_id=100,
        appointment_date=date(2026, 5, 5),
        is_retake=True,
    )
    payload = writer.append.await_args.kwargs["payload"]
    assert "previous_treatment_event_id" not in payload


async def test_reschedule_analyses(
    service: AnalysisService,
    writer: AsyncMock,
) -> None:
    eid = await service.reschedule_analyses(
        contact_id=1,
        telegram_id=100,
        previous_event_id=7,
        new_appointment_date=date(2026, 4, 25),
    )
    assert eid == 42
    writer.append.assert_awaited_once_with(
        contact_id=1,
        event_type=EventType.ACTION_EXTENDED,
        payload={
            "previous_event_id": 7,
            "new_appointment_date": "2026-04-25",
            "full_ru": "",
            "full_uz": "",
        },
        created_by=100,
    )


async def test_mark_analysis_submitted(
    service: AnalysisService,
    writer: AsyncMock,
) -> None:
    eid = await service.mark_analysis_submitted(
        contact_id=1,
        telegram_id=100,
        previous_event_id=7,
        submitted_at=date(2026, 4, 18),
        result_date=date(2026, 4, 25),
    )
    assert eid == 42
    writer.append.assert_awaited_once_with(
        contact_id=1,
        event_type=EventType.ANALYSIS_SUBMITTED,
        payload={
            "previous_event_id": 7,
            "submitted_at": "2026-04-18",
            "result_date": "2026-04-25",
        },
        created_by=100,
    )


async def test_cancel_analyses_no_show(
    service: AnalysisService,
    writer: AsyncMock,
) -> None:
    eid = await service.cancel_analyses_no_show(
        contact_id=1,
        telegram_id=100,
        previous_event_id=7,
        cancel_date=date(2026, 6, 15),
        original_lang="uz",
        normalized_by_llm=True,
        full_ru="не отвечает",
        full_uz="javob bermayapti",
    )
    assert eid == 42
    writer.append.assert_awaited_once_with(
        contact_id=1,
        event_type=EventType.ACTION_CANCELLED,
        payload={
            "previous_event_id": 7,
            "reason_code": ReasonCode.NO_SHOW.value,
            "cancel_date": "2026-06-15",
            "full_ru": "не отвечает",
            "full_uz": "javob bermayapti",
            "original_lang": "uz",
            "normalized_by_llm": True,
        },
        created_by=100,
    )


async def test_record_verdict_ok(
    service: AnalysisService,
    writer: AsyncMock,
) -> None:
    eid = await service.record_verdict_ok(
        contact_id=1,
        telegram_id=100,
        previous_event_id=8,
    )
    assert eid == 42
    writer.append.assert_awaited_once_with(
        contact_id=1,
        event_type=EventType.ANALYSIS_RESULT,
        payload={
            "previous_event_id": 8,
            "verdict": "ok",
        },
        created_by=100,
    )


async def test_mark_analysis_submitted_without_result_date(
    service: AnalysisService,
    writer: AsyncMock,
) -> None:
    await service.mark_analysis_submitted(
        contact_id=1,
        telegram_id=100,
        previous_event_id=7,
        submitted_at=date(2026, 4, 18),
    )
    payload = writer.append.await_args.kwargs["payload"]
    assert "result_date" not in payload
    assert payload["submitted_at"] == "2026-04-18"


async def test_record_verdict_ok_with_date(
    service: AnalysisService,
    writer: AsyncMock,
) -> None:
    await service.record_verdict_ok(
        contact_id=1,
        telegram_id=100,
        previous_event_id=8,
        verdict_date=date(2026, 5, 10),
    )
    payload = writer.append.await_args.kwargs["payload"]
    assert payload["verdict_date"] == "2026-05-10"
    assert payload["verdict"] == "ok"


async def test_record_verdict_treatment_writes_two_events_in_order(
    service: AnalysisService,
    bulk: AsyncMock,
) -> None:
    """PM-S5-2: ANALYSIS_RESULT MUST come BEFORE ACTION_SCHEDULED(treatment)."""
    ids = await service.record_verdict_treatment(
        contact_id=1,
        telegram_id=100,
        previous_analysis_event_id=8,
        original_lang="ru",
        normalized_by_llm=True,
        treatment_end_date=date(2026, 5, 2),
        full_ru="гонорея",
        full_uz="gonoreya",
    )
    assert ids == (42, 43)
    bulk.append_many.assert_awaited_once_with(
        [
            {
                "contact_id": 1,
                "event_type": EventType.ANALYSIS_RESULT.value,
                "payload": {
                    "previous_event_id": 8,
                    "verdict": "treatment_needed",
                    "full_ru": "гонорея",
                    "full_uz": "gonoreya",
                    "original_lang": "ru",
                    "normalized_by_llm": True,
                },
                "created_by": 100,
            },
            {
                "contact_id": 1,
                "event_type": EventType.ACTION_SCHEDULED.value,
                "payload": {
                    "kind": "treatment",
                    "full_ru": "гонорея",
                    "full_uz": "gonoreya",
                    "end_date": "2026-05-02",
                    "original_lang": "ru",
                    "normalized_by_llm": True,
                },
                "created_by": 100,
            },
        ],
    )


async def test_record_verdict_rejected_writes_two_events_in_order(
    service: AnalysisService,
    bulk: AsyncMock,
) -> None:
    """PM-S5-2: ANALYSIS_RESULT MUST come BEFORE CONTACT_REJECTED."""
    ids = await service.record_verdict_rejected(
        contact_id=1,
        telegram_id=100,
        previous_event_id=8,
        original_lang="ru",
        normalized_by_llm=True,
        full_ru="бесплодие 2 степени",
        full_uz="bepushtlik 2-darajasi",
    )
    assert ids == (42, 43)
    bulk.append_many.assert_awaited_once_with(
        [
            {
                "contact_id": 1,
                "event_type": EventType.ANALYSIS_RESULT.value,
                "payload": {
                    "previous_event_id": 8,
                    "verdict": "rejected",
                    "full_ru": "бесплодие 2 степени",
                    "full_uz": "bepushtlik 2-darajasi",
                    "original_lang": "ru",
                    "normalized_by_llm": True,
                },
                "created_by": 100,
            },
            {
                "contact_id": 1,
                "event_type": EventType.CONTACT_REJECTED.value,
                "payload": {
                    "reason_code": ReasonCode.DOCTOR_REJECT.value,
                    "full_ru": "бесплодие 2 степени",
                    "full_uz": "bepushtlik 2-darajasi",
                    "original_lang": "ru",
                    "normalized_by_llm": True,
                },
                "created_by": 100,
            },
        ],
    )


async def test_prolong_treatment(
    service: AnalysisService,
    writer: AsyncMock,
) -> None:
    eid = await service.prolong_treatment(
        contact_id=1,
        telegram_id=100,
        previous_event_id=10,
        original_lang="uz",
        normalized_by_llm=True,
        new_end_date=date(2026, 5, 15),
        full_ru="ещё неделя",
        full_uz="yana 1 hafta",
    )
    assert eid == 42
    writer.append.assert_awaited_once_with(
        contact_id=1,
        event_type=EventType.ACTION_EXTENDED,
        payload={
            "previous_event_id": 10,
            "new_end_date": "2026-05-15",
            "full_ru": "ещё неделя",
            "full_uz": "yana 1 hafta",
            "original_lang": "uz",
            "normalized_by_llm": True,
        },
        created_by=100,
    )


async def test_cancel_treatment_not_treated(
    service: AnalysisService,
    writer: AsyncMock,
) -> None:
    eid = await service.cancel_treatment_not_treated(
        contact_id=1,
        telegram_id=100,
        previous_event_id=10,
        cancel_date=date(2026, 6, 15),
        original_lang="ru",
        normalized_by_llm=False,
        full_ru="не пошла в аптеку",
        full_uz="dorixonaga bormagan",
    )
    assert eid == 42
    writer.append.assert_awaited_once_with(
        contact_id=1,
        event_type=EventType.ACTION_CANCELLED,
        payload={
            "previous_event_id": 10,
            "reason_code": ReasonCode.NOT_TREATED.value,
            "cancel_date": "2026-06-15",
            "full_ru": "не пошла в аптеку",
            "full_uz": "dorixonaga bormagan",
            "original_lang": "ru",
            "normalized_by_llm": False,
        },
        created_by=100,
    )


async def test_save_uses_caller_provided_date_not_business_today(
    service: AnalysisService,
    writer: AsyncMock,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """PM-S5-8: service blindly isoformats the arg-provided date.

    The TZ contract is the caller's responsibility (must pass business_today()
    for "today" defaults). Service does not derive dates from business_today.
    """
    import libs.common.timezone

    monkeypatch.setattr(
        libs.common.timezone, "business_today", lambda: date(2026, 1, 1)
    )
    await service.save_analyses_appointment(
        contact_id=1,
        telegram_id=100,
        appointment_date=date(2026, 7, 15),
        is_retake=False,
    )
    payload = writer.append.await_args.kwargs["payload"]
    # Stored value matches arg, ignoring patched business_today.
    assert payload["appointment_date"] == "2026-07-15"


async def test_set_program_type_calls_writer_and_logs(
    service: AnalysisService,
    program_type_writer: AsyncMock,
) -> None:
    program_type_writer.set_program_type = AsyncMock(return_value=True)
    updated = await service.set_program_type(
        contact_id=42,
        telegram_id=99,
        program_type="surrogate_donor",
    )
    assert updated is True
    program_type_writer.set_program_type.assert_awaited_once_with(
        42,
        "surrogate_donor",
    )


async def test_set_program_type_returns_false_when_already_set(
    service: AnalysisService,
    program_type_writer: AsyncMock,
) -> None:
    program_type_writer.set_program_type = AsyncMock(return_value=False)
    updated = await service.set_program_type(
        contact_id=42,
        telegram_id=99,
        program_type="surrogate",
    )
    assert updated is False


async def test_set_program_type_rejects_invalid_value(
    service: AnalysisService,
    program_type_writer: AsyncMock,
) -> None:
    with pytest.raises(ValueError):
        await service.set_program_type(
            contact_id=42,
            telegram_id=99,
            program_type="invalid",
        )
    program_type_writer.set_program_type.assert_not_awaited()


@pytest.mark.parametrize("stage", ["doctor_1st", "doctor_2nd"])
async def test_reschedule_doctor_writes_action_extended(
    service: AnalysisService,
    writer: AsyncMock,
    stage: str,
) -> None:
    eid = await service.reschedule_doctor(
        contact_id=7,
        telegram_id=9,
        previous_event_id=5,
        new_scheduled_date=date(2026, 6, 20),
        stage=stage,  # type: ignore[arg-type]
        full_ru="Заболела",
        full_uz="Kasal bo'ldi",
    )
    assert eid == 42
    # Payload carries NO stage — folds chain by previous_event_id alone.
    writer.append.assert_awaited_once_with(
        contact_id=7,
        event_type=EventType.ACTION_EXTENDED,
        payload={
            "previous_event_id": 5,
            "new_scheduled_date": "2026-06-20",
            "full_ru": "Заболела",
            "full_uz": "Kasal bo'ldi",
        },
        created_by=9,
    )
