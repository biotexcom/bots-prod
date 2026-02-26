"""Frozen dataclass results returned by services."""

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class ImportResult:
    """Result of CSV import operation."""

    total: int
    imported: int
    skipped: int
    errors: list[str]


@dataclass(frozen=True, slots=True)
class CallResult:
    """Result of recording a call outcome."""

    contact_id: int
    status: str
