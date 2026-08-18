"""fix-4 F2-08 + owner 2026-08-18 — plan_hint_texts: icon = a GROUP HEADER.

Owner 2026-07-21: «мне бы нравился один смайлик на лечение и один на анализы, а
кто что назначил просто знает мозг если его спросит менеджер» — group by the
KIND of work across both doctors, no doctor attribution. Owner 2026-08-18: the
icon opens its BLOCK (one 🤒, every treatment below it; one 🧪 for analyses), a
blank line separates the blocks, and the analyses block carries the WHEN
framing — «После лечения пересдать:» when treatment rides alongside, bare
«Пересдать:» otherwise («так же с анализами»).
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
    # Steps arrive doctor-first (`_latest_plans` sorts by _DOCTOR_RANK); the
    # type grouping must merge both doctors' work under one icon each, with a
    # blank line between the blocks and the after-treatment opener on analyses.
    steps = (
        _s(1, "treatment", "doctor_1st", "препараты железа, курс 1 месяц."),
        _s(2, "analyses", "doctor_1st", "общий анализ крови."),
        _s(1, "treatment", "doctor_2nd", "антибиотик 10 дней."),
        _s(2, "analyses", "doctor_2nd", "мазок на флору."),
    )
    ru, _uz = plan_hint_texts(steps)
    assert ru == (
        "🤒 препараты железа, курс 1 месяц.\n"
        "антибиотик 10 дней.\n"
        "\n"
        "🧪 После лечения пересдать:\n"
        "общий анализ крови.\n"
        "мазок на флору."
    )


def test_a_single_retake_rides_inline_after_the_opener() -> None:
    steps = (
        _s(1, "treatment", "doctor_1st", "антибиотик 10 дней."),
        _s(2, "analyses", "doctor_1st", "мазок на флору."),
    )
    ru, _uz = plan_hint_texts(steps)
    assert ru == "🤒 антибиотик 10 дней.\n\n🧪 После лечения пересдать: мазок на флору."


def test_analyses_without_treatment_use_the_bare_opener() -> None:
    # No treatment in the plan → nothing to wait out; «Пересдать:» alone.
    steps = (
        _s(1, "analyses", "doctor_1st", "общий анализ крови."),
        _s(2, "analyses", "doctor_2nd", "мазок на флору."),
    )
    ru, _uz = plan_hint_texts(steps)
    assert ru == "🧪 Пересдать:\nобщий анализ крови.\nмазок на флору."


def test_no_doctor_attribution_survives_anywhere() -> None:
    steps = (
        _s(1, "treatment", "doctor_1st", "препараты железа."),
        _s(1, "analyses", "doctor_2nd", "мазок на флору."),
    )
    ru, uz = plan_hint_texts(steps)
    for text in (ru, uz):
        assert "врач" not in text
        assert "shifokor" not in text
        assert "**" not in text  # the bold labels were the only markdown here


def test_the_original_order_survives_inside_each_type_group() -> None:
    # Grouping never reorders a doctor's own sequence inside its block.
    steps = (
        _s(2, "treatment", "doctor_1st", "второе лекарство."),
        _s(1, "treatment", "doctor_1st", "первое лекарство."),
    )
    ru, _uz = plan_hint_texts(steps)
    assert ru == "🤒 второе лекарство.\nпервое лекарство."


def test_a_hint_carries_no_raw_html_into_the_accordion() -> None:
    steps = (_s(1, "analyses", "doctor_2nd", "мазок на флору."),)
    ru, _uz = plan_hint_texts(steps)
    rendered = format_full_text_block(full_ru=ru, full_uz="")
    assert "🧪 Пересдать: мазок на флору." in rendered
    assert "&lt;b&gt;" not in rendered


def test_a_single_doctors_step_keeps_its_icon() -> None:
    steps = (_s(1, "treatment", "doctor_1st", "препараты железа."),)
    ru, _uz = plan_hint_texts(steps)
    assert ru == "🤒 препараты железа."


def test_uz_branch_uses_uz_text_and_uz_opener() -> None:
    steps = (
        _s(1, "treatment", "doctor_1st", "антибиотик.", "antibiotik."),
        _s(2, "analyses", "doctor_1st", "мазок на флору.", "flora uchun surtma."),
    )
    _ru, uz = plan_hint_texts(steps)
    assert uz == (
        "🤒 antibiotik.\n\n🧪 Davolanishdan keyin qayta topshirish: flora uchun surtma."
    )


def test_empty_steps() -> None:
    assert plan_hint_texts(()) == ("", "")
