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

from pydantic import BaseModel, ConfigDict


class NormalizedPair(BaseModel):
    """Legacy Gemini response_schema — kept until S13 Gemini cleanup.

    Held one cycle for the existing Gemini code path; deleted with the
    Gemini implementation in `potential/services/llm_normalizer.py`.
    """

    model_config = ConfigDict(frozen=True)

    ru: str
    uz: str


class NormalizedResult(BaseModel):
    """Bilingual normalization result.

    `full_*` fields are clamped to ≤500 chars (expandable blockquote body).
    `original_lang` records the input language for audit/log; consumers
    pick `full_ru`/`full_uz` by `_lang_var.get()` at render time.

    `error_category` is None on success and one of
    "transient"/"system"/"content" on LLM failure.
    """

    model_config = ConfigDict(frozen=True)

    full_ru: str
    full_uz: str
    original_lang: Literal["ru", "uz"]
    normalized_by_llm: bool
    llm_failed: bool = False
    error_category: Literal["transient", "system", "content"] | None = None
