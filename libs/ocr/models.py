"""OCR result models."""

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class PassportOcrResult:
    """Extracted name fields from passport image."""

    last_name: str | None
    first_name: str | None
    middle_name: str | None  # may be None for Uzbek passports

    def full_name(self) -> str:
        """Join non-None parts: 'Ivanov Ivan Ivanovich'."""
        parts = (self.last_name, self.first_name, self.middle_name)
        return " ".join(s for p in parts if p and (s := p.strip()))
