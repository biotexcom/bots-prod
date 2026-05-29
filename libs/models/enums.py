"""Shared enums across all bots."""

from enum import StrEnum


class ManagerRole(StrEnum):
    """Manager roles — stored as text in public.managers."""

    OWNER = "owner"
    MANAGER = "manager"
    TRAINEE = "trainee"
    ACCOUNTANT = "accountant"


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
    UNKNOWN = "Не знаю"


class City(StrEnum):
    """Uzbekistan regions stored in contacts. DB stores Russian values."""

    TASHKENT = "Ташкент"
    ANDIJAN = "Андижанская"
    BUKHARA = "Бухарская"
    JIZZAKH = "Джизакская"
    KASHKADARYA = "Кашкадарьинская"
    NAVOI = "Навоийская"
    NAMANGAN = "Наманганская"
    SAMARKAND = "Самаркандская"
    SURKHANDARYA = "Сурхандарьинская"
    SYRDARYA = "Сырдарьинская"
    TASHKENT_REGION = "Ташкентская"
    FERGANA = "Ферганская"
    KHOREZM = "Хорезмская"
    KARAKALPAKSTAN = "Каракалпакстан"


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

    WANTS_PROGRAM = "wants_program"
    THINKING = "thinking"
    REJECTED = "rejected"
    WRONG_GENDER = "wrong_gender"
    NOT_TALKED = "not_talked"
    NO_AUDIO = "no_audio"
    NO_ANSWER = "no_answer"
    BUSY = "busy"
    PHONE_OFF = "phone_off"
    UNAVAILABLE = "unavailable"
    BLOCKED = "blocked"
    NOT_EXISTS = "not_exists"
    WRONG_NUMBER = "wrong_number"
    MANUALLY_ADDED = "manually_added"
