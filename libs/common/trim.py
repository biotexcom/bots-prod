"""Shared oldest-first trimming for LLM conversation histories.

Both Claude surfaces feed a bounded history into each fresh process (the
potential normalizer's correction chronology, the QA assistant's
question/answer pairs). The trimming rule is identical: drop the oldest WHOLE
items until under both soft caps — never half an item, never below one item.
"""

from __future__ import annotations

from collections.abc import Callable


def trim_oldest[T](
    items: list[T],
    *,
    max_items: int,
    max_chars: int,
    chars_of: Callable[[T], int],
) -> list[T]:
    """Drop the oldest WHOLE items until under both soft caps; never below one
    item (a single over-cap item survives whole)."""
    trimmed = list(items)
    while len(trimmed) > 1 and (
        len(trimmed) > max_items or sum(chars_of(i) for i in trimmed) > max_chars
    ):
        trimmed.pop(0)
    return trimmed
