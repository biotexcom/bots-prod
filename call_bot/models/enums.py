"""Domain enums for contact fields (call_bot-specific)."""

from enum import IntEnum, StrEnum

__all__ = [
    "ANSWER_DISPOSITIONS",
    "HOT_DISPOSITIONS",
    "NOT_REACHED_DISPOSITIONS",
    "STREAK_DISPOSITIONS",
    "SYSTEM_ERRORS",
    "TRASH_DISPOSITIONS",
    "WARM_DISPOSITIONS",
    "BloodType",
    "CallError",
    "CallResult",
    "CesareanCount",
    "City",
    "ContactStatus",
    "Disposition",
    "SipCause",
    "TrashReason",
]


class BloodType(StrEnum):
    """Blood type values stored in contacts."""

    I_POS = "I+"
    I_NEG = "I-"
    II_POS = "II+"
    II_NEG = "II-"
    III_POS = "III+"
    III_NEG = "III-"
    IV_POS = "IV+"
    IV_NEG = "IV-"
    UNKNOWN = "bilmayman"  # Русский: не знаю


class CesareanCount(StrEnum):
    """Cesarean count values stored in contacts."""

    ZERO = "0"
    ONE = "1"
    TWO = "2"
    MORE = "ko'proq"  # Русский: больше


class City(StrEnum):
    """Uzbekistan regions stored in contacts."""

    TASHKENT = "Toshkent"  # Русский: Ташкент
    ANDIJAN = "Andijon"  # Русский: Андижанская
    BUKHARA = "Buxoro"  # Русский: Бухарская
    JIZZAKH = "Jizzax"  # Русский: Джизакская
    KASHKADARYA = "Qashqadaryo"  # Русский: Кашкадарьинская
    NAVOI = "Navoiy"  # Русский: Навоийская
    NAMANGAN = "Namangan"  # Русский: Наманганская
    SAMARKAND = "Samarqand"  # Русский: Самаркандская
    SURKHANDARYA = "Surxondaryo"  # Русский: Сурхандарьинская
    SYRDARYA = "Sirdaryo"  # Русский: Сырдарьинская
    TASHKENT_REGION = "Toshkent v."  # Русский: Ташкентская
    FERGANA = "Farg'ona"  # Русский: Ферганская
    KHOREZM = "Xorazm"  # Русский: Хорезмская
    KARAKALPAKSTAN = "Qoraqalpog'iston"  # Русский: Каракалпакстан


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


class ContactStatus(StrEnum):
    """Contact distribution status."""

    NEW = "new"
    ASSIGNED = "assigned"
    CALLED = "called"
    WARM = "warm"
    HOT = "hot"
    ARCHIVED = "archived"
    BLOCKED = "blocked"
    IN_PROGRAM = "in_program"


class Disposition(StrEnum):
    """Disposition after a call — trainee's assessment of the contact."""

    # After ANSWER
    WANTS_PROGRAM = "wants_program"
    THINKING = "thinking"
    REJECTED = "rejected"
    WRONG_GENDER = "wrong_gender"
    NOT_TALKED = "not_talked"
    NO_AUDIO = "no_audio"
    # After not-ANSWER
    NO_ANSWER = "no_answer"
    BUSY = "busy"
    PHONE_OFF = "phone_off"
    UNAVAILABLE = "unavailable"
    BLOCKED = "blocked"
    NOT_EXISTS = "not_exists"
    WRONG_NUMBER = "wrong_number"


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

WARM_DISPOSITIONS: frozenset[Disposition] = frozenset({Disposition.THINKING})
