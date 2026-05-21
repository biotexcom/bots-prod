"""Service-layer Protocols -- consumers depend on these, not concrete classes."""

from __future__ import annotations

from typing import TYPE_CHECKING, Literal, Protocol, runtime_checkable

if TYPE_CHECKING:
    from collections.abc import Sequence
    from datetime import date

    from potential.models.card_data import PotentialCardData
    from potential.models.enums import FilterCategory, SubFilterKind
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
        search_query: str | None = None,
        sub_filter: SubFilterKind | None = None,
    ) -> ListPageData: ...


@runtime_checkable
class CardFetcher(Protocol):
    async def fetch_card(
        self,
        contact_id: int,
        telegram_id: int,
    ) -> PotentialCardData: ...


@runtime_checkable
class FilterCountsReader(Protocol):
    """Service Protocol — implemented by FilterCountsService (Phase S7).

    Lives in services/protocols.py per layered-architecture SKILL §"Protocol
    placement rule": Protocol lives with the consumer. Both ListPageService
    and the filter-menu handlers consume this.
    """

    async def compute_counts(
        self,
        telegram_id: int,
    ) -> dict[FilterCategory, int]: ...


@runtime_checkable
class LLMNormalizer(Protocol):
    """Bilingual phrase normalizer -- structural interface per architecture §14.4.

    Implementations: `ClaudeSonnet46LLMNormalizer` (default). Alternative
    concretes (`OpusNormalizer`, `HaikuNormalizer`) swap in via
    `LLMNormalizerProvider` without touching consumers.
    """

    async def normalize_bilingual(
        self,
        text: str,
        *,
        source_lang: Literal["ru", "uz"],
    ) -> NormalizedResult: ...

    async def normalize_short(
        self,
        text: str,
        *,
        source_lang: Literal["ru", "uz"],
    ) -> NormalizedResult:
        """Phase S11 — list-mode summary normalizer (≤20 chars per language)."""
        ...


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
class PeriodWaitingCompleter(Protocol):
    async def complete_period_waiting(
        self,
        *,
        contact_id: int,
        telegram_id: int,
        previous_waiting_event_id: int,
        period_date: date,
    ) -> int: ...


@runtime_checkable
class CokeStarter(Protocol):
    async def start_coke(
        self,
        *,
        contact_id: int,
        telegram_id: int,
        start_date: date,
    ) -> int: ...


@runtime_checkable
class PeriodReschedule(Protocol):
    async def reschedule_waiting(
        self,
        *,
        contact_id: int,
        telegram_id: int,
        previous_event_id: int,
        new_expected_date: date,
        short_ru: str = "",
        short_uz: str = "",
        full_ru: str = "",
        full_uz: str = "",
    ) -> int: ...


@runtime_checkable
class PeriodCanceller(Protocol):
    async def cancel_waiting_period(
        self,
        *,
        contact_id: int,
        telegram_id: int,
        previous_event_id: int,
        short_ru: str,
        short_uz: str,
        original_lang: Literal["ru", "uz"],
        normalized_by_llm: bool,
        cancel_date: date | None = None,
        full_ru: str = "",
        full_uz: str = "",
    ) -> int: ...


@runtime_checkable
class CokeFinisher(Protocol):
    async def finish_coke(
        self,
        *,
        contact_id: int,
        telegram_id: int,
        previous_event_id: int,
        end_date: date,
    ) -> int: ...


@runtime_checkable
class CokeStopper(Protocol):
    async def stop_coke(
        self,
        *,
        contact_id: int,
        telegram_id: int,
        previous_event_id: int,
        stop_date: date,
        short_ru: str,
        short_uz: str,
        full_ru: str = "",
        full_uz: str = "",
    ) -> int: ...


