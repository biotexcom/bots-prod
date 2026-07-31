"""API schemas for webapp endpoints."""

from __future__ import annotations

import re

from pydantic import BaseModel, ConfigDict, Field, field_validator

from apps.call_bot.models.enums import BloodType, City
from apps.call_bot.services.contact_form_service import MAX_PHONES

_CYRILLIC_RE = re.compile(r"^[а-яА-ЯёЁ\s]+$")
_LATIN_RE = re.compile(r"^[a-zA-Z\s]+$")
_LETTERS_SPACES_RE = re.compile(r"^[а-яА-ЯёЁa-zA-Z\s]+$")


def _validate_name_text(v: str) -> str:
    """Shared name validation rules (length, charset, word count)."""
    if len(v) < 3:
        raise ValueError("name_too_short")
    if len(v) > 100:
        raise ValueError("name_too_long")
    if not _LETTERS_SPACES_RE.match(v):
        raise ValueError("name_forbidden_chars")
    has_cyrillic = _CYRILLIC_RE.match(v) is not None
    has_latin = _LATIN_RE.match(v) is not None
    if not has_cyrillic and not has_latin:
        raise ValueError("name_mixed_alphabets")
    if len(v.split()) > 3:
        raise ValueError("name_too_many_words")
    return v


class TelegramUser(BaseModel):
    """Telegram user from initData."""

    model_config = ConfigDict(frozen=True)

    id: int
    first_name: str = ""
    last_name: str | None = None
    username: str | None = None
    language_code: str | None = None


class PhoneInput(BaseModel):
    """Phone data from frontend."""

    phone: str
    country_code: str = "UZ"
    is_primary: bool = False
    has_telegram: bool = False
    telegram_username: str | None = None
    has_whatsapp: bool = False


class PhoneResponse(BaseModel):
    """Phone data returned to frontend.

    from_attributes=True for dataclass conversion.
    """

    model_config = ConfigDict(frozen=True, from_attributes=True)

    id: int
    phone: str
    country_code: str
    is_primary: bool
    has_telegram: bool
    telegram_username: str | None
    has_whatsapp: bool


class FormResponse(BaseModel):
    """GET /api/webapp/form/{contact_id} response.

    from_attributes=True: FastAPI converts FormData (frozen dataclass) →
    FormResponse automatically. Route returns raw dataclass,
    response_model=FormResponse handles serialization.
    """

    model_config = ConfigDict(frozen=True, from_attributes=True)

    name: str | None
    city: str | None
    age: int | None
    height: int | None
    weight: int | None
    children_count: int | None
    cesarean_count: int | None
    blood_type: str | None
    phones: list[PhoneResponse]


class FormUpdateRequest(BaseModel):
    """PUT /api/webapp/form/{contact_id} request body."""

    name: str | None = None
    city: City | None = None
    age: int | None = Field(None, ge=0, le=100)
    height: int | None = Field(None, ge=0, le=250)
    weight: int | None = Field(None, ge=0, le=200)
    children_count: int | None = Field(None, ge=0, le=10)
    cesarean_count: int | None = Field(None, ge=0, le=5)
    blood_type: BloodType | None = None
    phones: list[PhoneInput] = Field(..., max_length=MAX_PHONES)

    @field_validator("name", mode="before")
    @classmethod
    def validate_name(cls, v: str | None) -> str | None:
        if v is None:
            return None
        v = v.strip()
        if not v:
            return None
        return _validate_name_text(v)


class ContactCreateRequest(BaseModel):
    """POST /api/webapp/contact request body."""

    name: str
    city: City | None = None
    age: int | None = Field(None, ge=0, le=100)
    height: int | None = Field(None, ge=0, le=250)
    weight: int | None = Field(None, ge=0, le=200)
    children_count: int | None = Field(None, ge=0, le=10)
    cesarean_count: int | None = Field(None, ge=0, le=5)
    blood_type: BloodType | None = None
    phones: list[PhoneInput] = Field(..., min_length=1, max_length=MAX_PHONES)

    @field_validator("name", mode="before")
    @classmethod
    def validate_name(cls, v: str | None) -> str:
        if v is None:
            raise ValueError("name_required")
        v = v.strip()
        if not v:
            raise ValueError("name_required")
        return _validate_name_text(v)


class ErrorReportRequest(BaseModel):
    """POST /api/webapp/error request body."""

    message: str = Field(..., max_length=2000)
    stack: str | None = Field(None, max_length=10000)
    url: str | None = Field(None, max_length=2000)
    contact_id: int | None = None
