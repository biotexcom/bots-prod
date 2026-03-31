"""Repository protocols — ISP-split by consumer use-case."""

from datetime import date
from typing import Any, Protocol, runtime_checkable
from uuid import UUID

from visa_bot.models.blacklist import Blacklist
from visa_bot.models.extension import Extension
from visa_bot.models.girl import Girl
from visa_bot.models.passport import Passport
from visa_bot.models.post_birth import PostBirthPhone, PostBirthRecord
from visa_bot.models.program import Program
from visa_bot.models.stay import Stay

__all__ = [
    "BlacklistReader",
    "BlacklistWriter",
    "ExtensionReader",
    "ExtensionWriter",
    "GirlByIdReader",
    "GirlListReader",
    "GirlWriter",
    "PassportByNumberReader",
    "PassportCurrentReader",
    "PassportListReader",
    "PassportWriter",
    "PostBirthReader",
    "PostBirthWriter",
    "ProgramListReader",
    "ProgramReader",
    "ProgramWriter",
    "StayListReader",
    "StayWriter",
]


# --- Girl ---


@runtime_checkable
class GirlByIdReader(Protocol):
    """Card, list handlers — fetch single girl."""

    async def get_by_id(self, girl_id: UUID) -> Girl: ...


@runtime_checkable
class GirlListReader(Protocol):
    """Girl list handler — fetch all active girls."""

    async def get_all_active(self) -> list[Girl]: ...


@runtime_checkable
class GirlWriter(Protocol):
    """Add-girl, archive, pause handlers."""

    async def create(self, **fields: Any) -> Girl: ...
    async def update(self, girl_id: UUID, **fields: Any) -> Girl: ...


# --- Passport ---


@runtime_checkable
class PassportCurrentReader(Protocol):
    """Card handler — get current passport."""

    async def get_current(self, girl_id: UUID) -> Passport | None: ...


@runtime_checkable
class PassportListReader(Protocol):
    """Passport change handler — list all passports."""

    async def get_all(self, girl_id: UUID) -> list[Passport]: ...


@runtime_checkable
class PassportWriter(Protocol):
    """Add-girl, passport change handlers."""

    async def create(self, **fields: Any) -> Passport: ...
    async def deactivate_all(self, girl_id: UUID) -> None: ...


@runtime_checkable
class PassportByNumberReader(Protocol):
    """Add-girl duplicate check — find passport by number."""

    async def find_by_number(self, passport_number: str) -> Passport | None: ...


# --- Stay ---


@runtime_checkable
class StayListReader(Protocol):
    """Calculator, card handler — all stays for a girl."""

    async def get_by_girl(self, girl_id: UUID) -> list[Stay]: ...
    async def get_recent(self, girl_id: UUID, *, limit: int = 3) -> list[Stay]: ...


@runtime_checkable
class StayWriter(Protocol):
    """Stamp upload, manual date handlers."""

    async def create(self, **fields: Any) -> Stay: ...
    async def close(self, stay_id: UUID, exit_date: date) -> Stay: ...


# --- Extension ---


@runtime_checkable
class ExtensionReader(Protocol):
    """Calculator — all extensions for a girl."""

    async def get_all(self, girl_id: UUID) -> list[Extension]: ...


@runtime_checkable
class ExtensionWriter(Protocol):
    """Manual date handler — add extension."""

    async def create(self, **fields: Any) -> Extension: ...


# --- Program ---


@runtime_checkable
class ProgramReader(Protocol):
    """Card handler — get active program."""

    async def get_active(self, girl_id: UUID) -> Program | None: ...


@runtime_checkable
class ProgramListReader(Protocol):
    """History — all programs for a girl."""

    async def get_all(self, girl_id: UUID) -> list[Program]: ...


@runtime_checkable
class ProgramWriter(Protocol):
    """Pregnancy handler — create/update program."""

    async def create(self, **fields: Any) -> Program: ...
    async def update(self, program_id: UUID, **fields: Any) -> Program: ...


# --- Blacklist ---


@runtime_checkable
class BlacklistReader(Protocol):
    """Add-girl duplicate check — is girl blacklisted?"""

    async def get_active(self, girl_id: UUID) -> Blacklist | None: ...


@runtime_checkable
class BlacklistWriter(Protocol):
    """Add-girl, archive handlers — manage blacklist."""

    async def create(self, girl_id: UUID, reason: str) -> Blacklist: ...
    async def remove(
        self,
        blacklist_id: UUID,
        remove_reason: str,
        *,
        removed_at: date,
    ) -> Blacklist: ...


# --- PostBirth ---


@runtime_checkable
class PostBirthReader(Protocol):
    """Card handler — get post-birth data."""

    async def get_by_program(self, program_id: UUID) -> PostBirthRecord | None: ...
    async def get_phones(self, post_birth_id: UUID) -> list[PostBirthPhone]: ...


@runtime_checkable
class PostBirthWriter(Protocol):
    """Born flow handler — create post-birth data."""

    async def create(self, **fields: Any) -> PostBirthRecord: ...
    async def add_phones(
        self,
        post_birth_id: UUID,
        phones: list[str],
    ) -> list[PostBirthPhone]: ...
