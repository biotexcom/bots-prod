"""Frozen dataclass for contact call state — returned by RedisCallState.get_state()."""

from dataclasses import dataclass

from apps.call_bot.models.enums import CallError, CallResult


@dataclass(frozen=True, slots=True)
class ContactState:
    """Complete call state for a single contact.

    Fields:
        result: Unitalk call result (None = not called yet or calling now)
        seconds_talk: talk duration in seconds
        started_at: epoch timestamp when call was initiated (None = not calling)
        phone: phone number being called (stored for poller restart after bot crash)
        before_call_error: SIP/API error before call connected
    """

    result: CallResult | None = None
    seconds_talk: int = 0
    started_at: float | None = None
    phone: str | None = None
    before_call_error: CallError | None = None
    lang: str = "ru"
    cause: int | None = None  # None only during CALLING (no result yet)
    answered: bool = False  # True when CALL_ANSWER webhook received
    disposition: str | None = None  # итог mirror (None = not chosen yet → "не готово")
    # obzvon-1 §G: итог awaiting confirm (None = no confirm card up). Cleared by
    # set_calling/set_result/set_error/set_disposition — see redis_call_state.py.
    pending_disposition: str | None = None
