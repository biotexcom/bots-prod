"""EventCandidateDoctorSink — the potential-side adapter of the reverse
`CandidateDoctorSink` port (ф5 §4.1).

Writes the `doctor_verdict` candidate event (append-only, `$1` params).
Deliberately NO dedup/skip: a second verdict on the same round is a legal
SUPERSEDE — the fold is latest-wins (§4.16-B5), history keeps every verdict
with its attribution.
"""

from __future__ import annotations

from typing import Any, NamedTuple

import asyncpg
import structlog

from apps.potential.models.enums import EventType
from apps.potential.repositories.contact_potential_repo import (
    ContactPotentialRepository,
)
from apps.potential.services.doctor_dispatch import (
    DoctorDispatchService,
    fire_forward,
)
from apps.potential.services.track_state.conversation_state import (
    DEFAULT_FILE_KIND,
)
from libs.doctor_link import (
    DoctorVerdictRecord,
    PreEntryRuling,
)

logger = structlog.get_logger(__name__)

# The sender label the manager's inbox shows for a ruling — persisted display
# data, like the existing sender pseudonyms (RU by convention, not a UI string).
_CLINICIAN_RU = {"doctor": "Врач", "chief_doctor": "Главврач", "nurse": "Медсестра"}


class _QuestionAnswer(NamedTuple):
    """One ruling on its way into the manager's card inbox (f9 §4.6-2)."""

    contact_id: int
    case_id: int
    question_event_id: int
    answer_ru: str
    answer_uz: str
    clinician_kind: str
    group_key: int | None
    dialog_id: int | None
    created_by: int


