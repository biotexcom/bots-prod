"""FormData — frozen dataclass returned by ContactFormService."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class PhoneData:
    """Phone data for form rendering."""

    id: int
    phone: str
    country_code: str
    is_primary: bool
    has_telegram: bool
    telegram_username: str | None
    has_whatsapp: bool


@dataclass(frozen=True, slots=True)
class FormData:
    """Service return type for webapp form — immutable business result."""

    name: str | None
    city: str | None
    age: int | None
    height: int | None
    weight: int | None
    children_count: int | None
    cesarean_count: int | None
    blood_type: str | None
    phones: list[PhoneData]
