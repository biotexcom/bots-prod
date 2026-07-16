"""ф6 T2 — plan_hint_texts: grouped-icon + doctor-attribution accordion text."""

from __future__ import annotations

from apps.potential.features.potential_pipeline.render.full_text_block import (
    format_full_text_block,
)
from apps.potential.features.potential_pipeline.render.verdict_plan_hint import (
    plan_hint_texts,
)
from apps.potential.services.track_state.verdict_plan import PlanStep


def _s(order: int, step: str, doctor: str, text_ru: str, text_uz: str = "") -> PlanStep:
    return PlanStep(
        order=order,
        step=step,  # type: ignore[arg-type]
        text_ru=text_ru,
        text_uz=text_uz,
        closing=False,
        doctor=doctor,  # type: ignore[arg-type]
        verdict_event_id=3,
        started=False,
        done=False,
    )


def test_attributed_grouped_icons() -> None:
    steps = (
        _s(1, "treatment", "doctor_1st", "препараты железа, курс 1 месяц."),
        _s(1, "treatment", "doctor_2nd", "антибиотик 10 дней."),
        _s(2, "analyses", "doctor_2nd", "пересдать мазок после лечения."),
    )
    ru, _uz = plan_hint_texts(steps, attributed=True)
    # full_ru is MARKDOWN — labels are **bold**, rendered to <b> by the accordion.
    assert ru == (
        "🤒 **1-й врач:** препараты железа, курс 1 месяц.\n"
        "**2-й врач:** антибиотик 10 дней.\n"
        "🧪 **2-й врач:** пересдать мазок после лечения."
    )


def test_markdown_labels_render_as_bold_in_accordion() -> None:
    # The rendered form (design/parent §4.4-2 <b>…</b>) comes out of the accordion.
    steps = (_s(1, "analyses", "doctor_2nd", "пересдать мазок."),)
    ru, _uz = plan_hint_texts(steps, attributed=True)
    rendered = format_full_text_block(full_ru=ru, full_uz="")
    assert "<b>2-й врач:</b>" in rendered
    assert "&lt;b&gt;" not in rendered


def test_unattributed_single_doctor() -> None:
    steps = (_s(1, "treatment", "doctor_1st", "препараты железа."),)
    ru, _uz = plan_hint_texts(steps, attributed=False)
    assert ru == "🤒 препараты железа."


def test_uz_branch_uses_uz_text_and_labels() -> None:
    steps = (
        _s(1, "analyses", "doctor_2nd", "пересдать мазок.",
           "mazokni qayta topshirish."),
    )
    _ru, uz = plan_hint_texts(steps, attributed=True)
    assert uz == "🧪 **2-shifokor:** mazokni qayta topshirish."


def test_empty_steps() -> None:
    assert plan_hint_texts((), attributed=True) == ("", "")
