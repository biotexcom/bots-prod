"""md_to_telegram_html — escape-first Markdown→Telegram-HTML for the locked
subset (**bold**, *italic*, `code`). The only tags in the output are the ones
we emit, so the result is always valid Telegram HTML (cannot 400)."""

from __future__ import annotations

import re
import string

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from libs.core.i18n import _lang_var
from libs.telegram.markdown_html import md_to_telegram_html


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        # bold / italic / code
        ("**жирный**", "<b>жирный</b>"),
        ("*курсив*", "<i>курсив</i>"),
        ("`код`", "<code>код</code>"),
        # all three combined in one string
        ("**b** and *i* and `c`", "<b>b</b> and <i>i</i> and <code>c</code>"),
        # ordering: ** wins over single *
        ("**x**", "<b>x</b>"),
        # code span keeps inner * literal (code processed first)
        ("`a*b`", "<code>a*b</code>"),
        ("`a**b`", "<code>a**b</code>"),
        # unbalanced markers stay literal
        ("вес *5 кг", "вес *5 кг"),
        ("цена **5", "цена **5"),
        ("один ` бэктик", "один ` бэктик"),
        # escape-then-convert: a model "<" survives as &lt;, no raw tags injected
        ("вес <5 кг", "вес &lt;5 кг"),
        ("a < b & c > d", "a &lt; b &amp; c &gt; d"),
        # escaped metachar AND emphasis together
        ("**<5 кг**", "<b>&lt;5 кг</b>"),
        # empty + already-plain
        ("", ""),
        ("просто текст", "просто текст"),
        # markers do NOT cross a newline
        ("*line1\nline2*", "*line1\nline2*"),
        # multiline with per-line emphasis
        ("**a**\n**b**", "<b>a</b>\n<b>b</b>"),
        # headings (#..###### + space) → bold, hashes stripped (Telegram has no <h>)
        ("# Заголовок", "<b>Заголовок</b>"),
        ("## 💎 Список потенциальных", "<b>💎 Список потенциальных</b>"),
        ("### Основные возможности", "<b>Основные возможности</b>"),
        ("###### h6", "<b>h6</b>"),
        # heading line + body: only the heading line is bolded
        ("## Шапка\nобычный текст", "<b>Шапка</b>\nобычный текст"),
        ("текст\n### Заголовок\nещё", "текст\n<b>Заголовок</b>\nещё"),
        # trailing spaces after a heading are trimmed
        ("## Шапка   ", "<b>Шапка</b>"),
        # NOT a heading: no space after #, or 7+ hashes, or mid-line #
        ("#тег", "#тег"),
        ("#1 место", "#1 место"),
        ("####### слишком много", "####### слишком много"),
        ("цена за # товара", "цена за # товара"),
        # empty heading (hashes + space, nothing else) stays literal
        ("### ", "### "),
        # model metachar inside a heading is still escaped
        ("## вес <5 кг", "<b>вес &lt;5 кг</b>"),
    ],
)
def test_converts_subset(raw: str, expected: str) -> None:
    assert md_to_telegram_html(raw) == expected


def test_is_deterministic() -> None:
    text = "**b** *i* `c` <x>"
    assert md_to_telegram_html(text) == md_to_telegram_html(text)


def test_uz_branch_same_converter() -> None:
    # The converter is language-agnostic; assert it runs under the uz ContextVar.
    _lang_var.set("uz")
    assert md_to_telegram_html("**qalin**") == "<b>qalin</b>"


# The real safety property: no raw angle bracket survives except inside the
# tags WE emit (b/i/code + the whitelisted <a href="…">). Replaces the old
# html.unescape round-trip (which assumed escape-only and breaks now that
# * / ` convert).
_OUR_TAGS = re.compile(r'</?(?:b|i|code)>|<a href="[^"]*">|</a>')


@given(text=st.text(alphabet=st.characters(blacklist_categories=["Cs"]), max_size=400))
@settings(max_examples=200, deadline=None)
def test_output_has_no_stray_angle_brackets(text: str) -> None:
    out = md_to_telegram_html(text)
    stripped = _OUR_TAGS.sub("", out)
    assert "<" not in stripped
    assert ">" not in stripped


# --- links: [label](https://…) / [label](tg://user?id=…) — 1c §4.3 ---


def test_https_link() -> None:
    out = md_to_telegram_html("see [сайт](https://example.com/a?b=1)")
    assert out == 'see <a href="https://example.com/a?b=1">сайт</a>'


def test_tg_user_link() -> None:
    out = md_to_telegram_html("[Anna](tg://user?id=123)")
    assert out == '<a href="tg://user?id=123">Anna</a>'


def test_rejected_scheme_stays_literal() -> None:
    out = md_to_telegram_html("[x](javascript:alert(1))")
    assert "<a" not in out and "javascript:alert(1)" in out


def test_label_is_escaped_and_md_converted() -> None:
    out = md_to_telegram_html("[<b> & **x**](https://e.com)")
    assert out == '<a href="https://e.com">&lt;b&gt; &amp; <b>x</b></a>'


def test_url_amp_escaped() -> None:
    out = md_to_telegram_html("[a](https://e.com/?a=1&b=2)")
    assert 'href="https://e.com/?a=1&amp;b=2"' in out


@given(st.text(alphabet=string.ascii_letters + string.digits + " .,!?—:;абвгд\n"))
def test_plain_text_passes_through_unchanged(text: str) -> None:
    # Property (design §4.3 self-check): md-less, html-less text is byte-identical
    # after conversion — old plain-text payloads in accordions cannot change.
    assert md_to_telegram_html(text) == text


def test_quote_false_leaves_apostrophes_alone() -> None:
    """The relayed-speech path escapes with quote=False on purpose — Uzbek is
    apostrophe-heavy and &#x27; is wire noise (speech.py's own decision)."""
    assert md_to_telegram_html("ma'lumot", quote=False) == "ma'lumot"


def test_quote_default_is_unchanged() -> None:
    assert md_to_telegram_html("ma'lumot") == "ma&#x27;lumot"


def test_quote_false_still_escapes_angle_brackets() -> None:
    assert md_to_telegram_html("a < b", quote=False) == "a &lt; b"


def test_link_href_is_always_attribute_escaped() -> None:
    """I5: the href stays quote=True even under quote=False."""
    out = md_to_telegram_html('[x](https://e.com/?a="b")', quote=False)
    assert 'href="https://e.com/?a=&quot;b&quot;"' in out
