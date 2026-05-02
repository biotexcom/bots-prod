"""format_full_text_block — pure helper that emits <blockquote expandable>.

Tests RU/UZ language picking, empty input → empty string, HTML escape on
metachars, ≤500 char input passthrough, concatenation safety with trainee
text containing newlines, and a Hypothesis property test asserting that
any unicode input round-trips through html.escape + html.unescape unchanged.
"""

from __future__ import annotations

import html as _html

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from libs.i18n import _lang_var
from potential.features.potential_pipeline.render.full_text_block import (
    format_full_text_block,
)


def test_returns_blockquote_expandable_for_russian_when_lang_ru() -> None:
    _lang_var.set("ru")
    out = format_full_text_block(full_ru="Полный русский текст.", full_uz="Toliq matn.")
    assert out == "<blockquote expandable>Полный русский текст.</blockquote>"


def test_returns_blockquote_expandable_for_uzbek_when_lang_uz() -> None:
    _lang_var.set("uz")
    out = format_full_text_block(full_ru="Полный русский текст.", full_uz="Toliq matn.")
    assert out == "<blockquote expandable>Toliq matn.</blockquote>"


def test_returns_empty_string_when_both_full_fields_empty() -> None:
    _lang_var.set("ru")
    assert format_full_text_block(full_ru="", full_uz="") == ""


def test_falls_back_cross_lang_when_picked_lang_empty() -> None:
    _lang_var.set("ru")
    out = format_full_text_block(full_ru="", full_uz="Toliq matn.")
    assert out == "<blockquote expandable>Toliq matn.</blockquote>"


@pytest.mark.parametrize(
    ("raw", "escaped"),
    [
        ("<script>alert(1)</script>", "&lt;script&gt;alert(1)&lt;/script&gt;"),
        ("a & b", "a &amp; b"),
        ('"quoted"', "&quot;quoted&quot;"),
        ("a > b < c", "a &gt; b &lt; c"),
    ],
)
def test_escapes_html_metachars(raw: str, escaped: str) -> None:
    _lang_var.set("ru")
    out = format_full_text_block(full_ru=raw, full_uz="")
    assert out == f"<blockquote expandable>{escaped}</blockquote>"


def test_preserves_newlines_inside_blockquote() -> None:
    _lang_var.set("ru")
    text = "Линия 1.\nЛиния 2.\nЛиния 3."
    out = format_full_text_block(full_ru=text, full_uz="")
    assert out == f"<blockquote expandable>{text}</blockquote>"


@given(
    text=st.text(
        alphabet=st.characters(blacklist_categories=["Cs"]),
        min_size=0,
        max_size=500,
    ),
)
@settings(max_examples=100, deadline=None)
def test_hypothesis_format_full_text_block_never_crashes_and_round_trips(
    text: str,
) -> None:
    """Property: any input round-trips back through html.unescape.

    Per test-quality skill — property-based test catches HTML-escape edge
    cases (control chars, surrogate pairs, mixed metachar sequences) that
    parametrized examples miss.
    """
    _lang_var.set("ru")
    out = format_full_text_block(full_ru=text, full_uz="")
    if text:
        assert out.startswith("<blockquote expandable>")
        assert out.endswith("</blockquote>")
        body = out.removeprefix("<blockquote expandable>").removesuffix("</blockquote>")
        assert _html.unescape(body) == text
    else:
        assert out == ""
