"""compute_verdict_plan — the ONE source for every doctor-plan hint (ф6 §4.1).

Pure fold over the girl's current-cycle events. Reads the LATEST `DOCTOR_VERDICT`
per duty (latest-wins — a supersede replaces that doctor's whole plan, §4.16-B5)
and reports each executable step with its live `started`/`done` marks:

- `started` — a later event stamps `{verdict_event_id, plan_step}` matching this
  verdict + order. Two writers exist after ф6: `SENT_TO_LAB` (🧪, T11) and
  `ACTION_SCHEDULED(kind="treatment")` (🤒, T12).
- `done` — the launched flow closed: 🧪 = the send's `ANALYSES_COLLECTED`
  (same `send_id`); 🤒 = the launching `ACTION_SCHEDULED` chain (via
  `ACTION_EXTENDED`) reaching an `ACTION_COMPLETED`/`ACTION_CANCELLED`.

Legacy events (`ANALYSIS_RESULT` …) carry no conveyor plan → empty state.
Steps keep their ORIGINAL `order` numbers — never re-numbered (§4.1 invariant).
"""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass
from typing import Any, Literal

import structlog

from apps.potential.models.candidate_event import CandidateEvent
from apps.potential.models.enums import EventType

logger = structlog.get_logger(__name__)

type PlanStepKind = Literal["treatment", "analyses"]  # 🤒 / 🧪
type PlanDoctor = Literal["doctor_1st", "doctor_2nd"]

# fix-4 F2-67: `preliminary_approved` belongs here or its plan steps — the
# analyses it is DEFINED by — would be dropped before anything could render them.
_VERDICT_KINDS: frozenset[str] = frozenset(
    {"approved", "preliminary_approved", "cure_first", "rejected"}
)
_DUTY_TO_DOCTOR: dict[str, PlanDoctor] = {
    "surrogate_verdict": "doctor_1st",
    "donor_verdict": "doctor_2nd",
}
_DOCTOR_RANK: dict[PlanDoctor, int] = {"doctor_1st": 0, "doctor_2nd": 1}


@dataclass(frozen=True, slots=True)
class PlanStep:
    """One executable plan step, doctor-attributed, with live started/done marks."""

    order: int
    step: PlanStepKind
    text_ru: str
    text_uz: str
    closing: bool
    doctor: PlanDoctor
    verdict_event_id: int
    started: bool
    done: bool


@dataclass(frozen=True, slots=True)
class VerdictPlanState:
    """Both doctors' latest plans folded into one attributed, mark-aware picture."""

    steps: tuple[PlanStep, ...] = ()

    def remaining(self, doctor: PlanDoctor | None = None) -> tuple[PlanStep, ...]:
        """Steps not started and not done, optionally for one doctor only."""
        return tuple(
            s
            for s in self.steps
            if not s.started and not s.done and (doctor is None or s.doctor == doctor)
        )

    @property
    def both_doctors_remaining(self) -> bool:
        """True only when BOTH doctors still have remaining steps (the render
        sites' shared both-attributed check, f7 T14 refactor)."""
        return bool(self.remaining("doctor_1st")) and bool(self.remaining("doctor_2nd"))


@dataclass(slots=True)
class _Working:
    """Mutable step accumulator during the fold — frozen into `PlanStep` at end."""

    order: int
    step: PlanStepKind
    text_ru: str
    text_uz: str
    closing: bool
    doctor: PlanDoctor
    verdict_event_id: int
    started: bool = False
    done: bool = False


def _parse_step(raw: object, vid: int, doctor: PlanDoctor) -> _Working | None:
    """One plan entry → a working step, or None on an unusable row (tolerant:
    persisted JSONB may carry a malformed entry — a bad step is skipped, never
    raised, so one damaged plan can't blank the card)."""
    if not isinstance(raw, dict):
        return None
    step_kind = str(raw.get("step", ""))
    if step_kind not in ("treatment", "analyses"):
        return None
    try:
        order = int(raw["order"])
    except (KeyError, TypeError, ValueError):
        return None
    return _Working(
        order=order,
        step=step_kind,  # type: ignore[arg-type]  # narrowed above
        text_ru=str(raw.get("text_ru", "")),
        text_uz=str(raw.get("text_uz", "")),
        closing=bool(raw.get("closing")),
        doctor=doctor,
        verdict_event_id=vid,
    )


