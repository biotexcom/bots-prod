"""DoctorDialogService — everything a doctor's line needs before it reaches the
brain (ф5 §4.4).

The handler stays thin (handlers.md §1/§2): it parses the Telegram event and
hands the text here. This service resolves the girl's case from the topic, the
speaker from the registry, and — on the first turn — composes the whole picture
(PLACE / HISTORY / STATE) that the brain reads once per dialog.
"""

from __future__ import annotations

from dataclasses import dataclass

import structlog

from apps.doctor.config import DoctorGroupConfig, DoctorRegistry
from apps.doctor.models.case import DoctorCase
from apps.doctor.models.enums import DoctorDutyKind
from apps.doctor.models.snapshot import latest_round
from apps.doctor.repositories.case_repo import DoctorCaseRepository
from apps.doctor.repositories.registry_repo import DoctorRegistryRepository
from apps.doctor.services.speakers import Speaker, resolve_speaker, speaker_prefix
from apps.doctor.services.verdict_context import build_verdict_state
from libs.doctor_link import CaseHistoryReader
from libs.lab_link import CollectedSetReader
from libs.repositories.protocols import ManagerAuthChecker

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


@dataclass(frozen=True, slots=True)
class DoctorTurn:
    """One ready turn: who spoke, about whom, and the prompt the brain reads."""

    case: DoctorCase
    cfg: DoctorGroupConfig
    speaker: Speaker
    prompt: str
    input_line: str  # the speaker-prefixed line (logged as the behavioural capture)


class DoctorDialogService:
    """Compose a doctor's topic turn for the brain."""

    __slots__ = (
        "_case_repo",
        "_checker",
        "_collected",
        "_history",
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
    ) -> None:
        self._registry = registry
        self._case_repo = case_repo
        self._registry_repo = registry_repo
        self._checker = checker
        self._history = history
        self._collected = collected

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

    async def compose_turn(
        self,
        *,
        topic: TopicCase,
        telegram_id: int,
        text: str,
        reply_quote: str | None,
        first_turn: bool,
    ) -> DoctorTurn | None:
        """The prompt for one line. None = the writer is nobody the registry knows
        (the group guard already blocked strangers — this is defence in depth)."""
        case, cfg = topic.case, topic.cfg
        speaker = await resolve_speaker(
            self._registry,
            self._registry_repo,
            self._checker,
            tg_group_id=cfg.tg_group_id,
            group_db_id=cfg.group_db_id,
            telegram_id=telegram_id,
        )
        if speaker is None:
            logger.warning(
                "doctor_dialog_speaker_unknown",
                case_id=case.id,
                manager_id=telegram_id,
            )
            return None
        prefixed = speaker_prefix(speaker, text)
        if first_turn:
            prompt = await self._first_turn_prompt(case=case, prefixed=prefixed)
        elif reply_quote:
            prompt = f"INPUT: {prefixed}\nREPLY-TO: {reply_quote}"
        else:
            prompt = f"INPUT: {prefixed}"
        return DoctorTurn(
            case=case, cfg=cfg, speaker=speaker, prompt=prompt, input_line=prefixed
        )

    def _routing_duty(self, case: DoctorCase) -> DoctorDutyKind | None:
        """The case's own routed duty (ф5а §4.9): prefer the group the case was
        created under; fall back to the doctor's first verdict duty for legacy
        NULL rows (backwards-read, database.md §19)."""
        if case.group_db_id is not None:
            row = self._registry.duty_for(case.doctor_id, case.group_db_id)
            if row is not None and row.duty is not DoctorDutyKind.VERDICT_OVERRIDE:
                return row.duty
        return self._registry.routing_duty_for_doctor(case.doctor_id)

    async def _first_turn_prompt(self, *, case: DoctorCase, prefixed: str) -> str:
        """PLACE / HISTORY / STATE / INPUT — rebuilt from the DB once per dialog
        (K-6: re-injecting it every turn would re-anchor stale facts)."""
        snapshot = await self._case_repo.read_snapshot(case.id)
        header = snapshot.header
        latest = latest_round(snapshot)
        cs = await self._collected.collected_set(latest.send_id if latest else 0)
        facts = await self._history.case_brain_facts(case.contact_id)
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
        return (
            f"PLACE: {name} · {_PROGRAM_RU.get(program, program)}\n"
            f"{facts.history}\n"
            f"STATE:\n{state_block}\n"
            f"INPUT: {prefixed}"
        )

    async def touch(self, case_id: int) -> None:
        """Keep the 12h idle sweep off a live interrogation."""
        await self._case_repo.touch_activity(case_id)
