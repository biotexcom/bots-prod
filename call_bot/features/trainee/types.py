"""Typed structures for trainee feature FSM data."""

from typing import NotRequired, TypedDict


class BatchEntry(TypedDict):
    contact_id: int
    unitalk_state: str | None  # raw Unitalk state (was call_state)
    seconds_talk: NotRequired[int]
    call_initiated_at: NotRequired[float]  # time.time() timestamp
    retry_count: NotRequired[int]  # default 0, max 2
    call_error: NotRequired[str]  # CallError value for card display
