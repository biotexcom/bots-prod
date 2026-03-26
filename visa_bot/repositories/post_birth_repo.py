"""PostBirth repository — data access for visa_bot.post_birth_records + phones."""

from typing import Any
from uuid import UUID

import httpx
import stamina
import structlog
from supabase import AsyncClient

from visa_bot.common.constants import DB_SCHEMA
from visa_bot.models.post_birth import PostBirthPhone, PostBirthRecord

logger = structlog.get_logger(__name__)

_RETRY = stamina.retry(
    on=(httpx.ConnectError, httpx.TimeoutException),
    attempts=3,
    timeout=10,
)


class PostBirthRepository:
    """Supabase wrapper for visa_bot.post_birth_records + post_birth_phones."""

    __slots__ = ("_client",)

    def __init__(self, client: AsyncClient) -> None:
        self._client = client

    def _records(self) -> Any:
        return self._client.schema(DB_SCHEMA).table("post_birth_records")

    def _phones(self) -> Any:
        return self._client.schema(DB_SCHEMA).table("post_birth_phones")

    @_RETRY
    async def get_by_program(self, program_id: UUID) -> PostBirthRecord | None:
        """Get post-birth record for a program."""
        response = (
            await self._records()
            .select("*")
            .eq("program_id", str(program_id))
            .limit(1)
            .execute()
        )
        if not response.data:
            return None
        return PostBirthRecord.model_validate(response.data[0])

    @_RETRY
    async def create(self, **fields: Any) -> PostBirthRecord:
        """Create a post-birth record."""
        response = await self._records().insert(fields).execute()
        logger.info("post_birth_created", post_birth_id=response.data[0]["id"])
        return PostBirthRecord.model_validate(response.data[0])

    @_RETRY
    async def get_phones(self, post_birth_id: UUID) -> list[PostBirthPhone]:
        """Get phone numbers for a post-birth record."""
        response = (
            await self._phones()
            .select("*")
            .eq("post_birth_id", str(post_birth_id))
            .execute()
        )
        return [PostBirthPhone.model_validate(row) for row in response.data]

    @_RETRY
    async def add_phones(
        self, post_birth_id: UUID, phones: list[str]
    ) -> list[PostBirthPhone]:
        """Add phone numbers to a post-birth record."""
        rows = [
            {"post_birth_id": str(post_birth_id), "phone": phone}
            for phone in phones
        ]
        response = await self._phones().insert(rows).execute()
        logger.info("post_birth_phones_added", count=len(phones))
        return [PostBirthPhone.model_validate(row) for row in response.data]
