"""UI render flags for trainee card and batch list."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class CardFlags:
    """UI flags for contact card rendering."""

    show_call: bool = False
    is_calling: bool = False
    show_back: bool = True
    has_result: bool = False
    result_text: str | None = None
    calling_text: str | None = None


@dataclass(frozen=True, slots=True)
class BatchFlags:
    """UI flags for batch list rendering."""

    count: int = 0
    is_empty: bool = True
    all_processed: bool = False
