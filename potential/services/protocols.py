"""Service-layer Protocols -- consumers depend on these, not concrete classes."""

from __future__ import annotations

from typing import TYPE_CHECKING, Literal, Protocol, runtime_checkable

if TYPE_CHECKING:
    from datetime import date

    from potential.models.card_data import PotentialCardData
    from potential.models.enums import FilterCategory
    from potential.models.list_page import ListPageData
    from potential.models.llm import NormalizedResult


@runtime_checkable
class ListPageFetcher(Protocol):
    async def fetch_page(
        self,
        telegram_id: int,
        *,
        filter_: FilterCategory | None,
        page: int,
    ) -> ListPageData: ...


@runtime_checkable
class CardFetcher(Protocol):
    async def fetch_card(
        self,
        contact_id: int,
        telegram_id: int,
    ) -> PotentialCardData: ...


@runtime_checkable
class LLMNormalizer(Protocol):
    """Bilingual phrase normalizer -- structural interface per architecture §14.4.

    Implementations: `GeminiLLMNormalizer` (default, Flash-Lite). Future
    fallbacks (`FullFlashLLMNormalizer`, `ClaudeHaikuLLMNormalizer`) swap in
    via `LLMNormalizerProvider` without touching consumers.
    """

    async def normalize_bilingual(
        self,
        text: str,
        *,
        source_lang: Literal["ru", "uz"],
    ) -> NormalizedResult: ...


# ---- Phase S4 Track A service Protocols (one per use-case, ISP) ----


@runtime_checkable
class PeriodWaitingSaver(Protocol):
    async def save_waiting_period(
        self,
        *,
        contact_id: int,
        telegram_id: int,
        expected_date: date,
    ) -> int: ...


@runtime_checkable
class CokeStartTransition(Protocol):
    async def start_coke_from_waiting(
        self,
        *,
        contact_id: int,
        telegram_id: int,
        previous_waiting_event_id: int,
        start_date: date,
    ) -> tuple[int, int]: ...


@runtime_checkable
class PeriodReschedule(Protocol):
    async def reschedule_waiting(
        self,
        *,
        contact_id: int,
        telegram_id: int,
        previous_event_id: int,
        new_expected_date: date,
    ) -> int: ...


@runtime_checkable
class PeriodCanceller(Protocol):
    async def cancel_waiting_period(
        self,
        *,
        contact_id: int,
        telegram_id: int,
        previous_event_id: int,
        reason_ru: str,
        reason_uz: str,
        original_lang: str,
        normalized_by_llm: bool,
    ) -> int: ...


@runtime_checkable
class CokeFinisher(Protocol):
    async def finish_coke(
        self,
        *,
        contact_id: int,
        telegram_id: int,
        previous_event_id: int,
    ) -> int: ...


@runtime_checkable
class CokeStopper(Protocol):
    async def stop_coke(
        self,
        *,
        contact_id: int,
        telegram_id: int,
        previous_event_id: int,
        reason_ru: str,
        reason_uz: str,
        original_lang: str,
        normalized_by_llm: bool,
    ) -> int: ...


# ---- Phase S5 Track B service Protocols (one per use-case, ISP) ----


@runtime_checkable
class AnalysesAppointmentSaver(Protocol):
    async def save_analyses_appointment(
        self,
        *,
        contact_id: int,
        telegram_id: int,
        appointment_date: date,
        is_retake: bool,
        previous_treatment_event_id: int | None = None,
    ) -> int: ...


@runtime_checkable
class AnalysesRescheduler(Protocol):
    async def reschedule_analyses(
        self,
        *,
        contact_id: int,
        telegram_id: int,
        previous_event_id: int,
        new_appointment_date: date,
    ) -> int: ...


@runtime_checkable
class AnalysisSubmissionMarker(Protocol):
    async def mark_analysis_submitted(
        self,
        *,
        contact_id: int,
        telegram_id: int,
        previous_event_id: int,
        submitted_at: date,
    ) -> int: ...


@runtime_checkable
class AnalysesNoShowCanceller(Protocol):
    async def cancel_analyses_no_show(
        self,
        *,
        contact_id: int,
        telegram_id: int,
        previous_event_id: int,
        reason_ru: str,
        reason_uz: str,
        original_lang: str,
        normalized_by_llm: bool,
    ) -> int: ...


@runtime_checkable
class AnalysisVerdictRecorder(Protocol):
    """Three verdict methods on one Protocol -- trainee's verdict screen has
    three coupled buttons ([✅ Всё ок], [🤒 Лечение], [🔴 Не подходит]);
    handlers for those three buttons share one DI resolver.
    """

    async def record_verdict_ok(
        self,
        *,
        contact_id: int,
        telegram_id: int,
        previous_event_id: int,
    ) -> int: ...

    async def record_verdict_treatment(
        self,
        *,
        contact_id: int,
        telegram_id: int,
        previous_analysis_event_id: int,
        doctor_note_ru: str,
        doctor_note_uz: str,
        original_lang: str,
        normalized_by_llm: bool,
        treatment_end_date: date,
    ) -> tuple[int, int]: ...

    async def record_verdict_rejected(
        self,
        *,
        contact_id: int,
        telegram_id: int,
        previous_event_id: int,
        doctor_reason_ru: str,
        doctor_reason_uz: str,
        original_lang: str,
        normalized_by_llm: bool,
    ) -> tuple[int, int]: ...


@runtime_checkable
class TreatmentProlonger(Protocol):
    async def prolong_treatment(
        self,
        *,
        contact_id: int,
        telegram_id: int,
        previous_event_id: int,
        added_description_ru: str,
        added_description_uz: str,
        original_lang: str,
        normalized_by_llm: bool,
        new_end_date: date,
    ) -> int: ...


@runtime_checkable
class TreatmentCanceller(Protocol):
    async def cancel_treatment_not_treated(
        self,
        *,
        contact_id: int,
        telegram_id: int,
        previous_event_id: int,
        reason_ru: str,
        reason_uz: str,
        original_lang: str,
        normalized_by_llm: bool,
    ) -> int: ...
