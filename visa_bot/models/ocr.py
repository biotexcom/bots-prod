"""Passport OCR result — Gemini structured output for visa passport."""

from pydantic import BaseModel, ConfigDict


class PassportOcrResult(BaseModel):
    """Raw OCR extraction from passport photo.

    Dates are strings (DD.MM.YYYY) — parsed downstream by the recognizer.
    """

    model_config = ConfigDict(frozen=True)

    last_name: str | None = None
    first_name: str | None = None
    middle_name: str | None = None
    date_of_birth: str | None = None
    passport_number: str | None = None
    valid_until: str | None = None
    error: str | None = None

    def full_name(self) -> str:
        """Join non-None name parts with spaces."""
        return " ".join(
            part for part in (self.last_name, self.first_name, self.middle_name) if part
        )

    def has_required_fields(self) -> bool:
        """Check that all fields needed for girl creation are present."""
        return bool(
            self.last_name
            and self.first_name
            and self.date_of_birth
            and self.passport_number
            and self.valid_until
        )