class EventCandidateDoctorSink:
    """Insert `doctor_verdict` rows into the girl's event history."""

    __slots__ = ("_dispatch", "_pool")

    def __init__(self, pool: asyncpg.Pool, dispatch: DoctorDispatchService) -> None:
        self._pool = pool
        self._dispatch = dispatch

    async def doctor_verdict(self, record: DoctorVerdictRecord) -> None:
        """Append the girl's `doctor_verdict` event (append-only; a later verdict
        on the same round is a legal supersede, and both rows stay in history)."""
        payload: dict[str, Any] = {
            "send_id": None,  # not send-scoped; case/round are the keys
            "case_id": record.case_id,
            "doctor_id": record.doctor_id,
            "round_no": record.round_no,
            "program": record.program,
            "duty": record.duty,
            "kind": record.kind.value,
            "motivation": record.motivation,
            "reason_code": record.reason_code,
            "evidence_file_ids": record.evidence_file_ids,
            "evidence_file_nos": record.evidence_file_nos,
            "plan": [
                {
                    "order": s.order,
                    "step": s.step,
                    "text_ru": s.text_ru,
                    "text_uz": s.text_uz,
                    "drug": s.drug,
                    "dose": s.dose,
                    "duration": s.duration,
                    "closing": s.closing,
                }
                for s in record.plan
            ],
            "clinician_id": record.clinician_id,
            "clinician_kind": record.clinician_kind,
        }
        # fix-1 F2-59: the doctor's live manager-card summary, when the belt
        # required one. Additive keys — old readers ignore them (database.md §20).
        if record.composed_ru is not None:
            payload["composed_ru"] = record.composed_ru
        if record.composed_uz is not None:
            payload["composed_uz"] = record.composed_uz
        await self._pool.execute(
            """
            INSERT INTO call_bot.candidate_events
                (contact_id, event_type, payload, created_by)
            VALUES ($1, $2, $3, $4)
            """,
            record.contact_id,
            EventType.DOCTOR_VERDICT.value,
            payload,
            record.created_by,
        )
        logger.info(
            "doctor_sink_verdict_written",
            contact_id=record.contact_id,
            case_id=record.case_id,
            round_no=record.round_no,
            kind=record.kind.value,
        )
        # F2-68 case-4 (owner: «отказал первый — второму карточка ВСЁ РАВНО едет
        # автоматом»): a committed d1 verdict of ANY kind on a сурмама+донор
        # girl forwards her whole case to doctor 2 — deterministic code,
        # supervised f&f. Post-work fix: the reject-exclusion here stood on the
        # ф6 donor-try node (record_donor_answer), which T14 deleted — T15 had
        # already widened the sweep to ANY verdict, so the instant path was the
        # only place still skipping rejects, for no live reason.
        if record.duty == "surrogate_verdict" and record.program == "surrogate_donor":
            fire_forward(
                self._dispatch, contact_id=record.contact_id, verdict_payload=payload
            )

    async def _open_question_event_id(self, contact_id: int) -> int | None:
        """The girl's latest UN-CANCELLED question event id, or None (f9 §4.6).

        Code-resolved, never a model argument. Prior RULINGS deliberately do
        not exclude a question here: a later stand-alone ruling re-attaches to
        the latest answered question and supersedes its answer — the fold's
        latest-wins contract (`test_latest_ruling_on_the_same_question_wins`).
        No question at all → the ruling is still recorded (tolerant), the
        inbox step is simply skipped."""
        row = await self._pool.fetchrow(
            """
            SELECT q.id
            FROM call_bot.candidate_events q
            WHERE q.contact_id = $1 AND q.event_type = $2
              AND q.payload->>'direction' = 'manager' AND q.payload ? 'question'
              AND NOT EXISTS (
                SELECT 1 FROM call_bot.candidate_events c
                WHERE c.contact_id = $1 AND c.event_type = $3
                  AND (c.payload->>'question_event_id')::bigint = q.id
              )
            ORDER BY q.id DESC LIMIT 1
            """,
            contact_id,
            EventType.DOCTOR_MESSAGE.value,
            EventType.DOCTOR_QUESTION_CANCELLED.value,
        )
        return int(row["id"]) if row is not None else None

    async def _write_question_answer(self, a: _QuestionAnswer) -> None:
        """Deliver the ruling into the manager's card inbox (f9 §4.6-2).

        Reuses `doctor_message`, which resolves the `[m…]` anchor and dedups on
        `(event_type, group_key)` — so a press retry is idempotent and the 💬
        badge lights with zero new inbox code."""
        await self.doctor_message(
            contact_id=a.contact_id,
            recipient="manager",
            case_id=a.case_id,
            # The ruling may be the chief's, so the doctor row is unknown at
            # this seam — 0 is the not-a-doctor-row sentinel; the ruling event's
            # own clinician_* fields are the attribution truth.
            doctor_id=0,
            text_ru=a.answer_ru,
            text_uz=a.answer_uz,
            sender_name=_CLINICIAN_RU.get(a.clinician_kind, "Врач"),
            file_ids=[],
            topic_message_id=0,
            group_key=(a.group_key if a.group_key is not None else a.question_event_id),
            answers_event_id=a.question_event_id,
            dialog_id=a.dialog_id,
            created_by=a.created_by,
        )

    async def pre_entry_decision(
        self, ruling: PreEntryRuling
    ) -> tuple[int, int | None]:
        """f9 §4.6 steps 1-2: append the pre-entry ruling, then land its answer
        in the manager's card inbox when it closes an open question."""
        question_event_id = await self._open_question_event_id(ruling.contact_id)
        event_id: int = await self._pool.fetchval(
            """
            INSERT INTO call_bot.candidate_events
                (contact_id, event_type, payload, created_by)
            VALUES ($1, $2, $3, $4)
            RETURNING id
            """,
            ruling.contact_id,
            EventType.PRE_ENTRY_DECISION.value,
            {
                "question_event_id": question_event_id,
                "case_id": ruling.case_id,
                "program": ruling.program,
                "answer": ruling.answer,
                "when_date": ruling.when_date,
                "condition": ruling.condition,
                "motivation": ruling.motivation,
                "note": ruling.note,
                "clinician_id": ruling.clinician_id,
                "clinician_kind": ruling.clinician_kind,
                "dialog_id": ruling.dialog_id,
                "full_ru": ruling.full_ru,
                "full_uz": ruling.full_uz,
            },
            ruling.created_by,
        )
        if question_event_id is not None:
            await self._write_question_answer(
                _QuestionAnswer(
                    contact_id=ruling.contact_id,
                    case_id=ruling.case_id,
                    question_event_id=question_event_id,
                    answer_ru=ruling.full_ru,
                    answer_uz=ruling.full_uz,
                    clinician_kind=ruling.clinician_kind,
                    group_key=ruling.group_key,
                    dialog_id=ruling.dialog_id,
                    created_by=ruling.created_by,
                )
            )
        logger.info(
            "pre_entry_decision_committed",
            contact_id=ruling.contact_id,
            case_id=ruling.case_id,
            program=ruling.program,
            answer=ruling.answer,
            question_event_id=question_event_id,
            event_id=event_id,
        )
        return event_id, question_event_id

    async def repeat_entry_decision(  # noqa: PLR0913 — plan-pinned seam signature
        self,
        *,
        contact_id: int,
        case_id: int,
        round_no: int,
        answer: str,
        when_date: str | None,
        note: str | None,
        clinician_id: int,
        clinician_kind: str,
        created_by: int,
        dialog_id: int | None,
        full_ru: str = "",
        full_uz: str = "",
        group_key: int | None = None,
    ) -> tuple[int, int | None]:
        """f7 §4.6: append the girl's repeat-entry ruling. f9 §4.6: when it
        ANSWERS an open manager question it rides the same cascade — the
        question id lands on the payload, the answer reaches her card inbox,
        and the id returns to the caller so the doctor-side ❓→🟢/🔴 repaint +
        sweep-hold release fire too (mirror of `pre_entry_decision`)."""
        question_event_id = await self._open_question_event_id(contact_id)
        event_id: int = await self._pool.fetchval(
            """
            INSERT INTO call_bot.candidate_events
                (contact_id, event_type, payload, created_by)
            VALUES ($1, $2, $3, $4)
            RETURNING id
            """,
            contact_id,
            EventType.REPEAT_ENTRY_DECISION.value,
            {
                "answer": answer,
                "when_date": when_date,
                "note": note,
                "case_id": case_id,
                "round_no": round_no,
                "clinician_id": clinician_id,
                "clinician_kind": clinician_kind,
                "dialog_id": dialog_id,
                "question_event_id": question_event_id,
                "full_ru": full_ru,
                "full_uz": full_uz,
            },
            created_by,
        )
        if question_event_id is not None:
            await self._write_question_answer(
                _QuestionAnswer(
                    contact_id=contact_id,
                    case_id=case_id,
                    question_event_id=question_event_id,
                    answer_ru=full_ru,
                    answer_uz=full_uz,
                    clinician_kind=clinician_kind,
                    group_key=group_key,
                    dialog_id=dialog_id,
                    created_by=created_by,
                )
            )
        logger.info(
            "doctor_sink_repeat_entry_written",
            contact_id=contact_id,
            case_id=case_id,
            answer=answer,
            clinician_kind=clinician_kind,
        )
        return event_id, question_event_id

    async def doctor_message(  # noqa: PLR0913 — plan-pinned seam signature
        self,
        *,
        contact_id: int,
        recipient: str,
        case_id: int,
        doctor_id: int,
        text_ru: str,
        text_uz: str,
        sender_name: str,
        file_ids: list[str],
        topic_message_id: int,
        group_key: int,
        answers_event_id: int | None,
        dialog_id: int | None,
        created_by: int,
        performer: str | None = None,
    ) -> int:
        """f7 §4.10/§4.12: one delivered relay = one event. The m-anchor
        (`answers_event_id`) resolves to the answered question's
        `topic_message_id` HERE — the adapter owns the events table
        (Clarify 2)."""
        answers_topic_message_id: int | None = None
        if answers_event_id is not None:
            row = await self._pool.fetchrow(
                "SELECT payload FROM call_bot.candidate_events WHERE id=$1",
                answers_event_id,
            )
            if row is not None:
                raw = row["payload"].get("topic_message_id")
                answers_topic_message_id = int(raw) if raw is not None else None
        event_type = (
            EventType.DOCTOR_MESSAGE
            if recipient == "manager"
            else EventType.LAB_MESSAGE
        )
        payload: dict[str, Any] = {
            "direction": "doctor",
            "section": "doctor" if recipient == "manager" else "analyses",
            "case_id": case_id,
            "doctor_id": doctor_id,
            "text_ru": text_ru,
            "text_uz": text_uz,
            "sender_name": sender_name,
            "file_ids": file_ids,
            "topic_message_id": topic_message_id,
            "group_key": group_key,
            "answers_topic_message_id": answers_topic_message_id,
            "dialog_id": dialog_id,
            # fix-2 C14/C22: `performer` is ADDITIVE and optional — a caller
            # that knows the duty stamps it, and the conversation fold's
            # inference chain covers the ones that do not (legacy rows too).
            "file_kinds": [DEFAULT_FILE_KIND] * len(file_ids),
        }
        if performer is not None:
            payload["performer"] = performer
        # f8a §4.6 belt-and-braces: one relay = one event even if a retry slips
        # past the executor's marker (a killed press between the insert and the
        # marker write). The (event_type, group_key) pair is the natural key.
        existing = await self._pool.fetchval(
            "SELECT id FROM call_bot.candidate_events"
            " WHERE event_type = $1 AND payload->>'group_key' = $2",
            event_type.value,
            str(group_key),
        )
        if existing is not None:
            logger.warning(
                "doctor_sink_message_duplicate_skipped",
                contact_id=contact_id,
                group_key=group_key,
                event_id=existing,
            )
            return int(existing)
        event_id: int = await self._pool.fetchval(
            """
            INSERT INTO call_bot.candidate_events
                (contact_id, event_type, payload, created_by)
            VALUES ($1, $2, $3, $4)
            RETURNING id
            """,
            contact_id,
            event_type.value,
            payload,
            created_by,
        )
        logger.info(
            "doctor_sink_message_written",
            contact_id=contact_id,
            case_id=case_id,
            recipient=recipient,
            group_key=group_key,
        )
        return event_id

    async def program_switched_by_doctor(
        self,
        *,
        contact_id: int,
        program: str,
        prev_program: str | None,
        motivation: str,
        created_by: int,
        dialog_id: int | None,
    ) -> int:
        """f7 §4.6: the doctor-decided program switch — flips the contact's
        program (the donor_try_sink precedent) and writes the EXISTING
        `program_switched` event with decided_by='doctor' + the additive
        `motivation` key (database.md §20)."""
        await ContactPotentialRepository(self._pool).set_program_type(
            contact_id, program
        )
        event_id: int = await self._pool.fetchval(
            """
            INSERT INTO call_bot.candidate_events
                (contact_id, event_type, payload, created_by)
            VALUES ($1, $2, $3, $4)
            RETURNING id
            """,
            contact_id,
            EventType.PROGRAM_SWITCHED.value,
            {
                "program": program,
                "prev_program": prev_program,
                "decided_by": "doctor",
                "motivation": motivation,
                "dialog_id": dialog_id,
                "full_ru": "",
                "full_uz": "",
            },
            created_by,
        )
        logger.info(
            "doctor_sink_program_switch_written",
            contact_id=contact_id,
            program=program,
            prev_program=prev_program,
        )
        return event_id
