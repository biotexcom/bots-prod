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


class CesareanCount(StrEnum):
    """Cesarean count values stored in contacts."""

    ZERO = "0"
    ONE = "1"
    TWO = "2"
    MORE = "ko'proq"  # Русский: больше
