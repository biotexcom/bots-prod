"""ф6 T2 — plan_hint_texts: grouped-icon + doctor-attribution accordion text."""

from __future__ import annotations

from apps.potential.features.potential_pipeline.render.verdict_plan_hint import (
    plan_hint_texts,
)
from apps.potential.services.track_state.verdict_plan import PlanDoctor, PlanStep


def _s(order: int, step: str, doctor: str, text_ru: str, text_uz: str = "") -> PlanStep:
    return PlanStep(
        order=order,
        step=step,  # type: ignore[arg-type]
        text_ru=text_ru,
        text_uz=text_uz,
        closing=False,
        doctor=doctor,  # type: ignore[arg-type]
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
    assert ru == (
        "🤒 <b>1-й врач:</b> препараты железа, курс 1 месяц.\n"
        "<b>2-й врач:</b> антибиотик 10 дней.\n"
        "🧪 <b>2-й врач:</b> пересдать мазок после лечения."
    )


def test_unattributed_single_doctor() -> None:
    steps = (_s(1, "treatment", "doctor_1st", "препараты железа."),)
    ru, _uz = plan_hint_texts(steps, attributed=False)
    assert ru == "🤒 препараты железа."


def test_uz_branch_uses_uz_text_and_labels() -> None:
    steps = (_s(1, "analyses", "doctor_2nd", "пересдать мазок.", "mazokni qayta topshirish."),)
    _ru, uz = plan_hint_texts(steps, attributed=True)
    assert uz == "🧪 <b>2-shifokor:</b> mazokni qayta topshirish."


def test_empty_steps() -> None:
    assert plan_hint_texts((), attributed=True) == ("", "")
