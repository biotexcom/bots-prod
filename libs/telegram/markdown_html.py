"""Convert a locked Markdown subset to Telegram HTML, safely.

The bot's global parse_mode is HTML (libs/providers/infra.py). The LLM is
instructed to emit Markdown (**bold**, *italic*, `code`). This converter
escapes the text FIRST, then emits ONLY <b>/<i>/<code> tags — so the only
angle brackets in the result are the ones we generate, and the output is
always valid Telegram HTML that cannot raise "can't parse entities".

Subset: **bold**, *italic*, `code`, and `#`..`######` headings (rendered as
bold — Telegram HTML has no heading tag). No _underscore_, ~~strike~~, or
links — they add mangling risk on medical text.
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


def _replace(match: re.Match[str]) -> str:
    if (code := match.group(1)) is not None:
        return f"<code>{code}</code>"
    if (bold := match.group(2)) is not None:
        return f"<b>{bold}</b>"
    return f"<i>{match.group(3)}</i>"


def md_to_telegram_html(text: str) -> str:
    """Escape `text`, then convert the **bold** / *italic* / `code` subset and
    `#`-headings (→ bold) to Telegram HTML. The only tags in the result are the
    ones we emit, so the output is always valid Telegram HTML."""
    inline = _TOKEN.sub(_replace, _html.escape(text))
    return _HEADING.sub(r"<b>\1</b>", inline)
