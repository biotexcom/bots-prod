"""format_full_text_block — emit <blockquote expandable> for the full LLM text.

Phase S13 §3.2 — every track-line with `full_*` text emits a Telegram
expandable accordion. The body is run through md_to_telegram_html: it escapes
the LLM-derived value (S12 review C1 — injection / parser-break safety) AND
renders the Markdown subset (**bold**, *italic*, `code`) the model emits.
"""

from __future__ import annotations

from libs.core.i18n import _lang_var
from libs.telegram.markdown_html import md_to_telegram_html


def format_full_text_block(*, full_ru: str, full_uz: str) -> str:
    """Return `<blockquote expandable>{converted}</blockquote>` or `""`.

    Picks `full_ru` / `full_uz` by `_lang_var.get()` with cross-lang fallback.
    The body is escaped + Markdown-converted, so it is always valid HTML.
    """
    lang = _lang_var.get()
    picked = full_uz if lang == "uz" else full_ru
    if not picked:
        picked = full_ru if lang == "uz" else full_uz
    if not picked:
        return ""
    return f"<blockquote expandable>{md_to_telegram_html(picked)}</blockquote>"
