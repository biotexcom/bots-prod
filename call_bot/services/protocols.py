"""Repository protocol interfaces for dependency inversion.

Services depend on these protocols, not concrete repository classes.
"""

from typing import Any, Protocol, runtime_checkable

from call_bot.models.contact import Contact
from call_bot.models.enums import ManagerRole
from call_bot.models.manager import Manager


@runtime_checkable
class ContactReader(Protocol):
    """Read-only access to contacts."""

    async def get_by_id(self, contact_id: int) -> Contact: ...

    async def get_batch(self, count: int) -> list[Contact]: ...

    async def get_by_phone(self, phone: str) -> Contact | None: ...

    async def get_existing_phones(self, phones: list[str]) -> set[str]: ...

    async def get_batch_after(self, after_id: int, count: int) -> list[Contact]: ...

    async def count_all(self) -> int: ...

    async def get_id_at_offset(self, offset: int) -> int: ...


@runtime_checkable
class ContactWriter(Protocol):
    """Write access to contacts."""

    async def bulk_insert(self, rows: list[dict[str, Any]]) -> int: ...

    async def update(self, contact_id: int, fields: dict[str, Any]) -> Contact: ...


@runtime_checkable
class ManagerReader(Protocol):
    """Read-only access to managers."""

    async def get_by_telegram_id(self, telegram_id: int) -> Manager | None: ...

    async def get_active_by_role(self, role: ManagerRole) -> list[Manager]: ...


@runtime_checkable
class CallInitiator(Protocol):
    """Initiates a phone call via telephony API."""

    async def direct_call(self, *, sip: str, number: str, meta: str) -> None: ...
