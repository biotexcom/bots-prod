"""Domain enums for contact fields (call_bot-specific)."""

from enum import IntEnum, StrEnum

__all__ = [
    "SYSTEM_ERRORS",
    "BloodType",
    "CallResult",
    "CesareanCount",
    "City",
    "ContactStatus",
    "SipCause",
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


class ContactStatus(StrEnum):
    """Contact distribution status."""

    NEW = "new"
    ASSIGNED = "assigned"
    CALLED = "called"


class CesareanCount(StrEnum):
    """Cesarean count values stored in contacts."""

    ZERO = "0"
    ONE = "1"
    TWO = "2"
    MORE = "ko'proq"  # Русский: больше
