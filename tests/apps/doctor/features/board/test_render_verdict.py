"""ф5 §4.8: what a decided case LOOKS like — the caption tail and the topic-title
glyphs. Both are derived from the recorded kind + the plan's components, never
from the brain's words."""

from __future__ import annotations

import pytest

from apps.doctor.features.board.render import topic_title, verdict_glyphs, verdict_tail
from libs.doctor_link import DoctorVerdictKind


@pytest.mark.parametrize(
    ("kind", "has_plan", "expected"),
    [
        (DoctorVerdictKind.APPROVED, False, "· 🟢 Подходит"),
        (DoctorVerdictKind.APPROVED, True, "· 🟢🤒 Подходит, лечение"),
        (DoctorVerdictKind.CURE_FIRST, True, "· 🤒🧪 Лечение и анализы"),
        (
            DoctorVerdictKind.PRELIMINARY_APPROVED,
            True,
            "· 🧪 Предварительно подходит",
        ),
        (DoctorVerdictKind.REJECTED, False, "· 🔴 Не подходит"),
    ],
)
def test_caption_tail_matrix(
    kind: DoctorVerdictKind, has_plan: bool, expected: str
) -> None:
    assert verdict_tail(kind, has_plan=has_plan) == expected


@pytest.mark.parametrize(
    ("kind", "treatment", "analyses", "expected"),
    [
        (DoctorVerdictKind.APPROVED, False, False, "🟢"),
        (DoctorVerdictKind.APPROVED, True, False, "🟢🤒"),
        (DoctorVerdictKind.APPROVED, False, True, "🟢🧪"),
        (DoctorVerdictKind.APPROVED, True, True, "🟢🤒🧪"),
        (
            DoctorVerdictKind.CURE_FIRST,
            True,
            False,
            "🤒",
        ),  # no circle until he approves her
        (DoctorVerdictKind.CURE_FIRST, True, True, "🤒🧪"),
        (DoctorVerdictKind.CURE_FIRST, False, True, "🧪"),
        # fix-4 F2-68 case-2: «предварительно подходит» — no circle, 🧪 for what
        # she still owes (the state cannot exist without an analyses step).
        (DoctorVerdictKind.PRELIMINARY_APPROVED, False, True, "🧪"),
        (DoctorVerdictKind.REJECTED, False, False, "🔴"),
    ],
)
def test_topic_title_glyph_matrix(
    kind: DoctorVerdictKind, treatment: bool, analyses: bool, expected: str
) -> None:
    assert (
        verdict_glyphs(kind, has_treatment=treatment, has_analyses=analyses) == expected
    )


def test_the_nine_case_2_title_states_are_complete() -> None:
    """F2-68 §1: the owner's own table — 🔵 ждёт · 🟢 подходит · 🟢🤒 +лечение ·
    🟢🧪 +досдача · 🟢🤒🧪 всё вместе · 🤒 сначала лечение · 🧪 предварительно
    подходит · 🤒🧪 лечение+досдача · 🔴 не подходит."""
    states = {
        topic_title(passport_name=None, girl_name="X", manager=None).split()[0]
    } | {
        verdict_glyphs(kind, has_treatment=treatment, has_analyses=analyses)
        for kind, treatment, analyses in (
            (DoctorVerdictKind.APPROVED, False, False),
            (DoctorVerdictKind.APPROVED, True, False),
            (DoctorVerdictKind.APPROVED, False, True),
            (DoctorVerdictKind.APPROVED, True, True),
            (DoctorVerdictKind.CURE_FIRST, True, False),
            (DoctorVerdictKind.CURE_FIRST, True, True),
            (DoctorVerdictKind.PRELIMINARY_APPROVED, False, True),
            (DoctorVerdictKind.REJECTED, False, False),
        )
    }
    assert states == {"🔵", "🟢", "🟢🤒", "🟢🧪", "🟢🤒🧪", "🤒", "🤒🧪", "🧪", "🔴"}


def test_topic_title_waits_in_blue_then_wears_the_verdict() -> None:
    waiting = topic_title(
        passport_name="Каримова Камила Анваровна",
        girl_name="Камила",
        manager="Айнура",
    )
    assert waiting == "🔵 Каримова К.А. (Айнура)"
    decided = topic_title(
        passport_name="Каримова Камила Анваровна",
        girl_name="Камила",
        manager="Айнура",
        glyphs="🤒🧪",
    )
    assert decided == "🤒🧪 Каримова К.А. (Айнура)"
