"""plan_hint_texts — the remaining-plan accordion body (ф6 §4.2/§4.3-C/§4.4-2).

Turns a tuple of remaining `PlanStep`s into `(full_ru, full_uz)` ready for
`format_full_text_block`. One line per step; the step's `ActionIcon`
(TREATMENT / ANALYSES) opens each CONSECUTIVE same-type group and following
steps of that group omit it. `attributed=True` prefixes each line with the
Markdown bold label `**1-й врач:**` / `**2-й врач:**` (UZ: `1-shifokor` /
`2-shifokor`) for the merged two-doctor picture.

`full_ru`/`full_uz` are MARKDOWN — the accordion renders them through
`format_full_text_block` → `md_to_telegram_html`, which escapes raw HTML and
converts only `**bold**` to `<b>`. So labels are `**…**`, NOT literal `<b>…</b>`.
"""

from __future__ import annotations

from apps.potential.features.potential_pipeline.render.action_icon import ActionIcon
from apps.potential.services.track_state.verdict_plan import PlanDoctor, PlanStep

_ICON: dict[str, str] = {
    "treatment": ActionIcon.TREATMENT.value,
    "analyses": ActionIcon.ANALYSES.value,
}
_LABEL_RU: dict[PlanDoctor, str] = {"doctor_1st": "1-й врач", "doctor_2nd": "2-й врач"}
_LABEL_UZ: dict[PlanDoctor, str] = {
    "doctor_1st": "1-shifokor",
    "doctor_2nd": "2-shifokor",
}
# Markdown bold — md_to_telegram_html converts **…** to <b>…</b> in the accordion.


def plan_hint_texts(
    steps: tuple[PlanStep, ...], *, attributed: bool
) -> tuple[str, str]:
    """Render remaining steps into (full_ru, full_uz) Markdown accordion text."""
    if not steps:
        return ("", "")
    return (
        _render(steps, attributed=attributed, labels=_LABEL_RU, lang="ru"),
        _render(steps, attributed=attributed, labels=_LABEL_UZ, lang="uz"),
    )


def _render(
    steps: tuple[PlanStep, ...],
    *,
    attributed: bool,
    labels: dict[PlanDoctor, str],
    lang: str,
) -> str:
    lines: list[str] = []
    prev_kind: str | None = None
    for s in steps:
        icon = f"{_ICON[s.step]} " if s.step != prev_kind else ""
        prev_kind = s.step
        label = f"**{labels[s.doctor]}:** " if attributed else ""
        text = (s.text_uz or s.text_ru) if lang == "uz" else s.text_ru
        lines.append(f"{icon}{label}{text}")
    return "\n".join(lines)
