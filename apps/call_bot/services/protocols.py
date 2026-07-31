"""Service protocols — ISP-split by consumer use-case."""

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    import asyncpg

    from apps.call_bot.models.batch_result import BatchResult
    from apps.call_bot.models.call_state import ContactState
    from apps.call_bot.models.card_data import CardData
    from apps.call_bot.models.enums import BloodType, City
    from apps.call_bot.models.form_data import FormData
    from apps.call_bot.models.refresh_result import RefreshResult
    from apps.call_bot.models.unitalk import HistoryCallEntry
    from apps.call_bot.services.contact_form_service import PhoneUpdate
    from apps.call_bot.services.manual_add_service import CreateOutcome
    from libs.models.qa_surface import QaSurface


@runtime_checkable
class CallInitiator(Protocol):
    """Contact card — initiate phone call via Unitalk."""

    async def direct_call(self, *, sip: str, number: str, meta: str) -> None: ...


@runtime_checkable
class CallHistoryReader(Protocol):
    """Refresh button — check call status via Unitalk History API."""

    async def get_call_history(
        self,
        *,
        phone: str,
        date_from: str,
        date_to: str,
    ) -> list[HistoryCallEntry]: ...


@runtime_checkable
class BatchFetcher(Protocol):
    """Batch list — fetch contact batch + reconciliation."""

    async def get_batch(
        self,
        telegram_id: int,
        last_contact_id: int | None,
    ) -> BatchResult: ...

    async def resume_batch(self, telegram_id: int) -> BatchResult | None: ...

    async def release_and_get_batch(
        self,
        telegram_id: int,
        last_contact_id: int | None,
    ) -> BatchResult: ...

    async def load_batch(
        self,
        telegram_id: int,
        last_contact_id: int | None,
    ) -> BatchResult: ...

    async def calc_start_position(
        self,
        manager_index: int,
        manager_count: int,
    ) -> int: ...


@runtime_checkable
class CardDataFetcher(Protocol):
    """Trainee card — fetch all data needed for card rendering."""

    async def get_card_data(self, telegram_id: int, contact_id: int) -> CardData: ...


@runtime_checkable
class DispositionApplier(Protocol):
    """Disposition handler — apply disposition after call result."""

    async def apply_disposition(
        self,
        contact_id: int,
        disposition: str,
        telegram_id: int,
        unitalk_state: str,
        seconds_talk: int,
        cause: int | None,
    ) -> None: ...


@runtime_checkable
class PipelineRecorder(Protocol):
    """Disposition + webapp create — write pipeline event + marker in a txn."""

    async def record_on_conn(
        self,
        conn: asyncpg.Connection,
        *,
        contact_id: int,
        disposition: str,
        telegram_id: int,
        source: str,
    ) -> int: ...


@runtime_checkable
class ContactCaller(Protocol):
    """Contact card — initiate phone call."""

    async def call(
        self,
        telegram_id: int,
        contact_id: int,
        phone: str,
    ) -> ContactState: ...


@runtime_checkable
class CallHistoryRefresher(Protocol):
    """Contact card — check call result via History API."""

    async def refresh(
        self,
        telegram_id: int,
        contact_id: int,
    ) -> RefreshResult: ...


@runtime_checkable
class FormReader(Protocol):
    """Webapp form — read form data for a contact."""

    async def get_form(self, contact_id: int, *, telegram_id: int) -> FormData: ...


@runtime_checkable
class PageDataReader(Protocol):
    """Webapp page — read form data for embedding (no auth check)."""

    async def get_page_data(self, contact_id: int) -> FormData: ...


@runtime_checkable
class FormWriter(Protocol):
    """Webapp form — update form data for a contact."""

    async def update_form(  # noqa: PLR0913
        self,
        contact_id: int,
        *,
        telegram_id: int,
        name: str | None,
        city: City | None,
        age: int | None,
        height: int | None,
        weight: int | None,
        children_count: int | None,
        cesarean_count: int | None,
        blood_type: BloodType | None,
        phones: list[PhoneUpdate],
    ) -> None: ...


@runtime_checkable
class ContactCreator(Protocol):
    """Webapp — save the Mini App form: adopt an existing card, or insert one."""

    async def create_contact(  # noqa: PLR0913
        self,
        *,
        telegram_id: int,
        name: str,
        city: City | None = None,
        age: int | None = None,
        height: int | None = None,
        weight: int | None = None,
        children_count: int | None = None,
        cesarean_count: int | None = None,
        blood_type: BloodType | None = None,
        phones: list[PhoneUpdate],
    ) -> CreateOutcome: ...


@runtime_checkable
class QATabHandler(Protocol):
    """Tab coordinator delegates Q&A enter/exit to this Protocol."""

    async def enter(self, telegram_id: int) -> QaSurface: ...

    async def cleanup(self, telegram_id: int) -> list[int]: ...

    async def stop_all(self) -> None: ...