@runtime_checkable
class CokeExtender(Protocol):
    async def extend_coke(
        self,
        *,
        contact_id: int,
        telegram_id: int,
        previous_event_id: int,
        new_start_date: date,
        short_ru: str = "",
        short_uz: str = "",
        full_ru: str = "",
        full_uz: str = "",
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
        short_ru: str = "",
        short_uz: str = "",
        full_ru: str = "",
        full_uz: str = "",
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
        result_date: date | None = None,
    ) -> int: ...


@runtime_checkable
class AnalysesResultRescheduler(Protocol):
    async def reschedule_result_date(
        self,
        *,
        contact_id: int,
        telegram_id: int,
        previous_event_id: int,
        new_result_date: date,
        short_ru: str = "",
        short_uz: str = "",
        full_ru: str = "",
        full_uz: str = "",
    ) -> int: ...


@runtime_checkable
class AnalysesNoShowCanceller(Protocol):
    async def cancel_analyses_no_show(
        self,
        *,
        contact_id: int,
        telegram_id: int,
        previous_event_id: int,
        cancel_date: date,
        short_ru: str,
        short_uz: str,
        original_lang: Literal["ru", "uz"],
        normalized_by_llm: bool,
        full_ru: str = "",
        full_uz: str = "",
    ) -> int: ...


@runtime_checkable
class TreatmentCompleter(Protocol):
    async def complete_treatment(
        self,
        *,
        contact_id: int,
        telegram_id: int,
        completion_date: date,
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
        verdict_date: date | None = None,
    ) -> int: ...

    async def record_verdict_treatment(
        self,
        *,
        contact_id: int,
        telegram_id: int,
        previous_analysis_event_id: int,
        short_ru: str,
        short_uz: str,
        original_lang: Literal["ru", "uz"],
        normalized_by_llm: bool,
        treatment_end_date: date,
        full_ru: str = "",
        full_uz: str = "",
    ) -> tuple[int, int]: ...

    async def record_verdict_rejected(
        self,
        *,
        contact_id: int,
        telegram_id: int,
        previous_event_id: int,
        short_ru: str,
        short_uz: str,
        original_lang: Literal["ru", "uz"],
        normalized_by_llm: bool,
        full_ru: str = "",
        full_uz: str = "",
    ) -> tuple[int, int]: ...


@runtime_checkable
class TreatmentProlonger(Protocol):
    async def prolong_treatment(
        self,
        *,
        contact_id: int,
        telegram_id: int,
        previous_event_id: int,
        short_ru: str,
        short_uz: str,
        original_lang: Literal["ru", "uz"],
        normalized_by_llm: bool,
        new_end_date: date,
        full_ru: str = "",
        full_uz: str = "",
    ) -> int: ...


@runtime_checkable
class TreatmentRescheduler(Protocol):
    async def reschedule_treatment(
        self,
        *,
        contact_id: int,
        telegram_id: int,
        previous_event_id: int,
        new_end_date: date,
        short_ru: str = "",
        short_uz: str = "",
        full_ru: str = "",
        full_uz: str = "",
    ) -> int: ...


@runtime_checkable
class TreatmentCanceller(Protocol):
    async def cancel_treatment_not_treated(
        self,
        *,
        contact_id: int,
        telegram_id: int,
        previous_event_id: int,
        short_ru: str,
        short_uz: str,
        original_lang: Literal["ru", "uz"],
        normalized_by_llm: bool,
        full_ru: str = "",
        full_uz: str = "",
    ) -> int: ...


# ---- Phase S15a Track B donor-verdict Protocol ----


@runtime_checkable
class DonorVerdictRecorder(Protocol):
    async def record_donor_verdict(
        self,
        *,
        contact_id: int,
        telegram_id: int,
        previous_event_id: int,
        verdict: Literal["ok", "rejected"],
        donor_expected_at: date,
        short_ru: str = "",
        short_uz: str = "",
        original_lang: str = "",
        normalized_by_llm: bool = False,
        full_ru: str = "",
        full_uz: str = "",
    ) -> int: ...


# ---- Phase S15b program-choice Protocol ----


