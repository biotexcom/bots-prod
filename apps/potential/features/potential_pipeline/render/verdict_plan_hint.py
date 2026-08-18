"""plan_hint_texts — the remaining-plan accordion body (ф6 §4.2/§4.3-C/§4.4-2).

Turns a tuple of remaining `PlanStep`s into `(full_ru, full_uz)` ready for
`format_full_text_block`. Steps are grouped by the KIND of work: every
treatment under ONE treatment icon, then every analysis under ONE analyses
icon, across BOTH doctors (fix-4 F2-08 + owner 2026-08-18: the icon is a
GROUP HEADER, one per block, never per step; a blank line separates the
blocks). When treatment rides alongside, the analyses block opens with the
after-treatment framing («После лечения пересдать: …») — the doctor's words
say WHAT to retake, the render says WHEN.

There is no doctor attribution in this text: it lived here as `**1-й врач:**` /
`**2-й врач:**` labels until fix-4 and the owner removed it — attribution lives
in the brain and is voiced to the manager on request.

`full_ru`/`full_uz` are MARKDOWN — the accordion renders them through
`format_full_text_block` → `md_to_telegram_html`, which escapes raw HTML.
"""

from __future__ import annotations

from apps.potential.features.potential_pipeline.render.action_icon import ActionIcon
from apps.potential.services.track_state.verdict_plan import PlanStep

_ICON: dict[str, str] = {
    "treatment": ActionIcon.TREATMENT.value,
    "analyses": ActionIcon.ANALYSES.value,
}


def plan_hint_texts(steps: tuple[PlanStep, ...]) -> tuple[str, str]:
    """Render remaining steps into (full_ru, full_uz) Markdown accordion text."""
    if not steps:
        return ("", "")
    return (_render(steps, lang="ru"), _render(steps, lang="uz"))


def _retake_opener(*, has_treatment: bool, lang: str) -> str:
    """The analyses block's opening words — the render owns the WHEN framing."""
    if lang == "uz":
        return (
            "Davolanishdan keyin qayta topshirish:"
            if has_treatment
            else "Qayta topshirish:"
        )
    return "После лечения пересдать:" if has_treatment else "Пересдать:"


def _render(steps: tuple[PlanStep, ...], *, lang: str) -> str:
    def text_of(s: PlanStep) -> str:
        return (s.text_uz or s.text_ru) if lang == "uz" else s.text_ru

    treatment = [text_of(s) for s in steps if s.step == "treatment"]
    analyses = [text_of(s) for s in steps if s.step == "analyses"]
    blocks: list[str] = []
    if treatment:
        blocks.append(f"{_ICON['treatment']} " + "\n".join(treatment))
    if analyses:
        opener = _retake_opener(has_treatment=bool(treatment), lang=lang)
        if len(analyses) == 1:
            blocks.append(f"{_ICON['analyses']} {opener} {analyses[0]}")
        else:
            blocks.append(f"{_ICON['analyses']} {opener}\n" + "\n".join(analyses))
    return "\n\n".join(blocks)
