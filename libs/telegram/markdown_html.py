"""Convert a locked Markdown subset to Telegram HTML, safely.

The bot's global parse_mode is HTML (libs/providers/infra.py). The LLM is
instructed to emit Markdown (**bold**, *italic*, `code`). This converter
escapes the text FIRST, then emits ONLY <b>/<i>/<code> tags — so the only
angle brackets in the result are the ones we generate, and the output is
always valid Telegram HTML that cannot raise "can't parse entities".

Subset: **bold**, *italic*, `code`, `#`..`######` headings (rendered as
bold — Telegram HTML has no heading tag), and [label](url) links whose scheme
is whitelisted to `https://` and `tg://user?id=` — any other scheme stays
literal escaped text (injection guard). No _underscore_ or ~~strike~~.
"""

from __future__ import annotations

import html as _html
import re

# One pass, alternation order = priority: code first (so * inside `code`
# stays literal), then bold (so ** is not eaten by single-* italic), then
# italic. Each content group forbids its own marker and a newline, so a lone
# marker stays literal and emphasis never crosses a line break.
_TOKEN = re.compile(
    r"`([^`\n]+?)`"  # 1: code
    r"|\*\*([^*\n]+?)\*\*"  # 2: bold
    r"|\*([^*\n]+?)\*"  # 3: italic
)

# Markdown ATX heading: 1-6 leading '#' + at least one space + content, on its
# own line. Telegram HTML has no <h*>, so a heading becomes bold and the '#'
# markers are dropped. Requires the trailing space, so "#tag" / "#1" / 7+ '#'
# stay literal. Runs AFTER the inline pass, so escaping already happened.
_HEADING = re.compile(r"(?m)^#{1,6}[ \t]+(.+?)[ \t]*$")


# Markdown link with a WHITELISTED scheme only (https:// or tg://user?id=) —
# any other scheme falls through to the inline pass and stays literal escaped
# text. Runs on the RAW text (before escaping), so the URL is captured
# unmangled; the href is escaped separately when the anchor is emitted.
_LINK = re.compile(r"\[([^\]\n]+?)\]\(((?:https://|tg://user\?id=)[^)\s]+)\)")


def _replace(match: re.Match[str]) -> str:
    if (code := match.group(1)) is not None:
        return f"<code>{code}</code>"
    if (bold := match.group(2)) is not None:
        return f"<b>{bold}</b>"
    return f"<i>{match.group(3)}</i>"


def _convert_inline(text: str, *, quote: bool) -> str:
    inline = _TOKEN.sub(_replace, _html.escape(text, quote=quote))
    return _HEADING.sub(r"<b>\1</b>", inline)


def md_to_telegram_html(text: str, *, quote: bool = True) -> str:
    """Escape `text`, then convert the **bold** / *italic* / `code` subset,
    `#`-headings (→ bold) and scheme-whitelisted [label](url) links to
    Telegram HTML. The only tags in the result are the ones we emit, so the
    output is always valid Telegram HTML.

    `quote=False` skips `"`/`'` escaping in TEXT nodes (the href is always
    attribute-escaped) — for callers that re-post human speech, where
    `&#x27;` on every Uzbek apostrophe is noise (`libs.telegram.speech`).
    """
    parts: list[str] = []
    pos = 0
    for m in _LINK.finditer(text):
        parts.append(_convert_inline(text[pos : m.start()], quote=quote))
        href = _html.escape(m.group(2), quote=True)
        parts.append(
            f'<a href="{href}">{_convert_inline(m.group(1), quote=quote)}</a>'
        )
        pos = m.end()
    parts.append(_convert_inline(text[pos:], quote=quote))
    return "".join(parts)
