"""LLMNormalizer models — structured-output schema + domain result.

Phase S12 — `NormalizedResult` migrated to Pydantic BaseModel with 4 fields
(`short_ru`/`short_uz` ≤20-char list summary, `full_ru`/`full_uz` ≤500-char
expandable body) so it can be passed directly to
`anthropic.AsyncAnthropic.messages.parse(output_format=NormalizedResult)`.

Phase S13 sub-scope F: dropped the `@deprecated` `reason_ru`/`reason_uz`
property shims — every consumer migrated to canonical `short_*`/`full_*`.
"""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class NormalizedPair(BaseModel):
    """Legacy Gemini response_schema — kept until S13 Gemini cleanup.

    Held one cycle for the existing Gemini code path; deleted with the
    Gemini implementation in `potential/services/llm_normalizer.py`.
    """

    model_config = ConfigDict(frozen=True)

    ru: str
    uz: str


class NormalizedResult(BaseModel):
    """Phase S14 — 4-field bilingual normalization result.

    `short_*` fields are clamped to ≤25 chars (S14 §1.5 — was ≤20 in S12-S13;
    bumped because the main-card moves «short» onto its own dedicated line).
    `full_*` fields are clamped to ≤500 chars (expandable blockquote body).
    `original_lang` records the input language for audit/log; consumers
    pick `short_ru`/`short_uz` etc. by `_lang_var.get()` at render time.

    Phase S13 sub-scope D: `error_category` is None on success and one of
    "transient"/"system"/"content" on LLM failure. Consumers route to the
    appropriate banner based on this.
    """

    model_config = ConfigDict(frozen=True)

    short_ru: str = Field(max_length=25)
    short_uz: str = Field(max_length=25)
    full_ru: str
    full_uz: str
    original_lang: Literal["ru", "uz"]
    normalized_by_llm: bool
    llm_failed: bool = False
    error_category: Literal["transient", "system", "content"] | None = None