@runtime_checkable
class ProgramTypeSetter(Protocol):
    """Service surface for the program-choice handler. Upsert semantics —
    overwrites with new value, returns False if already the same."""

    async def set_program_type(
        self,
        *,
        contact_id: int,
        telegram_id: int,
        program_type: str,
    ) -> bool: ...


# ---- Doctor scheduling + global-stop Protocols ----


@runtime_checkable
class Doctor1stScheduler(Protocol):
    """Schedule a first doctor appointment — returns the event ID."""

    async def save_doctor_1st_appointment(
        self,
        *,
        contact_id: int,
        telegram_id: int,
        scheduled_date: date,
    ) -> int: ...


@runtime_checkable
class Doctor2ndScheduler(Protocol):
    """Schedule a second doctor visit — returns the event ID."""

    async def save_doctor_2nd_appointment(
        self,
        *,
        contact_id: int,
        telegram_id: int,
        scheduled_date: date,
    ) -> int: ...


@runtime_checkable
class GlobalStopExecutor(Protocol):
    """Atomic doctor-rejection stop — writes ANALYSIS_RESULT + CONTACT_REJECTED
    + force-close events for all active tracks.

    Returns list of all written event IDs.
    """

    async def global_stop_on_doctor_rejection(
        self,
        *,
        contact_id: int,
        telegram_id: int,
        rejection_date: date,
        short_ru: str,
        short_uz: str,
        full_ru: str,
        full_uz: str,
        doctor_event_id: int,
        card: PotentialCardData,
    ) -> list[int]: ...


# ---- Phase S6 Phase 2 Track C service Protocols (one per use-case, ISP) ----


@runtime_checkable
class OtherSaver(Protocol):
    async def save_waiting_other(
        self,
        *,
        contact_id: int,
        telegram_id: int,
        short_ru: str,
        short_uz: str,
        original_lang: Literal["ru", "uz"],
        normalized_by_llm: bool,
        end_date: date,
        full_ru: str = "",
        full_uz: str = "",
    ) -> int: ...


@runtime_checkable
class OtherCompleter(Protocol):
    async def complete_other(
        self,
        *,
        contact_id: int,
        telegram_id: int,
        previous_event_id: int,
        completion_date: date | None = None,
    ) -> int: ...


@runtime_checkable
class OtherRescheduler(Protocol):
    async def reschedule_other(
        self,
        *,
        contact_id: int,
        telegram_id: int,
        previous_event_id: int,
        new_end_date: date,
        short_ru: str = "",
        short_uz: str = "",
        full_ru: str = "",
        full_uz: str = "",
    ) -> int: ...


@runtime_checkable
class OtherCanceller(Protocol):
    async def cancel_other(
        self,
        *,
        contact_id: int,
        telegram_id: int,
        previous_event_id: int,
        short_ru: str,
        short_uz: str,
        original_lang: Literal["ru", "uz"],
        normalized_by_llm: bool,
        cancel_date: date | None = None,
        full_ru: str = "",
        full_uz: str = "",
    ) -> int: ...


# ---- Phase S6 Phase 6 finale (Ветка A — joined-program branch) ----


@runtime_checkable
class ProgramJoinedMarker(Protocol):
    """FinaleService.mark_joined_program — atomic event + status='in_program' write.

    Phase S6 Phase 6: handlers depend on this Protocol slice (NOT the concrete
    `FinaleService`) so the call site stays framework-free and the test mocks
    stay narrow. The single method covers the [✅ Попала в программу] click.
    """

    async def mark_joined_program(
        self,
        *,
        contact_id: int,
        telegram_id: int,
        previous_coke_event_id: int,
        previous_analysis_event_id: int,
        joined_date: date | None = None,
    ) -> int: ...


# ---- Phase S6 Phase 9 callback flow ----


@runtime_checkable
class QueueReturner(Protocol):
    """ReturnToQueueService — atomic event + contact-fields write."""

    async def return_to_queue(
        self,
        *,
        contact_id: int,
        telegram_id: int,
        reason_code: str,
        short_ru: str,
        short_uz: str,
        original_lang: Literal["ru", "uz"],
        normalized_by_llm: bool,
        previous_event_id: int | None,
        full_ru: str = "",
        full_uz: str = "",
    ) -> int: ...


