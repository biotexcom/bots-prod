"""F2-59 manager side (owner 2026-07-27, «записывай»): the doctor-verdict
accordion OPENS with a BOLD label naming the outcome in full.

«Подходит» · «Подходит и лечение» · «Подходит и досдача» · «Предварительно
подходит» · «Сначала лечение» · «Не подходит» — on its own line, with the
doctor's words and prescriptions below in regular font. The RENDER bolds it
(fix phases 1–5 are code-only), and card and list are identical because they
share one builder since T9.

Ruling 2 of the same message — 🤒 treatment ABOVE 🧪 analyses — is already how the
code renders, so it is a NO-OP here and gets a drift-lock instead: it SUPERSEDES
F2-68 case-2's «анализы выше лечения», and this test is what stops a future
reader «fixing» it back.
"""

from __future__ import annotations

from typing import assert_never

import pytest

from apps.potential.features.potential_pipeline.render.verdict_plan_hint import (
    plan_hint_texts,
)
from apps.potential.features.potential_pipeline.templates.analysis_templates import (
    VerdictLabel,
    verdict_label_line,
)
from apps.potential.services.track_state.verdict_plan import PlanStep

_EXPECTED_RU = {
    VerdictLabel.APPROVED: "**Подходит**",
    VerdictLabel.APPROVED_TREATMENT: "**Подходит и лечение**",
    VerdictLabel.APPROVED_RETAKE: "**Подходит и досдача**",
    VerdictLabel.PRELIMINARY: "**Предварительно подходит**",
    VerdictLabel.CURE_FIRST: "**Сначала лечение**",
    VerdictLabel.REJECTED: "**Не подходит**",
}


@pytest.mark.parametrize("label", list(VerdictLabel))
def test_every_label_renders_bold_on_its_own_line(label: VerdictLabel) -> None:
    line = verdict_label_line(label)
    assert line == _EXPECTED_RU[label]
    assert "\n" not in line


def test_the_label_set_is_exhaustive() -> None:
    """`assert_never` on the enum: a NEW outcome cannot be forgotten here."""
    for label in VerdictLabel:
        match label:
            case (
                VerdictLabel.APPROVED
                | VerdictLabel.APPROVED_TREATMENT
                | VerdictLabel.APPROVED_RETAKE
                | VerdictLabel.PRELIMINARY
                | VerdictLabel.CURE_FIRST
                | VerdictLabel.REJECTED
            ):
                continue
            case _:  # pragma: no cover - the point is that it is unreachable
                assert_never(label)


def test_treatment_paragraph_precedes_analyses() -> None:
    """Ruling 2 drift-lock. F2-68 case-2 said «всё вместе: анализы выше
    лечения»; the owner re-decided LIVE on 2026-07-27 («да пусть так и будет —
    лечение выше анализов») after seeing the shipped order. 🤒 stays above 🧪.
    """

    def _step(order: int, kind: str, ru: str) -> PlanStep:
        return PlanStep(
            order=order,
            step=kind,  # type: ignore[arg-type]
            text_ru=ru,
            text_uz=ru,
            closing=False,
            doctor="doctor_1st",
            verdict_event_id=1,
            started=False,
            done=False,
        )

    # analyses FIRST in the source order — the renderer must still print 🤒 first.
    steps = (
        _step(1, "analyses", "сдать анализы"),
        _step(2, "treatment", "азитромицин"),
    )
    ru, _uz = plan_hint_texts(steps)
    assert ru.index("🤒") < ru.index("🧪"), ru


def test_the_legacy_treatment_needed_verdict_gets_the_treatment_label() -> None:
    """Post-work (reviewer fan-out): `record_verdict_treatment` still writes the
    legacy `treatment_needed` — approval WITH prescribed treatment, written as
    ANALYSIS_RESULT + ACTION_SCHEDULED(treatment) in ONE batch — and its sibling
    legacy value `ok` IS mapped, so falling to None here silently dropped the
    bold opener for a live verdict. The truthful label is «Подходит и лечение»:
    the flow approves and treats, it never orders a re-check the way a conveyor
    `cure_first` does."""
    from apps.potential.features.potential_pipeline.templates import (
        analysis_templates,
    )

    label = analysis_templates.verdict_label_for(
        "treatment_needed", has_treatment=False, has_retake=False
    )
    assert label is VerdictLabel.APPROVED_TREATMENT
