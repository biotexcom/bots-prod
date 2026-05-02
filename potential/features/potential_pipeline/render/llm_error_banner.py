"""Phase S13 sub-scope D — pure helper for the LLM error banner.

`format_llm_error_banner(category)` returns a leading "\n\n{banner}" string so
the consumer can `body + banner` without an extra newline check. Pure function:
no I/O, no Telegram types, just a string transform driven by `_lang_var`.
"""

from __future__ import annotations

from typing import Literal

from potential.features.potential_pipeline.templates.llm_error_banner import (
    LLMErrorBannerTemplates,
)


def format_llm_error_banner(
    category: Literal["transient", "system", "content"],
) -> str:
    """Return `\\n\\n{banner_text}` ready to append to a card body.

    Banner strings are static template literals — no need for `html.escape`.
    The leading double newline guarantees visual separation from any body
    content above (sub-card hint line / main-card track-lines).
    """
    if category == "transient":
        text = LLMErrorBannerTemplates.transient()
    elif category == "system":
        text = LLMErrorBannerTemplates.system()
    else:
        text = LLMErrorBannerTemplates.content()
    return f"\n\n{text}"
