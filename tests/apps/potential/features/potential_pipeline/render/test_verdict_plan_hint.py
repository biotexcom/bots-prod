"""fix-4 F2-08 — plan_hint_texts: ONE icon per TYPE, no doctor attribution.

Owner 2026-07-21: «мне бы нравился один смайлик на лечение и один на анализы, а
кто что назначил просто знает мозг если его спросит менеджер» — group by the
KIND of work (one 🤒 for every medicine, one 🧪 for every analysis) across both
doctors, and drop the «1-й врач / 2-й врач» labels entirely; attribution lives
in the brain and is voiced on request.
"""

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


def test_plan_hint_groups_by_type_across_doctors() -> None:
    # Steps arrive doctor-first (`_latest_plans` sorts by _DOCTOR_RANK), so
    # without the type sort the icons can never merge across doctors.
    steps = (
        _s(1, "treatment", "doctor_1st", "препараты железа, курс 1 месяц."),
        _s(2, "analyses", "doctor_1st", "ОАК повторно."),
        _s(1, "treatment", "doctor_2nd", "антибиотик 10 дней."),
        _s(2, "analyses", "doctor_2nd", "пересдать мазок после лечения."),
    )
    ru, _uz = plan_hint_texts(steps)
    assert ru == (
        "🤒 препараты железа, курс 1 месяц.\n"
        "антибиотик 10 дней.\n"
        "🧪 ОАК повторно.\n"
        "пересдать мазок после лечения."
    )


def test_no_doctor_attribution_survives_anywhere() -> None:
    steps = (
        _s(1, "treatment", "doctor_1st", "препараты железа."),
        _s(1, "analyses", "doctor_2nd", "пересдать мазок."),
    )
    ru, uz = plan_hint_texts(steps)
    for text in (ru, uz):
        assert "врач" not in text
        assert "shifokor" not in text
        assert "**" not in text  # the bold labels were the only markdown here


def test_the_original_order_survives_inside_each_type_group() -> None:
    # A STABLE sort: only the type moves, never the doctor's own sequence.
    steps = (
        _s(2, "treatment", "doctor_1st", "второе лекарство."),
        _s(1, "treatment", "doctor_1st", "первое лекарство."),
    )
    ru, _uz = plan_hint_texts(steps)
    assert ru == "🤒 второе лекарство.\nпервое лекарство."


def test_a_hint_carries_no_raw_html_into_the_accordion() -> None:
    steps = (_s(1, "analyses", "doctor_2nd", "пересдать мазок."),)
    ru, _uz = plan_hint_texts(steps)
    rendered = format_full_text_block(full_ru=ru, full_uz="")
    assert "🧪 пересдать мазок." in rendered
    assert "&lt;b&gt;" not in rendered


def test_a_single_doctors_step_keeps_its_icon() -> None:
    steps = (_s(1, "treatment", "doctor_1st", "препараты железа."),)
    ru, _uz = plan_hint_texts(steps)
    assert ru == "🤒 препараты железа."


def test_uz_branch_uses_uz_text() -> None:
    steps = (
        _s(
            1,
            "analyses",
            "doctor_2nd",
            "пересдать мазок.",
            "mazokni qayta topshirish.",
        ),
    )
    _ru, uz = plan_hint_texts(steps)
    assert uz == "🧪 mazokni qayta topshirish."


def test_empty_steps() -> None:
    assert plan_hint_texts(()) == ("", "")
