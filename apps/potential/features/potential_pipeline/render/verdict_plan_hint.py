"""plan_hint_texts — the remaining-plan accordion body (ф6 §4.2/§4.3-C/§4.4-2).

Turns a tuple of remaining `PlanStep`s into `(full_ru, full_uz)` ready for
`format_full_text_block`. One line per step, grouped by the KIND of work: every
treatment first under ONE treatment icon, then every analysis under ONE analyses
icon, across BOTH doctors (fix-4 F2-08, owner 2026-07-21 — «один смайлик на
лечение и один на анализы, а кто что назначил просто знает мозг если его
спросит менеджер»). Both icons come from `ActionIcon`, never a literal.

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
# Treatment before analyses — the design's own §4.4-2 example order. `sorted` is
# STABLE, so each doctor's own sequence survives inside its type group.
_STEP_ORDER: dict[str, int] = {"treatment": 0, "analyses": 1}


def plan_hint_texts(steps: tuple[PlanStep, ...]) -> tuple[str, str]:
    """Render remaining steps into (full_ru, full_uz) Markdown accordion text."""
    if not steps:
        return ("", "")
    by_type = sorted(steps, key=lambda s: _STEP_ORDER[s.step])
    return (_render(by_type, lang="ru"), _render(by_type, lang="uz"))


def _render(steps: list[PlanStep], *, lang: str) -> str:
    lines: list[str] = []
    prev_kind: str | None = None
    for s in steps:
        icon = f"{_ICON[s.step]} " if s.step != prev_kind else ""
        prev_kind = s.step
        text = (s.text_uz or s.text_ru) if lang == "uz" else s.text_ru
        lines.append(f"{icon}{text}")
    return "\n".join(lines)
