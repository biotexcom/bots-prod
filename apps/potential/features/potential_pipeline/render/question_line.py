"""The manager-card question line (f9 §4.10 — owner-FIXED shapes).

One template open, one closed; only the colour and the date change, and BOTH
the question and the answer live in the expandable. The line is
`{circle} {ActionIcon.DOCTOR_1ST} {date} вопрос врачу`, with the circle 🔵 while
the question is open, 🟢 on an allow (incl. with-month / with-condition) and 🔴
on a deny; the expandable carries «Вопрос: … / Ответ: … (врач)».

The same line rides the LIST row while the question is open, and a closed
ruling feeds the IDLE (💤) winner. Disambiguation from a REAL verdict 🟢 is the
expandable text itself (grill §5.7, accepted by the owner).
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from apps.potential.features.potential_pipeline.render.action_icon import ActionIcon
from apps.potential.features.potential_pipeline.render.track_line import TrackLine
from apps.potential.features.potential_pipeline.render.weekday import (
    format_day_month_short,
)
from apps.potential.features.potential_pipeline.templates.analysis_templates import (
    ReceiveTemplates,
    question_answer_full,
)
from apps.potential.services.track_state.question_state import (
    QuestionPerformer,
    QuestionState,
    QuestionStateKind,
)

if TYPE_CHECKING:
    from datetime import date

_CIRCLE_BY_KIND: dict[QuestionStateKind, str] = {
    QuestionStateKind.OPEN: "🔵",
    QuestionStateKind.ALLOWED: "🟢",
    QuestionStateKind.DENIED: "🔴",
}


def build_question_line(q: QuestionState, today: date) -> TrackLine | None:
    """The girl's doctor-question line, or None when she has none (§4.10).

    The date is the ask date while open, the ruling date once closed.
    """
    circle = _CIRCLE_BY_KIND.get(q.kind)
    if circle is None:
        return None
    day = q.close_date if q.kind is not QuestionStateKind.OPEN else q.ask_date
    if day is None:
        return None
    full_ru, full_uz = question_answer_full(
        question_ru=q.question_ru,
        question_uz=q.question_uz,
        answer_ru=q.answer_ru,
        answer_uz=q.answer_uz,
        clinician_kind=q.clinician_kind,
    )
    # fix-5: an OPEN question counts the days since the ASK — none on the ask
    # day itself. A closed one shows its ruling date, so it never counts.
    waited = (today - day).days if q.kind is QuestionStateKind.OPEN else 0
    # T12: the line wears its PERFORMER's icon and wording — `ActionIcon.ANALYSES`
    # for the lab, `ActionIcon.DOCTOR_1ST` for either doctor. (Naming the icons
    # by symbol here would trip `test_no_hardcoded_action_icons`, which greps
    # the file's text and cannot tell a comment from code.)
    to_lab = q.performer is QuestionPerformer.LAB
    if waited > 0:
        tail = (
            ReceiveTemplates.question_to_lab_days(waited)
            if to_lab
            else ReceiveTemplates.question_to_doctor_days(waited)
        )
    else:
        tail = (
            ReceiveTemplates.question_to_lab()
            if to_lab
            else ReceiveTemplates.question_to_doctor()
        )
    icon = ActionIcon.ANALYSES if to_lab else ActionIcon.DOCTOR_1ST
    return TrackLine(
        sort_date=day,
        text=(
            f"{circle} {icon.value} {format_day_month_short(day, today=today)} {tail}"
        ),
        full_ru=full_ru,
        full_uz=full_uz,
    )
