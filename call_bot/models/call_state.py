"""Frozen dataclass for contact call state — returned by RedisCallState.get_state()."""

from dataclasses import dataclass

from call_bot.errors import CallError
from call_bot.models.enums import CallResult


@dataclass(frozen=True, slots=True)
class ContactState:
    """Complete call state for a single contact.

    Fields:
        result: Unitalk call result (None = not called yet or calling now)
        seconds_talk: talk duration in seconds
        started_at: epoch timestamp when call was initiated (None = not calling)
        phone: phone number being called (stored for poller restart after bot crash)
        before_call_error: SIP/API error before call connected
        retry_count: number of retry attempts
    """

    result: CallResult | None = None
    seconds_talk: int = 0
    started_at: float | None = None
    phone: str | None = None
    before_call_error: CallError | None = None
    retry_count: int = 0
    lang: str = "ru"
