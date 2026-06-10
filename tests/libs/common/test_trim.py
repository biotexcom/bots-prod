"""trim_oldest — the shared oldest-first history trimmer (libs/common/trim.py).

The two consumers (normalizer _trim_history, QA _trim_pairs) keep their own
behavioural suites incl. hypothesis properties; this pins the core directly.
"""

from __future__ import annotations

from libs.common.trim import trim_oldest


def _chars(s: str) -> int:
    return len(s)


def test_under_caps_unchanged() -> None:
    items = ["a", "b", "c"]
    assert trim_oldest(items, max_items=5, max_chars=100, chars_of=_chars) == items


def test_item_cap_drops_oldest() -> None:
    items = ["a", "b", "c", "d"]
    out = trim_oldest(items, max_items=2, max_chars=100, chars_of=_chars)
    assert out == ["c", "d"]


def test_char_cap_drops_oldest() -> None:
    items = ["xxxx", "y"]
    out = trim_oldest(items, max_items=10, max_chars=3, chars_of=_chars)
    assert out == ["y"]


def test_single_over_cap_item_survives() -> None:
    items = ["xxxxxxxxxx"]
    assert trim_oldest(items, max_items=1, max_chars=3, chars_of=_chars) == items


def test_does_not_mutate_input() -> None:
    items = ["a", "b", "c", "d"]
    trim_oldest(items, max_items=2, max_chars=100, chars_of=_chars)
    assert items == ["a", "b", "c", "d"]
