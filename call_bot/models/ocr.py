"""Call-bot OCR result models."""

from pydantic import BaseModel, ConfigDict


class CallPassportResult(BaseModel):
    """Passport name extraction result. Used as Gemini structured output schema."""

    model_config = ConfigDict(frozen=True)

    last_name: str | None = None
    first_name: str | None = None
    middle_name: str | None = None
    error: str | None = None

    def full_name(self) -> str:
        """Join non-None name parts: 'Ivanov Ivan Ivanovich'."""
        parts = (self.last_name, self.first_name, self.middle_name)
        return " ".join(s for p in parts if p and (s := p.strip()))
