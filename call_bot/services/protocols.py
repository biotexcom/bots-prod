"""Service protocols — ISP-split by consumer use-case."""

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from aiogram import Bot

    from call_bot.models.contact import Contact
    from call_bot.services.results import ImportResult
    from call_bot.services.webhook_result_store import CallResult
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
    """Webhook handler — store call result."""

    async def store_result(
        self,
        telegram_id: int,
        contact_id: int,
        unitalk_state: str,
        seconds_talk: int,
    ) -> None: ...


@runtime_checkable
class WebhookResultConsumer(Protocol):
    """Dialog getters — consume pending webhook results."""

    async def consume_results(self, telegram_id: int) -> dict[int, CallResult]: ...


@runtime_checkable
class PassportRecognizer(Protocol):
    """OCR pipeline — recognize passport photo."""

    async def recognize(self, file_id: str, bot: Bot) -> PassportOcrResult: ...
