"""Domain enums for access control and contact fields."""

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
    UNKNOWN = "не знаю"


class City(StrEnum):
    """Uzbekistan regions stored in contacts."""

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


class CesareanCount(StrEnum):
    """Cesarean count values stored in contacts."""

    ZERO = "0"
    ONE = "1"
    TWO = "2"
    MORE = "больше"