def _latest_plans(
    events: Iterable[CandidateEvent],
) -> list[_Working]:
    """The LATEST verdict per duty, exploded into working steps (latest-wins)."""
    latest: dict[PlanDoctor, tuple[int, list[Any]]] = {}
    for ev in events:
        if ev.event_type is not EventType.DOCTOR_VERDICT:
            continue
        doctor = _DUTY_TO_DOCTOR.get(str(ev.payload.get("duty", "")))
        if doctor is None:
            continue
        if str(ev.payload.get("kind", "")) not in _VERDICT_KINDS:
            continue
        latest[doctor] = (ev.id, ev.payload.get("plan") or [])
    steps: list[_Working] = []
    for doctor in sorted(latest, key=_DOCTOR_RANK.__getitem__):
        vid, raw_plan = latest[doctor]
        for raw in raw_plan:
            working = _parse_step(raw, vid, doctor)
            if working is not None:
                steps.append(working)
    return steps


def _read_mark(payload: dict[str, Any]) -> tuple[int, int] | None:
    """`(verdict_event_id, plan_step)` from a launch stamp, or None when absent
    or malformed (§4.1 — parse tolerantly, ignore the mark on any bad value)."""
    if "verdict_event_id" not in payload or "plan_step" not in payload:
        return None
    try:
        return int(payload["verdict_event_id"]), int(payload["plan_step"])
    except (TypeError, ValueError):
        return None


def _apply_marks(events: list[CandidateEvent], steps: list[_Working]) -> None:
    """The mark-walk, pass 1: a launch stamp sets `started` and registers the
    launched flow (🧪 the send id, 🤒 the ACTION_SCHEDULED chain seed); pass 2
    (`_close_marks`) walks the closes. A close always follows its launch in the
    event order, so the two passes see exactly what the one loop saw."""
    by_key: dict[tuple[int, int], _Working] = {
        (s.verdict_event_id, s.order): s for s in steps
    }
    send_to_step: dict[int, _Working] = {}
    chain_to_step: dict[int, _Working] = {}

    for ev in events:
        p = ev.payload
        mark = _read_mark(p)
        step = by_key.get(mark) if mark is not None else None
        if step is None:
            continue
        step.started = True
        logger.debug(
            "verdict_plan_step_started",
            event_id=ev.id,
            contact_id=ev.contact_id,
            verdict_event_id=step.verdict_event_id,
            plan_step=step.order,
        )
        if ev.event_type is EventType.SENT_TO_LAB and p.get("send_id") is not None:
            send_to_step[int(p["send_id"])] = step
        elif ev.event_type is EventType.ACTION_SCHEDULED:
            chain_to_step[ev.id] = step

    _close_marks(events, send_to_step, chain_to_step)


def _close_marks(
    events: list[CandidateEvent],
    send_to_step: dict[int, _Working],
    chain_to_step: dict[int, _Working],
) -> None:
    """The mark-walk, pass 2: 🧪 done via the send's ANALYSES_COLLECTED; 🤒
    done via the ACTION_SCHEDULED chain (ACTION_EXTENDED links) reaching an
    ACTION_COMPLETED / ACTION_CANCELLED."""
    for ev in events:
        p = ev.payload
        if ev.event_type is EventType.ANALYSES_COLLECTED:
            sid = p.get("send_id")
            done_step = send_to_step.get(int(sid)) if sid is not None else None
            if done_step is not None:
                done_step.done = True
        elif ev.event_type is EventType.ACTION_EXTENDED:
            prev = p.get("previous_event_id")
            if isinstance(prev, int) and prev in chain_to_step:
                chain_to_step[ev.id] = chain_to_step[prev]
        elif ev.event_type in (EventType.ACTION_COMPLETED, EventType.ACTION_CANCELLED):
            prev = p.get("previous_event_id")
            if isinstance(prev, int) and prev in chain_to_step:
                chain_to_step[prev].done = True


def compute_verdict_plan(events: Iterable[CandidateEvent]) -> VerdictPlanState:
    """Fold the girl's events into the live remaining-plan picture (§4.1)."""
    events = list(events)
    steps = _latest_plans(events)
    if not steps:
        return VerdictPlanState()
    _apply_marks(events, steps)
    return VerdictPlanState(
        steps=tuple(
            PlanStep(
                order=s.order,
                step=s.step,
                text_ru=s.text_ru,
                text_uz=s.text_uz,
                closing=s.closing,
                doctor=s.doctor,
                verdict_event_id=s.verdict_event_id,
                started=s.started,
                done=s.done,
            )
            for s in steps
        )
    )
