"""DoctorDialogService — everything a doctor's line needs before it reaches the
brain (ф5 §4.4).

The handler stays thin (handlers.md §1/§2): it parses the Telegram event and
hands the text here. This service resolves the girl's case from the topic, the
speaker from the registry, and — on the first turn — composes the whole picture
(PLACE / HISTORY / STATE) that the brain reads once per dialog.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass

import structlog

from apps.doctor.config import DoctorGroupConfig, DoctorRegistry
from apps.doctor.models.case import DoctorCase
from apps.doctor.models.enums import DoctorDutyKind
from apps.doctor.models.snapshot import latest_round
from apps.doctor.repositories.case_repo import DoctorCaseRepository
from apps.doctor.repositories.registry_repo import DoctorRegistryRepository
from apps.doctor.services.decision_rights import resolve_press_actor
from apps.doctor.services.expected_line import build_expected_line
from apps.doctor.services.speakers import Speaker, resolve_speaker, speaker_prefix
from apps.doctor.services.verdict_context import build_verdict_state
from apps.doctor.services.verdict_rights import DoctorActor
from libs.doctor_link import CaseHistoryReader
from libs.flows.delivered_refs import (
    DeliveredRefsRepo,
    reply_line_suffix,
    resolve_delivered_refs,
)
from libs.flows.observer_proposals import (
    DesignatedPresser,
    ProposalStateReader,
    build_observer_state_lines,
)
from libs.flows.topic_turns import REBUILD_LINE, TopicLine
from libs.lab_link import CollectedSetReader
from libs.repositories.protocols import ManagerAuthChecker
from libs.telegram.media_albums import FilePair

logger = structlog.get_logger(__name__)

_PROGRAM_RU: dict[str, str] = {
    "surrogate": "суррогатное материнство (сурмама)",
    "surrogate_donor": "сурмама и донор",
    "donor": "донорство",
}


@dataclass(frozen=True, slots=True)
class TopicCase:
    """The girl behind a topic, plus the group she is being decided in."""

    case: DoctorCase
    cfg: DoctorGroupConfig


class DoctorDialogService:
    """Compose a doctor's topic turn for the brain."""

    __slots__ = (
        "_case_repo",
        "_checker",
        "_collected",
        "_delivered",
        "_history",
        "_proposals",
        "_registry",
        "_registry_repo",
    )

    def __init__(
        self,
        *,
        registry: DoctorRegistry,
        case_repo: DoctorCaseRepository,
        registry_repo: DoctorRegistryRepository,
        checker: ManagerAuthChecker,
        history: CaseHistoryReader,
        collected: CollectedSetReader,
        proposals: ProposalStateReader,
        delivered: DeliveredRefsRepo,
    ) -> None:
        self._registry = registry
        self._case_repo = case_repo
        self._registry_repo = registry_repo
        self._checker = checker
        self._history = history
        self._collected = collected
        self._proposals = proposals
        self._delivered = delivered

    async def case_for_topic(
        self, *, chat_id: int, thread_id: int | None
    ) -> TopicCase | None:
        """The live case behind this topic, or None (General thread, dead topic,
        unknown group). Scoped to the GROUP's doctors — a thread id is unique per
        group only (Clarify 10)."""
        cfg = self._registry.config_for(chat_id)
        if cfg is None or thread_id is None:
            return None
        case = await self._case_repo.by_thread(
            thread_id, doctor_ids=self._registry.doctor_ids(cfg.tg_group_id)
        )
        return None if case is None else TopicCase(case=case, cfg=cfg)

    def press_actor_for(
        self, topic: TopicCase, *, telegram_id: int
    ) -> DoctorActor | None:
        """WHO MAY PRESS this topic's decision buttons (f8a §4.1): the group's
        duty doctor only — the FINGER gate, distinct from the VOICED matrix."""
        return resolve_press_actor(
            self._registry,
            tg_group_id=topic.cfg.tg_group_id,
            telegram_id=telegram_id,
        )

    async def designated_presser_for(
        self, topic: TopicCase
    ) -> DesignatedPresser | None:
        """The case DUTY doctor as the row-stamped designated presser (f8a) —
        the single finger a decision proposal's buttons wait for."""
        case = topic.case
        row = (
            self._registry.duty_for(case.doctor_id, case.group_db_id)
            if case.group_db_id is not None
            else None
        ) or self._registry.duty_row_for_doctor(case.doctor_id)
        if row is None:
            return None
        return DesignatedPresser(
            telegram_id=row.doctor_telegram_id,
            role="doctor",
            name=row.doctor_full_name,
        )

    async def is_clinic_member(self, topic: TopicCase, *, telegram_id: int) -> bool:
        """True for a registry duty holder (incl. the chief) OR a nurse of this
        group — the named-toast audience (f8a §4.1 R2). A named «who may press»
        toast shows only to clinic members; managers / owner / strangers get the
        standard no-access toast, so they resolve to False here."""
        if (
            self._registry.duty_row_for(
                tg_group_id=topic.cfg.tg_group_id, telegram_id=telegram_id
            )
            is not None
        ):
            return True
        return await self._registry_repo.is_nurse_of_group(
            group_db_id=topic.cfg.group_db_id, telegram_id=telegram_id
        )

    def observer_surface(self, topic: TopicCase) -> str:
        """The fate-table surface tag of this topic's case (f7 §4.8)."""
        duty = self._routing_duty(topic.case)
        return "doctor_2nd" if duty is DoctorDutyKind.DONOR_VERDICT else "doctor_1st"

    async def resolve_speaker_for(
        self, topic: TopicCase, telegram_id: int
    ) -> Speaker | None:
        """The line's author as the brain reads it (name + role from the
        registry). None = a stranger (the group guard already blocked them)."""
        return await resolve_speaker(
            self._registry,
            self._registry_repo,
            self._checker,
            tg_group_id=topic.cfg.tg_group_id,
            group_db_id=topic.cfg.group_db_id,
            telegram_id=telegram_id,
        )

    async def compose_batch(
        self,
        topic: TopicCase,
        entries: Sequence[tuple[Speaker, TopicLine]],
        *,
        first_turn: bool,
        rebuild: bool,
        thread_id: int | None,
    ) -> str:
        """The batched prompt (ф5а §4.5): every buffered line as a `#id`-tagged,
        speaker-attributed INPUT line; the first turn wraps them into the whole
        PLACE / HISTORY / STATE picture; a REBUILD preamble when the last draft
        was discarded."""
        # f8b row 17: resolve every replied-to message id against the
        # deliveries map ONCE per batch; a FILE hit becomes a first-class file
        # reference, the raw quote stays the fallback (chat_id scoped).
        reply_ids = [
            line.reply_to_message_id
            for _s, line in entries
            if line.reply_to_message_id is not None
        ]
        resolved = await resolve_delivered_refs(
            self._delivered, topic.cfg.tg_group_id, reply_ids, case_id=topic.case.id
        )
        lines = []
        for speaker, line in entries:
            prefixed = speaker_prefix(
                speaker, line.text, message_id=line.message_id, stamp=line.ts
            )
            suffix = reply_line_suffix(
                reply_to_message_id=line.reply_to_message_id,
                reply_quote=line.reply_quote,
                resolved=resolved,
            )
            if suffix:
                prefixed = f"{prefixed} {suffix}"
            lines.append(prefixed)
        block = "\n".join(lines)
        if first_turn:
            prompt = await self._first_turn_prompt(
                topic=topic, input_block=block, thread_id=thread_id
            )
        else:
            prompt = f"INPUT:\n{block}"
        return f"{REBUILD_LINE}\n{prompt}" if rebuild else prompt

    def _routing_duty(self, case: DoctorCase) -> DoctorDutyKind | None:
        """The case's own routed duty (ф5а §4.9): prefer the group the case was
        created under; fall back to the doctor's first verdict duty for legacy
        NULL rows (backwards-read, database.md §19)."""
        if case.group_db_id is not None:
            row = self._registry.duty_for(case.doctor_id, case.group_db_id)
            if row is not None and row.duty is not DoctorDutyKind.VERDICT_OVERRIDE:
                return row.duty
        return self._registry.routing_duty_for_doctor(case.doctor_id)

    async def _first_turn_prompt(
        self, *, topic: TopicCase, input_block: str, thread_id: int | None
    ) -> str:
        """PLACE / HISTORY / STATE / INPUT — rebuilt from the DB once per dialog
        (K-6: re-injecting it every turn would re-anchor stale facts). The INPUT
        carries the whole batch's `#id`-tagged lines (ф5а §4.5). f7: the STATE
        block ends with the observer lines (pending proposal / open questions /
        recent relays — the brain's dedup source, design §4.2)."""
        case = topic.case
        snapshot = await self._case_repo.read_snapshot(case.id)
        header = snapshot.header
        facts = await self._history.case_brain_facts(case.contact_id)
        if not snapshot.rounds:
            # f9 §4.4 / grill §5.2: a QUESTION-born case has no delivered round.
            # Asking the lab for `send_id=0` is what used to crash here, so this
            # branch never touches the CollectedSet at all.
            program = header.program if header is not None else ""
            name = (
                (header.passport_name or header.girl_name)
                if header is not None
                else "—"
            )
            state_block = "\n".join(
                line
                for line in (
                    "pre-entry question stage — no delivered set yet",
                    facts.age_line_ru,
                )
                if line
            )
        else:
            latest = latest_round(snapshot)
            cs = await self._collected.collected_set(latest.send_id if latest else 0)
            duty = self._routing_duty(case)
            program = header.program if header is not None else cs.program
            name = (
                (header.passport_name or header.girl_name)
                if header is not None
                else (cs.passport_name or "—")
            )
            state_block = build_verdict_state(
                case=case,
                snapshot=snapshot,
                cs=cs,
                facts=facts,
                duty=duty.value if duty is not None else "surrogate_verdict",  # type: ignore[arg-type]
            )
        chat_id = topic.cfg.tg_group_id
        observer_lines = build_observer_state_lines(
            pending=await self._proposals.pending_for_topic(chat_id, thread_id),
            open_relays=await self._proposals.open_relays(chat_id, thread_id),
            recent=await self._proposals.recent_confirmed_relays(chat_id, thread_id),
            incoming_open=facts.open_questions_ru,
        )
        if observer_lines:
            state_block = "\n".join([state_block, *observer_lines])
        return (
            f"PLACE: {name} · {_PROGRAM_RU.get(program, program)}\n"
            f"{facts.history}\n"
            f"STATE:\n{state_block}\n"
            f"INPUT:\n{input_block}"
        )

    async def expected_line_for(self, topic: TopicCase) -> str:
        """ф6 T14: the ОЖИДАЕТСЯ line for the capture context — same snapshot +
        facts the STATE is built from. Composed once at dialog open so the runner
        can stash it into `brain_dialogs.context.expected`."""
        snapshot = await self._case_repo.read_snapshot(topic.case.id)
        facts = await self._history.case_brain_facts(topic.case.contact_id)
        return build_expected_line(
            snapshot=snapshot,
            plan_remaining_ru=facts.plan_remaining_ru,
            open_question=bool(facts.open_questions_ru),
        )

    async def evidence_pairs(
        self, topic: TopicCase, file_nos: Sequence[int]
    ) -> list[FilePair]:
        """Resolve decision-basis file NUMBERS to `(file_id, kind)` pairs from
        the case snapshot (f8b §4.9 ALWAYS-SHOW-THE-FILE); an unknown number is
        skipped with a WARNING (a stale basis never blocks the album post)."""
        snapshot = await self._case_repo.read_snapshot(topic.case.id)
        by_no = {
            ref.file_no: (ref.file_id, ref.kind)
            for rnd in snapshot.rounds
            for ref in rnd.file_refs
        }
        pairs: list[FilePair] = []
        for no in file_nos:
            pair = by_no.get(no)
            if pair is None:
                logger.warning(
                    "observer_evidence_file_no_unknown",
                    case_id=topic.case.id,
                    file_no=no,
                )
                continue
            pairs.append(pair)
        return pairs

    async def touch(self, case_id: int) -> None:
        """Keep the 12h idle sweep off a live interrogation."""
        await self._case_repo.touch_activity(case_id)
