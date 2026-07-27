from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from typing import TYPE_CHECKING, Final, Protocol

from apps.potential.features.potential_pipeline.render.weekday import (
    format_day_month_short,
)
from apps.potential.features.potential_pipeline.templates.analysis_templates import (
    ReceiveTemplates,
    verdict_label_for,
    verdict_label_line,
)

if TYPE_CHECKING:
    from apps.potential.models.card_data import PotentialCardData
    from apps.potential.services.track_state.verdict_plan import (
        PlanDoctor,
        VerdictPlanState,
    )


@dataclass(frozen=True, slots=True)
class TrackLine:
    sort_date: date
    text: str
    full_ru: str = ""
    full_uz: str = ""


def build_doctor_wait_line(sent_on: date, icon: str, today: date) -> TrackLine:
    """The ф4 conveyor blue «ждём заключение» wait line (SENT_TO_DOCTOR fold).

    Shared by both doctor renderers — only the doctor icon differs.
    """
    fmt = format_day_month_short(sent_on, today=today)
    if sent_on >= today:
        tail = ReceiveTemplates.waiting_conclusion()
    else:
        tail = ReceiveTemplates.waiting_conclusion_days((today - sent_on).days)
    return TrackLine(sort_date=sent_on, text=f"🔵 {icon} {fmt} {tail}")


def compose_accordion_body(summary: str, hints: str, label: str = "") -> str:
    """The doctor's accordion: BOLD outcome label, the brain's live summary, then
    the plan hints — each separated by a blank line.

    fix-5 F2-59 (owner 2026-07-27): the label opens the body and names the
    outcome in full, so the manager reads the verdict before the prose. It is
    optional so every non-verdict caller composes byte-identically to before;
    likewise either of the other halves may be absent (a legacy verdict has no
    summary, a bare «подходит» has no plan steps)."""
    parts = [part for part in (label, summary, hints) if part]
    return "\n\n".join(parts)


class _HasVerdict(Protocol):
    """The one field `verdict_opener` reads — `Doctor1stState` and
    `Doctor2ndState` both satisfy it without sharing a base class. A property,
    not an attribute: the states are frozen dataclasses, so their fields are
    read-only and would not satisfy a settable Protocol member."""

    @property
    def verdict(self) -> str | None: ...


def verdict_opener(
    state: _HasVerdict, plan: VerdictPlanState, stage: PlanDoctor
) -> str:
    """F2-59: the BOLD outcome label that opens THIS doctor's accordion.

    Both doctor-line builders compose it identically off their own stage's
    remaining steps — the only difference was the stage name, so it lives here
    beside `compose_accordion_body`, its only consumer.
    """
    remaining = plan.remaining(stage)
    label = verdict_label_for(
        state.verdict,
        has_treatment=any(s.step == "treatment" for s in remaining),
        has_retake=any(s.step == "analyses" for s in remaining),
    )
    return verdict_label_line(label) if label is not None else ""


_SUCCESS_REASONS: Final[frozenset[str]] = frozenset(
    {
        "period_started",
        "coke_course_finished",
        "retake",
        "treatment_completed",
        "done",
        "injected",
        "flown",
    }
)


def status_circle(
    expected: date,
    today: date,
    prev_close: str | None = None,
) -> str:
    if prev_close is not None:
        return "🟢" if prev_close in _SUCCESS_REASONS else "❌"
    return "🟡" if expected >= today else "🟠"


def active_circle(due: date, today: date) -> str:
    """Circle for an ACTIVE stage sub-card: 🟡 upcoming / 🟠 overdue.

    Never 🟢/❌ — an active stage has no closing reason. This is exactly the
    `prev_close is None` branch of `status_circle`, named so a closing reason
    can never reach an active circle by construction (Bug 6).
    """
    return "🟡" if due >= today else "🟠"


def build_all_track_lines(card: PotentialCardData, today: date) -> list[TrackLine]:
    """S32 Bug 1 fix: build ALL track lines from ALL tracks.

    Order: Other (track C) first, then A, B, D (chronological within each).
    """
    from apps.potential.features.potential_pipeline.render.track_a_line import (
        build_track_a_lines,
    )
    from apps.potential.features.potential_pipeline.render.track_b_analyses_line import (  # noqa: E501
        build_analyses_lines,
    )
    from apps.potential.features.potential_pipeline.render.track_b_doctor_1st_line import (  # noqa: E501
        build_doctor_1st_lines,
    )
    from apps.potential.features.potential_pipeline.render.track_b_doctor_2nd_line import (  # noqa: E501
        build_doctor_2nd_lines,
    )
    from apps.potential.features.potential_pipeline.render.track_b_treatment_line import (  # noqa: E501
        build_treatment_lines,
    )
    from apps.potential.features.potential_pipeline.render.track_c_line import (
        build_track_c_lines,
    )
    from apps.potential.features.potential_pipeline.render.track_d_line import (
        build_track_d_lines,
    )

    lines: list[TrackLine] = []
    lines.extend(build_track_c_lines(card.track_c, today))
    lines.extend(build_track_a_lines(card.period, card.coke, today))
    lines.extend(build_analyses_lines(card.analyses, today))
    lines.extend(build_treatment_lines(card.treatment, today))
    both_remaining = card.verdict_plan.both_doctors_remaining
    lines.extend(
        build_doctor_1st_lines(
            card.doctor_1st,
            card.treatment,
            today,
            card.verdict_plan,
            both_remaining=both_remaining,
        )
    )
    lines.extend(
        build_doctor_2nd_lines(
            card.doctor_2nd, today, card.verdict_plan, both_remaining=both_remaining
        )
    )
    lines.extend(build_track_d_lines(card.track_d, today))
    # f9 §4.10: the question line coexists with one dispatch line (a question
    # is not a dispatch, §4.14-10) — it sits after the doctor lines.
    # KNOWN SCOPE CUT (fix-5 plan, norm 7 — tracked in backlog «per-performer
    # question render»): this reads the SINGLE latest-ask view, so when TWO
    # performers hold open questions (a case-3 scout ask beside a doctor-1
    # review) only the newest gets a line — design §4.5's per-performer card
    # model awaits its consumer step; the fold's by_performer is ready.
    from apps.potential.features.potential_pipeline.render.question_line import (
        build_question_line,
    )

    question_line = build_question_line(card.question, today)
    if question_line is not None:
        lines.append(question_line)
    return lines
