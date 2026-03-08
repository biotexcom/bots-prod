"""Typed structures for trainee feature FSM data."""

from typing import NotRequired, TypedDict


class BatchEntry(TypedDict):
    contact_id: int
    unitalk_state: str | None  # raw Unitalk state (was call_state)
    seconds_talk: NotRequired[int]
    call_initiated_at: NotRequired[float]  # time.time() timestamp
    retry_count: NotRequired[int]  # default 0, max 1
    call_error: NotRequired[str]  # CallError value for card display


class ContactCardData(TypedDict):
    """Return type for contact_card_getter_impl."""

    contact_id: int
    phone: str
    name: str
    card_text: str
    has_result: bool
    show_call: bool
    show_retry: bool
    is_calling: bool
    show_back: bool
    show_cancel: bool
    call_btn_text: str
    cancel_btn_text: str
    retry_btn_text: str
    back_btn_text: str
    result_text: NotRequired[str]
    calling_text: NotRequired[str]


class BatchListData(TypedDict):
    """Return type for batch_list_getter_impl."""

    contacts: list[dict[str, object]]
    count: int
    is_empty: bool
    all_processed: bool
    new_batch_btn_text: str
    batch_header: NotRequired[str]
    batch_empty: NotRequired[str]