# ---- Phase S6 Phase 7 finale (not-joined branch) ----


@runtime_checkable
class NotJoinedMarker(Protocol):
    """FinaleService.mark_not_joined_program — single-event write.

    `contacts.status` is NOT modified (per `final-flow.md` Ветка B): only the
    `CONTACT_NOT_JOINED_PROGRAM` event is appended. Card stays NORMAL —
    trainee can start a new cycle. Event folds as `flight_phase="not_flown"`
    in Track D.
    """

    async def mark_not_joined_program(
        self,
        *,
        contact_id: int,
        telegram_id: int,
        short_ru: str,
        short_uz: str,
        original_lang: Literal["ru", "uz"],
        normalized_by_llm: bool,
        full_ru: str = "",
        full_uz: str = "",
    ) -> int: ...


# ---- Phase S6 Phase 8 archive flow ----


@runtime_checkable
class ContactArchiver(Protocol):
    """ArchiveService.archive_contact — atomic event + status flip + trash copy.

    Phase S6 Phase 8: handlers depend on this Protocol slice (NOT the concrete
    `ArchiveService`) so the call site stays framework-free and tests stay
    narrow. The single method covers every entry point of the
    `[🗑 В архив]` flow (auto-criteria, doctor-reject reuse, manager-custom).
    `criteria_matched` typed as `Sequence[str]` (read-only contract; the
    service materializes it via `list(...)` for JSONB persistence).
    """

    async def archive_contact(
        self,
        *,
        contact_id: int,
        telegram_id: int,
        reason_code: str,
        short_ru: str,
        short_uz: str,
        criteria_matched: Sequence[str],
        original_lang: Literal["ru", "uz"],
        normalized_by_llm: bool,
        full_ru: str = "",
        full_uz: str = "",
    ) -> int: ...


# ---- Phase S16a Track D service Protocols ----


@runtime_checkable
class DifInjector(Protocol):
    async def mark_dif_injected(
        self,
        *,
        contact_id: int,
        telegram_id: int,
        dif_date: date,
        previous_coke_event_id: int | None,
    ) -> int: ...


@runtime_checkable
class DifSkipper(Protocol):
    async def mark_dif_skipped(
        self,
        *,
        contact_id: int,
        telegram_id: int,
        short_ru: str,
        short_uz: str,
        original_lang: str,
        normalized_by_llm: bool,
        skip_date: date | None = None,
        full_ru: str = "",
        full_uz: str = "",
    ) -> int: ...


@runtime_checkable
class DifRescheduler(Protocol):
    async def reschedule_dif(
        self,
        *,
        contact_id: int,
        telegram_id: int,
        new_date: date,
        short_ru: str = "",
        short_uz: str = "",
        full_ru: str = "",
        full_uz: str = "",
    ) -> int: ...


@runtime_checkable
class FlownMarker(Protocol):
    async def mark_flown(
        self,
        *,
        contact_id: int,
        telegram_id: int,
        flight_date: date,
        previous_coke_event_id: int | None,
    ) -> int: ...


@runtime_checkable
class NotFlownMarker(Protocol):
    async def mark_not_flown(
        self,
        *,
        contact_id: int,
        telegram_id: int,
        short_ru: str,
        short_uz: str,
        original_lang: str,
        normalized_by_llm: bool,
        not_flown_date: date | None = None,
        full_ru: str = "",
        full_uz: str = "",
    ) -> int: ...


@runtime_checkable
class FlightRescheduler(Protocol):
    async def reschedule_flight(
        self,
        *,
        contact_id: int,
        telegram_id: int,
        new_date: date,
        short_ru: str = "",
        short_uz: str = "",
        full_ru: str = "",
        full_uz: str = "",
    ) -> int: ...
