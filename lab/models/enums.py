"""LAB1 enums — program / send status / event type. Values are persisted text
(analytics keys); never rename in place once shipped."""

from enum import StrEnum


class LabProgram(StrEnum):
    """The girl's program — selects which required-analyses panel the board
    renders (item counts live in lab/features/board/panels.py)."""

    SURROGATE = "surrogate"
    SURROGATE_DONOR = "surrogate_donor"
    DONOR = "donor"


class LabSendStatus(StrEnum):
    """Lifecycle of one send (one row in lab_sends)."""

    ANNOUNCED = "announced"
    ARRIVED = "arrived"
    NO_SHOW = "no_show"


class LabEventType(StrEnum):
    """Append-only event types in lab_events (snake_case analytics keys)."""

    ANNOUNCED = "announced"
    CAME = "came"
    NO_SHOW = "no_show"
    TOPIC_CREATED = "topic_created"
    TOPIC_DELETED = "topic_deleted"
    TOPIC_RESTORED = "topic_restored"
