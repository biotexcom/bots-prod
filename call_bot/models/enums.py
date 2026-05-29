"""Domain enums for contact fields (call_bot-specific)."""

from enum import IntEnum, StrEnum

from libs.models.enums import BloodType, City, ContactStatus, Disposition

__all__ = [
    "ANSWER_DISPOSITIONS",
    "HOT_DISPOSITIONS",
    "NON_CALL_DISPOSITIONS",
    "NOT_REACHED_DISPOSITIONS",
    "STREAK_DISPOSITIONS",
    "SYSTEM_ERRORS",
    "TRASH_DISPOSITIONS",
    "WARM_DISPOSITIONS",
    "BloodType",
    "CallError",
    "CallResult",
    "City",
    "ContactStatus",
    "Disposition",
    "SipCause",
    "TrashReason",
]


class SipCause(IntEnum):
    """SIP cause codes (Q.850 standard)."""

    NUMBER_NOT_EXISTS = 1
    NORMAL_CLEARING = 16
    USER_BUSY = 17
    NO_ANSWER = 18
    NO_RESPONSE = 19
    CALL_REJECTED = 21
    OUT_OF_SERVICE = 27
    INVALID_FORMAT = 28
    NO_CHANNELS = 34
    NETWORK_DOWN = 38
    TEMPORARY_FAILURE = 41
    NETWORK_OVERLOAD = 42
    INTERWORKING = 127


class CallError(StrEnum):
    """SIP call error types for card display."""

    SIP_NOT_FOUND = "sip_not_found"
    SIP_BUSY = "sip_busy"
    WRONG_PHONE = "wrong_phone"
    API_DOWN = "api_down"


class CallResult(StrEnum):
    """Call result from Unitalk API."""

    ANSWER = "ANSWER"
    NOANSWER = "NOANSWER"
    BUSY = "BUSY"
    FAIL = "FAIL"
    NOMONEY = "NOMONEY"
    BUSYOUT = "BUSYOUT"
    UNKNOWN = "UNKNOWN"


# System errors: not a contact result (blue button, not called, not processed)
SYSTEM_ERRORS: frozenset[CallResult] = frozenset(
    {
        CallResult.NOMONEY,
        CallResult.BUSYOUT,
    }
)


class TrashReason(StrEnum):
    """Reason for moving a contact to trash."""

    REJECTED = "rejected"
    WRONG_GENDER = "wrong_gender"
    DEAD_NUMBER = "dead_number"
    NOT_EXISTS = "not_exists"
    WRONG_NUMBER = "wrong_number"


ANSWER_DISPOSITIONS: frozenset[Disposition] = frozenset(
    {
        Disposition.WANTS_PROGRAM,
        Disposition.THINKING,
        Disposition.REJECTED,
        Disposition.WRONG_GENDER,
        Disposition.NOT_TALKED,
        Disposition.NO_AUDIO,
    }
)

NOT_REACHED_DISPOSITIONS: frozenset[Disposition] = frozenset(
    {
        Disposition.NO_ANSWER,
        Disposition.BUSY,
        Disposition.PHONE_OFF,
        Disposition.UNAVAILABLE,
        Disposition.BLOCKED,
        Disposition.NOT_EXISTS,
        Disposition.WRONG_NUMBER,
    }
)

TRASH_DISPOSITIONS: frozenset[Disposition] = frozenset(
    {
        Disposition.REJECTED,
        Disposition.WRONG_GENDER,
        Disposition.NOT_EXISTS,
        Disposition.WRONG_NUMBER,
    }
)

STREAK_DISPOSITIONS: frozenset[Disposition] = frozenset(
    {
        Disposition.NO_ANSWER,
        Disposition.BUSY,
        Disposition.PHONE_OFF,
        Disposition.UNAVAILABLE,
    }
)

HOT_DISPOSITIONS: frozenset[Disposition] = frozenset({Disposition.WANTS_PROGRAM})

NON_CALL_DISPOSITIONS: frozenset[Disposition] = frozenset({Disposition.MANUALLY_ADDED})

WARM_DISPOSITIONS: frozenset[Disposition] = frozenset({Disposition.THINKING})
