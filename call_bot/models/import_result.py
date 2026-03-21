"""Frozen dataclass results returned by services."""

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class ImportResult:
    """Result of CSV import operation."""

    total: int
    imported: int
    skipped: int
