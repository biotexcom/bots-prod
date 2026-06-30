"""format_full_text_block — pure helper that emits <blockquote expandable>.

Tests RU/UZ language picking, empty input → empty string, HTML escape on
metachars, Markdown subset conversion (**bold**/*italic*/`code`),
concatenation safety with trainee text containing newlines, and a Hypothesis
property asserting the blockquote body never carries a stray angle bracket.
"""

from __future__ import annotations

import re

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from apps.potential.features.potential_pipeline.render.full_text_block import (
    format_full_text_block,
)
from libs.core.i18n import _lang_var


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


def test_converts_markdown_bold_inside_blockquote() -> None:
    _lang_var.set("ru")
    out = format_full_text_block(full_ru="**жирный** текст", full_uz="")
    assert out == "<blockquote expandable><b>жирный</b> текст</blockquote>"


def test_converts_code_chip_inside_blockquote() -> None:
    _lang_var.set("ru")
    out = format_full_text_block(full_ru="нажми `[🟢 Улетела]`", full_uz="")
    assert out == "<blockquote expandable>нажми <code>[🟢 Улетела]</code></blockquote>"


def test_model_angle_bracket_escaped_inside_blockquote() -> None:
    _lang_var.set("ru")
    out = format_full_text_block(full_ru="вес <5 кг", full_uz="")
    assert out == "<blockquote expandable>вес &lt;5 кг</blockquote>"


_OUR_TAGS = re.compile(r"</?(?:b|i|code)>")


@given(
    text=st.text(
        alphabet=st.characters(blacklist_categories=["Cs"]),
        min_size=0,
        max_size=500,
    ),
)
@settings(max_examples=100, deadline=None)
def test_hypothesis_blockquote_body_has_no_stray_angle_brackets(text: str) -> None:
    """Property: inside the blockquote the only angle brackets are our own
    <b>/<i>/<code> tags — a model '<' can never inject or break the parser."""
    _lang_var.set("ru")
    out = format_full_text_block(full_ru=text, full_uz="")
    if not text:
        assert out == ""
        return
    body = out.removeprefix("<blockquote expandable>").removesuffix("</blockquote>")
    stripped = _OUR_TAGS.sub("", body)
    assert "<" not in stripped
    assert ">" not in stripped
