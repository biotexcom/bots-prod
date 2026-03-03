"""Typed structures for trainee feature FSM data."""

from typing import NotRequired, TypedDict


class BatchEntry(TypedDict):
    contact_id: int
    call_state: str | None
    seconds_talk: NotRequired[int]
