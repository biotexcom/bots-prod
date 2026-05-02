"""LLMNormalizer models — structured-output schema + domain result.

Phase S12 — `NormalizedResult` migrated to Pydantic BaseModel with 4 fields
(`short_ru`/`short_uz` ≤20-char list summary, `full_ru`/`full_uz` ≤500-char
expandable body) so it can be passed directly to
`anthropic.AsyncAnthropic.messages.parse(output_format=NormalizedResult)`.

Transitional shim: `reason_ru` / `reason_uz` properties forward to the
`short_*` equivalents and emit `DeprecationWarning` (PEP 702 typed
deprecation). Removed in S13.
"""

from __future__ import annotations

from typing import Literal
from warnings import deprecated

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
    """Phase S12 — 4-field bilingual normalization result.

    `short_*` fields are clamped to ≤20 chars (list-mode summary). `full_*`
    fields are clamped to ≤500 chars (Подробнее... ▾ expandable body).
    `original_lang` records the input language for audit/log; consumers
    pick `short_ru`/`short_uz` etc. by `_lang_var.get()` at render time.

    Phase S13 sub-scope D: `error_category` is None on success and one of
    "transient"/"system"/"content" on LLM failure. Consumers route to the
    appropriate banner based on this.
    """

    model_config = ConfigDict(frozen=True)

    short_ru: str
    short_uz: str
    full_ru: str
    full_uz: str
    original_lang: Literal["ru", "uz"]
    normalized_by_llm: bool
    llm_failed: bool = False
    error_category: Literal["transient", "system", "content"] | None = None

    @property
    @deprecated("Use NormalizedResult.short_ru instead (S13 will remove this shim).")
    def reason_ru(self) -> str:
        return self.short_ru

    @property
    @deprecated("Use NormalizedResult.short_uz instead (S13 will remove this shim).")
    def reason_uz(self) -> str:
        return self.short_uz
