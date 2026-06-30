"""S47 — ListTemplates.row renders CandidateListView format."""

from __future__ import annotations

from collections.abc import Generator

import pytest

from apps.potential.features.potential_pipeline.render.formatting import (
    CandidateListView,
    ListExpandable,
)
from apps.potential.features.potential_pipeline.templates.list import ListTemplates
from libs.core.i18n import _lang_var


@pytest.fixture(autouse=True)
def _reset_lang() -> Generator[None]:
    token = _lang_var.set("ru")
    yield
    _lang_var.reset(token)


def test_new_renders_name_with_emoji() -> None:
    result = ListTemplates.row(index=1, name="Амина", is_new=True)
    assert "🆕" in result
    assert "<b>" in result


def test_view_one_line_no_expandables() -> None:
    view = CandidateListView(
        main_line="🧪 22 мая через 2 дн.",
        is_overdue=False,
        expandables=[],
    )
    result = ListTemplates.row(index=2, name="Дилнора", view=view)
    assert "↳ 🧪" in result
    assert "⚠️" not in result


def test_view_with_overdue_prefix() -> None:
    view = CandidateListView(
        main_line="🧪 22 мая через 2 дн.",
        is_overdue=True,
        expandables=[],
    )
    result = ListTemplates.row(index=3, name="Камола", view=view)
    assert "⚠️" in result


def test_view_with_expandable_no_icon() -> None:
    view = CandidateListView(
        main_line="🧪 22 мая через 2 дн.",
        is_overdue=False,
        expandables=[
            ListExpandable(icon="", full_ru="перенос из-за болезни", full_uz="")
        ],
    )
    result = ListTemplates.row(index=4, name="Амина", view=view)
    assert "<blockquote expandable>" in result
    assert "перенос из-за болезни" in result


def test_view_with_expandable_with_icon() -> None:
    view = CandidateListView(
        main_line="🧪 22 мая через 2 дн.",
        is_overdue=False,
        expandables=[
            ListExpandable(icon="🤒", full_ru="антибиотики", full_uz="antibiotiklar"),
        ],
    )
    result = ListTemplates.row(index=5, name="Зарина", view=view)
    assert "<blockquote expandable>🤒 антибиотики</blockquote>" in result


def test_expandable_html_escapes_user_text() -> None:
    view = CandidateListView(
        main_line="🧪 22 мая",
        is_overdue=False,
        expandables=[ListExpandable(icon="", full_ru="text <b>bold</b>", full_uz="")],
    )
    result = ListTemplates.row(index=6, name="X", view=view)
    assert "&lt;b&gt;" in result


def test_expandable_renders_markdown_bold() -> None:
    view = CandidateListView(
        main_line="🧪 22 мая",
        is_overdue=False,
        expandables=[ListExpandable(icon="", full_ru="**жирный**", full_uz="")],
    )
    result = ListTemplates.row(index=8, name="X", view=view)
    assert "<b>жирный</b>" in result
    assert "**жирный**" not in result


def test_uz_branch_uses_full_uz() -> None:
    _lang_var.set("uz")
    view = CandidateListView(
        main_line="🧪 22 may",
        is_overdue=False,
        expandables=[ListExpandable(icon="", full_ru="рус", full_uz="узб")],
    )
    result = ListTemplates.row(index=7, name="X", view=view)
    assert "узб" in result


def test_idle_fallback_with_state_lines() -> None:
    result = ListTemplates.row(
        index=8,
        name="Нодира",
        state_lines=["💤 ✅ 🌙 5 мая"],
    )
    assert "↳ 💤" in result


# ---------- B8 (smart-normalizer): program icon prefix ----------


def test_row_program_icon_glued_to_overdue() -> None:
    view = CandidateListView(
        main_line="🧪 22 мая через 2 дн.", is_overdue=True, expandables=[]
    )
    result = ListTemplates.row(index=1, name="Name", view=view, program_icon="🤰🥚")
    assert result.startswith("1. ⚠️🤰🥚 <b>Name</b>")


def test_row_program_icon_only_no_overdue() -> None:
    view = CandidateListView(
        main_line="🧪 22 мая через 2 дн.", is_overdue=False, expandables=[]
    )
    result = ListTemplates.row(index=1, name="Name", view=view, program_icon="🤰")
    assert result.startswith("1. 🤰 <b>Name</b>")
    assert "⚠️" not in result


def test_row_overdue_only_when_no_icon() -> None:
    view = CandidateListView(
        main_line="🧪 22 мая через 2 дн.", is_overdue=True, expandables=[]
    )
    result = ListTemplates.row(index=1, name="Name", view=view, program_icon="")
    assert result.startswith("1. ⚠️ <b>Name</b>")


def test_row_new_ignores_program_icon() -> None:
    result = ListTemplates.row(index=1, name="Name", is_new=True, program_icon="🤰🥚")
    assert result == "1. <b>Name</b> 🆕"


def test_row_state_lines_carry_program_icon() -> None:
    result = ListTemplates.row(
        index=1, name="Name", state_lines=["💤 idle"], program_icon="🥚"
    )
    assert result.startswith("1. 🥚 <b>Name</b>")
