"""UI render flags for trainee card and batch list."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

from apps.call_bot.models.enums import Disposition


@dataclass(frozen=True, slots=True)
class CardFlags:
    """UI flags for contact card rendering."""

    show_call: bool = False
    is_calling: bool = False
    show_back: bool = True
    has_result: bool = False
    result_text: str | None = None
    calling_text: str | None = None
    show_disposition: bool = False
    disposition_type: Literal["answer", "not_reached"] | None = None
    selected_disposition: str | None = None
    show_edit: bool = False
    confirm_disposition: Disposition | None = None


@dataclass(frozen=True, slots=True)
class BatchFlags:
    """UI flags for batch list rendering."""

    count: int = 0
    is_empty: bool = True
    all_processed: bool = False
