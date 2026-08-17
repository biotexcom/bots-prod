from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from typing import TYPE_CHECKING, Final, Protocol

from apps.potential.features.potential_pipeline.render.weekday import (
    format_day_month_short,
)
from apps.potential.features.potential_pipeline.templates.analysis_templates import (
    ReceiveTemplates,
    VerdictLabel,
    verdict_label_for,
    verdict_label_line,
    verdict_label_text,
)

if TYPE_CHECKING:
    from apps.potential.models.card_data import PotentialCardData
    from apps.potential.services.track_state.question_state import QuestionState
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


def _pending_accordion(question: QuestionState) -> tuple[str, str]:
    """An OPEN admission question's accordion: its round's earlier unanswered
    questions, oldest first, then the current one (change 16 item 8)."""
    full_ru = "\n".join([*question.pending_ru, question.question_ru]).strip()
    full_uz = "\n".join([*question.pending_uz, question.question_uz]).strip()
    return full_ru, full_uz


def build_admission_question_line(
    question: QuestionState, icon: str, today: date
) -> TrackLine | None:
    """Change 16: the performer's line when an ADMISSION question owns it.

    «May she enter the program at all» is answered by a DECISION, and a decision
    belongs on the card — not in the thread behind [Прочитано]. Open → the same
    blue «ждём заключение» wait the dispatch paints, with the round's questions in
    its accordion. Answered → 🟢/🔴 with the standard bold label and the doctor's
    own words; the question is NOT echoed under its answer.

    `None` = this performer's own action still owns the line. That is the whole
    ownership decision, made HERE rather than at each caller: only История Б — a
    question asked after his action closed, or with no action at all — is a NEW
    action that rewrites the line. История А rides the host instead
    (`with_riding_question`).
    """
    from apps.potential.services.track_state.question_state import (
        QuestionHistory,
        QuestionStateKind,
    )

    if question.history is not QuestionHistory.AFTER_CLOSE:
        return None
    started = question.round_start or question.ask_date
    if question.kind is QuestionStateKind.OPEN and started is not None:
        line = build_doctor_wait_line(started, icon, today)
        full_ru, full_uz = _pending_accordion(question)
        return TrackLine(
            sort_date=line.sort_date, text=line.text, full_ru=full_ru, full_uz=full_uz
        )
    closed = question.close_date
    if closed is None or question.kind not in (
        QuestionStateKind.ALLOWED,
        QuestionStateKind.DENIED,
    ):
        return None
    denied = question.kind is QuestionStateKind.DENIED
    label = verdict_label_line(
        VerdictLabel.PROGRAM_DENIED if denied else VerdictLabel.PROGRAM_ALLOWED
    )
    circle = "🔴" if denied else "🟢"
    return TrackLine(
        sort_date=closed,
        text=f"{circle} {icon} {format_day_month_short(closed, today=today)}",
        full_ru=compose_accordion_body(question.answer_ru, "", label),
        full_uz=compose_accordion_body(question.answer_uz, "", label),
    )


def with_riding_question(host: TrackLine, question: QuestionState) -> TrackLine:
    """История А (change 16): an OPEN admission question asked while the doctor's
    own action runs rides THAT line's accordion — one performer, one line.

    Anything else returns the host untouched, so a girl with no question renders
    exactly as before.
    """
    from apps.potential.services.track_state.question_state import QuestionStateKind

    if question.kind is not QuestionStateKind.OPEN:
        return host
    full_ru, full_uz = _pending_accordion(question)
    return TrackLine(
        sort_date=host.sort_date, text=host.text, full_ru=full_ru, full_uz=full_uz
    )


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


def verdict_line_label(
    state: _HasVerdict, plan: VerdictPlanState, stage: PlanDoctor
) -> str:
    """The verdict words for the COLLAPSED line, bold HTML + a trailing space
    (owner 2026-08-18): green circle · doctor icon · <b>Подходит и лечение</b>
    · the date — the manager
    reads the outcome without opening the accordion; the plan emojis live
    INSIDE the expandable. Empty when the fold has no label (legacy states)."""
    remaining = plan.remaining(stage)
    label = verdict_label_for(
        state.verdict,
        has_treatment=any(s.step == "treatment" for s in remaining),
        has_retake=any(s.step == "analyses" for s in remaining),
    )
    if label is None:
        return ""
    return f"<b>{verdict_label_text(label)}</b> "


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
    from apps.potential.services.track_state.question_state import QuestionPerformer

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
            question=card.question.for_performer(QuestionPerformer.DOCTOR_1ST),
        )
    )
    lines.extend(
        build_doctor_2nd_lines(
            card.doctor_2nd,
            today,
            card.verdict_plan,
            both_remaining=both_remaining,
            question=card.question.for_performer(QuestionPerformer.DOCTOR_2ND),
        )
    )
    lines.extend(build_track_d_lines(card.track_d, today))
    return lines
