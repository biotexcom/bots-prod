"""LLMNormalizer models -- structured-output schema + domain result.

`NormalizedPair` is the Gemini response_schema (pure Pydantic so google-genai
can deserialize). `NormalizedResult` is the domain-layer frozen slots
dataclass the service returns -- includes flags consumers need for UX
branching (manual fallback when llm_failed).
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

from pydantic import BaseModel, ConfigDict


class NormalizedPair(BaseModel):
    """Gemini response_schema -- ru + uz versions of the same phrase."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    ru: str
    uz: str


@dataclass(frozen=True, slots=True)
class NormalizedResult:
    reason_ru: str
    reason_uz: str
    original_lang: Literal["ru", "uz"]
    normalized_by_llm: bool
    llm_failed: bool = False
