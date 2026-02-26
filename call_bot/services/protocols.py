"""Repository protocol interfaces for dependency inversion.

Services depend on these protocols, not concrete repository classes.
"""

from typing import Any, Protocol, runtime_checkable

from call_bot.models.contact import Contact


@runtime_checkable
class ContactReader(Protocol):
    """Read-only access to contacts."""

    async def get_by_id(self, contact_id: int) -> Contact: ...

    async def get_batch(self, count: int) -> list[Contact]: ...

    async def get_by_phone(self, phone: str) -> Contact | None: ...


@runtime_checkable
class ContactWriter(Protocol):
    """Write access to contacts."""

    async def bulk_insert(self, rows: list[dict[str, Any]]) -> int: ...

    async def update(self, contact_id: int, fields: dict[str, Any]) -> Contact: ...
