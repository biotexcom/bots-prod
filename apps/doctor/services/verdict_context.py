"""build_verdict_state — the STATE block the doctor brain reads (ф5 §4.5).

Composed by CODE on the first turn of a topic dialog, so the brain never does
arithmetic it can get wrong: the deviations are already picked out of the
collected set, each one carries the FILE NUMBER the doctor sees under that file
in his topic (the F-Z8a belt — the model points at numbers, the code owns ids),
the donor age gate arrives as a ready line, and today's date is the business day.
"""

from __future__ import annotations

import structlog

from apps.doctor.models.case import DoctorCase
from apps.doctor.models.snapshot import DoctorCaseSnapshot, latest_round
from apps.doctor.services.expected_line import build_expected_line
from libs.core.timezone import business_today
from libs.doctor_link import CaseBrainFacts, DoctorLinkDuty
from libs.lab_link import CollectedSet, CollectedSlot

logger = structlog.get_logger(__name__)

# Manager words, not enum literals — the brain speaks to a doctor, and these are
# the words the clinic uses (dialog-output «Voice»).
_PROGRAM_RU: dict[str, str] = {
    "surrogate": "суррогатное материнство (сурмама)",
    "surrogate_donor": "сурмама и донор",
    "donor": "донорство",
}

_ARROW = {"above": "↑", "below": "↓"}
_NO_FILE = "—"


def _file_no_of(
    slot: CollectedSlot, by_file_id: dict[str, int], *, case_id: int
) -> str:
    """The ordinal the doctor sees under this slot's first delivered file."""
    for f in slot.files:
        no = by_file_id.get(f.file_id)
        if no is not None:
            return str(no)
    logger.warning("doctor_state_file_unmatched", case_id=case_id, slot_id=slot.slot_id)
    return _NO_FILE


def _deviation_lines(
    cs: CollectedSet, by_file_id: dict[str, int], *, case_id: int
) -> list[str]:
    lines: list[str] = []
    for slot in cs.slots:
        file_no = None  # resolved lazily — only slots that deviate get a line
        for p in slot.parameters:
            if p.flag == "normal":
                continue
            if file_no is None:
                file_no = _file_no_of(slot, by_file_id, case_id=case_id)
            date_part = f" от {slot.form_date.isoformat()}" if slot.form_date else ""
            unit = f" {p.unit}" if p.unit else ""
            reference = f" (норма {p.reference})" if p.reference else ""
            lines.append(
                f"{slot.label_ru}{date_part}: {p.name} {p.value}{unit} "
                f"{_ARROW[p.flag]}{reference} — файл {file_no}"
            )
        if slot.has_finding and slot.conclusion:
            if file_no is None:
                file_no = _file_no_of(slot, by_file_id, case_id=case_id)
            tail = (
                f" (рекомендовано: {slot.recommendation})"
                if slot.recommendation
                else ""
            )
            lines.append(f"{slot.label_ru}: {slot.conclusion} — файл {file_no}{tail}")
    return lines


def build_verdict_state(
    *,
    case: DoctorCase,
    snapshot: DoctorCaseSnapshot,
    cs: CollectedSet,
    facts: CaseBrainFacts,
    duty: DoctorLinkDuty,
) -> str:
    """The STATE block: program · round · chosen kind · panel · deviations ·
    the numbered file list · the donor age gate · today · her manager."""
    header = snapshot.header
    latest = latest_round(snapshot)
    label_by_file_id = {
        f.file_id: slot.label_ru for slot in cs.slots for f in slot.files
    }
    refs = latest.file_refs if latest is not None else []
    by_file_id = {ref.file_id: ref.file_no for ref in refs}

    program = header.program if header is not None else cs.program
    parts: list[str] = [f"программа: {_PROGRAM_RU.get(program, program)}"]
    if latest is not None:
        parts.append(f"раунд {latest.no} ({latest.kind.value})")
        chosen = latest.chosen_kind.value if latest.chosen_kind else "—"
        parts.append(f"выбранный тип: {chosen}")
    if header is not None and header.checklist:
        parts.append(f"панель: {', '.join(header.checklist)}")

    deviations = _deviation_lines(cs, by_file_id, case_id=case.id)
    if deviations:
        parts.append("отклонения:")
        parts.extend(deviations)

    if refs:
        parts.append("файлы:")
        parts.extend(
            f"файл {ref.file_no}: "
            f"{label_by_file_id.get(ref.file_id) or ref.caption or _NO_FILE}"
            for ref in refs
        )

    parts.append(facts.age_line_ru)
    expected = build_expected_line(
        snapshot=snapshot, plan_remaining_ru=facts.plan_remaining_ru
    )
    if expected:
        parts.append(expected)
    parts.append(f"сегодня {business_today().isoformat()}")
    manager = header.manager if header is not None and header.manager else _NO_FILE
    parts.append(f"менеджер: {manager}")
    logger.debug(
        "doctor_state_built", case_id=case.id, duty=duty, deviations=len(deviations)
    )
    return "\n".join(parts)
