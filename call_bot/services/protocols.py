"""Service protocols — ISP-split by consumer use-case."""

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from aiogram import Bot

    from call_bot.models.contact import Contact
    from call_bot.services.results import ImportResult
    from call_bot.services.webhook_result_store import CallResult
    from call_bot.webhook.models import HistoryCallEntry
    from libs.ocr.models import PassportOcrResult


@runtime_checkable
class CallInitiator(Protocol):
    """Contact card — initiate phone call via Unitalk."""

    async def direct_call(self, *, sip: str, number: str, meta: str) -> None: ...


@runtime_checkable
class BatchFetcher(Protocol):
    """Batch list getter — fetch contact batch for manager."""

    async def get_batch(self, last_contact_id: int | None) -> list[Contact]: ...
    async def calc_start_position(
        self, manager_index: int, manager_count: int
    ) -> int: ...


@runtime_checkable
class CsvImporter(Protocol):
    """Topic upload handler — import CSV file."""

    async def import_csv(self, content: bytes) -> ImportResult: ...


@runtime_checkable
class WebhookResultWriter(Protocol):
    """Webhook handler + poller — store and check call results."""

    async def store_result(
        self,
        telegram_id: int,
        contact_id: int,
        unitalk_state: str,
        seconds_talk: int,
    ) -> None: ...

    async def has_result(self, telegram_id: int, contact_id: int) -> bool: ...


@runtime_checkable
class WebhookResultConsumer(Protocol):
    """Dialog getters — consume pending webhook results."""

    async def consume_results(self, telegram_id: int) -> dict[int, CallResult]: ...


@runtime_checkable
class CallHistoryReader(Protocol):
    """Poller — read call history from Unitalk API."""

    async def get_call_history(
        self, *, phone: str, date_from: str, date_to: str
    ) -> list[HistoryCallEntry]: ...


@runtime_checkable
class CallResultPoller(Protocol):
    """Background poller — poll Unitalk history until result found."""

    async def poll_until_result(
        self,
        *,
        phone: str,
        contact_id: int,
        telegram_id: int,
        call_initiated_at: float,
        lang: str,
    ) -> None: ...


@runtime_checkable
class CallPollerEnsurer(Protocol):
    """Getter — ensure polling is active for a contact."""

    def ensure_polling(
        self,
        *,
        contact_id: int,
        phone: str,
        telegram_id: int,
        call_initiated_at: float,
        lang: str,
    ) -> None: ...


@runtime_checkable
class PassportRecognizer(Protocol):
    """OCR pipeline — recognize passport photo."""

    async def recognize(self, file_id: str, bot: Bot) -> PassportOcrResult: ...
