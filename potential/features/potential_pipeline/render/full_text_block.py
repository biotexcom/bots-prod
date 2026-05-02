"""format_full_text_block — emit <blockquote expandable> for the full LLM text.

Phase S13 §3.2 — every track-line that has `full_*` text emits a Telegram
expandable accordion block right after it. The renderer is responsible for
HTML-escaping the LLM-derived value at the embedding boundary (per S12
review-pr finding C1).
"""

from __future__ import annotations

import html as _html

from libs.i18n import _lang_var


def format_full_text_block(*, full_ru: str, full_uz: str) -> str:
    """Return `<blockquote expandable>{escaped}</blockquote>` or `""`.

    Picks `full_ru` or `full_uz` by `_lang_var.get()` and falls back to the
    other language when the picked one is empty (symmetric to the LLM
    normalizer's cross-lang fallback). Empty in both → empty string so the
    caller can `f"{line}\n{block}"` without an extra newline.
    """
    lang = _lang_var.get()
    picked = full_uz if lang == "uz" else full_ru
    if not picked:
        picked = full_ru if lang == "uz" else full_uz
    if not picked:
        return ""
    return f"<blockquote expandable>{_html.escape(picked)}</blockquote>"
