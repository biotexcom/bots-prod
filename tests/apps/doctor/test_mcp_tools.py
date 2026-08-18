"""ф5 §4.16-B: `record_response` — the CODE floor under the verdict.

Every invariant is proven by its own refusal: the brain can say whatever it
likes, but a verdict event without motivation, evidence, rights, a structural
kind or (for cure-first) a closing step is NOT written. The refusals are
brain-facing directives — they NAME the missing thing so the ladder can continue.
"""

from __future__ import annotations

import importlib
from collections.abc import Mapping
from datetime import UTC, datetime
from typing import Any, cast
from unittest.mock import AsyncMock

import pytest
import structlog

from apps.doctor.config import DoctorGroupConfig, DoctorRegistry, DutyRow
from apps.doctor.models.case import DoctorCase
from apps.doctor.models.enums import DoctorDutyKind, DoctorGroupLabel
from apps.doctor.models.snapshot import (
    CaseHeader,
    CaseRound,
    DoctorCaseSnapshot,
    FileRefEntry,
)
from apps.doctor.repositories.case_repo import DoctorCaseRepository
from apps.doctor.repositories.registry_repo import DoctorRegistryRepository
from libs.doctor_link import CandidateDoctorSink, DoctorVerdictKind
from libs.llm.mcp.registry import (
    AssistantTool,
    MessageId,
    TelegramUserId,
    ToolContext,
    ToolResult,
    all_tools,
    clear_registry,
)
from libs.models.enums import Surface

pytestmark = [pytest.mark.asyncio]

_TG_GROUP = -100_1
_GROUP_DB = 1
_DOCTOR_TG = 500
_CHIEF_TG = 700
_NURSE_TG = 800
_STRANGER_TG = 900
_CASE_ID = 11
_CONTACT_ID = 77


def _registry() -> DoctorRegistry:
    def _row(duty_id: int, doctor_id: int, duty: DoctorDutyKind, tg: int) -> DutyRow:
        return DutyRow(
            duty_id=duty_id,
            doctor_id=doctor_id,
            doctor_telegram_id=tg,
            doctor_full_name="Иванова Наталья",
            duty=duty,
            group_db_id=_GROUP_DB,
            tg_group_id=_TG_GROUP,
            is_primary=True,
        )

    return DoctorRegistry(
        groups=(
            DoctorGroupConfig(
                group_db_id=_GROUP_DB,
                tg_group_id=_TG_GROUP,
                label=DoctorGroupLabel.DOCTOR_1,
            ),
        ),
        duties=(
            _row(1, 10, DoctorDutyKind.SURROGATE_VERDICT, _DOCTOR_TG),
            _row(2, 30, DoctorDutyKind.VERDICT_OVERRIDE, _CHIEF_TG),
        ),
    )


def _snapshot() -> DoctorCaseSnapshot:
    return DoctorCaseSnapshot(
        header=CaseHeader(
            passport_file_id="pp",
            program="surrogate",
            girl_name="Каримова Камила",
            checklist=["ОАК", "ПЦР"],
        ),
        rounds=[
            CaseRound(
                no=1,
                kind="primary",
                send_id=5,
                file_refs=[
                    FileRefEntry(file_no=3, file_id="f-oak", kind="photo"),
                    FileRefEntry(file_no=7, file_id="f-pcr", kind="document"),
                ],
            )
        ],
    )


def _case() -> DoctorCase:
    return DoctorCase(
        id=_CASE_ID,
        contact_id=_CONTACT_ID,
        doctor_id=10,
        topic_thread_id=42,
        pending_question=False,
        last_activity_at=datetime(2026, 7, 14, tzinfo=UTC),
    )


class _Container:
    """Type-dispatching stub of the APP parent container (the MCP1 lesson)."""

    def __init__(self, *, sink: AsyncMock, case_repo: AsyncMock, reg_repo: AsyncMock):
        from apps.doctor.services.board_service import DoctorBoardService

        self._by_type: dict[Any, Any] = {
            CandidateDoctorSink: sink,
            DoctorCaseRepository: case_repo,
            DoctorRegistryRepository: reg_repo,
            DoctorRegistry: _registry(),
            # The no-button flow: the tool itself runs the quiet surface commit.
            DoctorBoardService: AsyncMock(spec=DoctorBoardService),
        }

    async def get(self, key: Any) -> Any:
        return self._by_type[key]


def _tool() -> AssistantTool:
    clear_registry()  # xdist: the registry is process-global (ф1 lesson)
    import apps.doctor.mcp_tools

    importlib.reload(apps.doctor.mcp_tools)
    return next(t for t in all_tools() if t.name == "record_response")


_MID = 601  # the #id the default citation points at (→ the duty doctor)


def _ctx(
    container: _Container,
    *,
    telegram_id: int = _DOCTOR_TG,
    confirmed: bool = True,
    case_id: int | None = _CASE_ID,
    speakers: dict[int, int] | None = None,
) -> ToolContext:
    return ToolContext(
        telegram_id=telegram_id,
        role=None,
        bot=AsyncMock(),
        container=container,  # type: ignore[arg-type]
        surface=Surface.DOCTOR_OPERATOR,
        contact_id=_CONTACT_ID,
        case_id=case_id,
        confirmed=confirmed,
        speakers=cast(
            Mapping[MessageId, TelegramUserId],
            {_MID: _DOCTOR_TG} if speakers is None else speakers,
        ),
    )


def _args(**over: Any) -> dict[str, Any]:
    args: dict[str, Any] = {
        "kind": "cure_first",
        "motivation": "ОАК от 8 июня — гемоглобин 90, анемия",
        "reason_code": "hemoglobin",
        "evidence_file_nos": [3],
        "plan": [
            {
                "order": 1,
                "step": "treatment",
                "text_ru": "Феррум Лек 1 таб × 2 р/день, 1 месяц",
                "text_uz": "Ferrum Lek 1 tab × 2 marta kuniga, 1 oy",
                "drug": "Феррум Лек",
                "dose": "1 таб × 2 р/день",
                "duration": "1 месяц",
                "closing": False,
            },
            {
                "order": 2,
                "step": "analyses",
                "text_ru": "ОАК повторно после курса",
                "text_uz": "Kursdan keyin UQT qayta",
                "closing": True,
            },
        ],
        "authorized_by_message_id": _MID,
        "verdict_pronounced": True,
    }
    args.update(over)
    return args


def _stubs() -> tuple[AsyncMock, AsyncMock, AsyncMock, _Container]:
    sink = AsyncMock(spec=CandidateDoctorSink)
    case_repo = AsyncMock(spec=DoctorCaseRepository)
    case_repo.get.return_value = _case()
    case_repo.read_snapshot.return_value = _snapshot()
    reg_repo = AsyncMock(spec=DoctorRegistryRepository)
    reg_repo.nurse_id_of_group.return_value = None
    return (
        sink,
        case_repo,
        reg_repo,
        _Container(sink=sink, case_repo=case_repo, reg_repo=reg_repo),
    )


def _refused(result: ToolResult) -> str:
    assert result.get("is_error") is True
    return str(result["content"][0]["text"])


# ── the pass path ────────────────────────────────────────────────────────────


async def test_records_the_verdict_with_resolved_evidence_and_duty() -> None:
    sink, _repo, _reg, container = _stubs()
    ctx = _ctx(container)
    with structlog.testing.capture_logs() as logs:
        result = await _tool().run(_args(), ctx)

    assert result.get("is_error") is not True
    sink.doctor_verdict.assert_awaited_once()
    kwargs = sink.doctor_verdict.await_args.args[0]
    assert kwargs.contact_id == _CONTACT_ID
    assert kwargs.case_id == _CASE_ID
    assert kwargs.doctor_id == 10
    assert kwargs.round_no == 1
    assert kwargs.program == "surrogate"
    assert kwargs.duty == "surrogate_verdict"  # the fold discriminator (K-1)
    assert kwargs.kind.value == "cure_first"
    assert kwargs.reason_code == "hemoglobin"
    assert kwargs.evidence_file_nos == [3]
    assert kwargs.evidence_file_ids == ["f-oak"]  # NUMBERS in, ids resolved
    assert kwargs.clinician_id == 10
    assert kwargs.clinician_kind == "doctor"
    assert kwargs.created_by == _DOCTOR_TG
    assert [s.closing for s in kwargs.plan] == [False, True]
    # the code-set outcome flag — as model-proof as a DB row (Clarify 4)
    assert ctx.signals.verdict_committed is True
    assert ctx.signals.verdict_kind == "cure_first"
    assert ctx.signals.verdict_has_treatment is True
    assert ctx.signals.verdict_has_analyses is True
    assert any(e["event"] == "doctor_tool_record_response_committed" for e in logs)


_ANALYSES_STEP = {
    "order": 1,
    "step": "analyses",
    "text_ru": "АМГ",
    "text_uz": "AMG",
    "closing": True,
}


async def test_preliminary_requires_an_analyses_step() -> None:
    """F2-68 §7: «предварительно подходит» EXISTS only on an incomplete panel —
    an empty plan makes it indistinguishable from a bare approved."""
    _sink, _repo, _reg, container = _stubs()
    result = await _tool().run(
        _args(kind="preliminary_approved", plan=[]), _ctx(container)
    )
    assert "at least one analysis" in _refused(result)


async def test_preliminary_requires_a_composed_summary() -> None:
    _sink, _repo, _reg, container = _stubs()
    result = await _tool().run(
        _args(kind="preliminary_approved", plan=[_ANALYSES_STEP]), _ctx(container)
    )
    assert result.get("is_error") is True


async def test_preliminary_commits_with_a_step_and_a_summary() -> None:
    sink, _repo, _reg, container = _stubs()
    result = await _tool().run(
        _args(
            kind="preliminary_approved",
            plan=[_ANALYSES_STEP],
            composed_ru="Предварительно подходит, нужны ещё анализы.",
            composed_uz="Oldindan mos keladi, yana tahlillar kerak.",
        ),
        _ctx(container),
    )
    assert result.get("is_error") is not True
    record = sink.doctor_verdict.await_args.args[0]
    assert record.kind is DoctorVerdictKind.PRELIMINARY_APPROVED
    assert record.composed_ru == "Предварительно подходит, нужны ещё анализы."


async def test_supersede_is_allowed_append_only() -> None:
    sink, _repo, _reg, container = _stubs()
    tool = _tool()
    await tool.run(_args(), _ctx(container))
    result = await tool.run(_args(kind="rejected", plan=[]), _ctx(container))
    assert result.get("is_error") is not True
    assert sink.doctor_verdict.await_count == 2


async def test_uzbek_plan_text_is_latinized_at_the_seam() -> None:
    # Invariant 7: the one Uzbek output the doctor brain produces passes the
    # Latin guard on its way to storage (the manager reads it later).
    sink, _repo, _reg, container = _stubs()
    args = _args()
    args["plan"][0]["text_uz"] = "Ferrum Lek 1 tab, 1 ой"  # Cyrillic slipped in
    await _tool().run(args, _ctx(container))
    stored = sink.doctor_verdict.await_args.args[0].plan[0].text_uz
    assert "ой" not in stored
    assert stored.endswith("oy")


# ── the refusal matrix (one test per invariant) ──────────────────────────────


async def test_an_unconfirmed_context_commits_no_press_gate_exists() -> None:
    # The no-button rework: the ✅-press gate is GONE — the cited author's
    # rights are the whole authorization, so `confirmed=False` (every batch
    # turn) records exactly like the old press turn did.
    sink, _repo, _reg, container = _stubs()
    result = await _tool().run(_args(), _ctx(container, confirmed=False))
    assert result.get("is_error") is not True
    sink.doctor_verdict.assert_awaited_once()


async def test_refuses_without_a_case_in_context() -> None:
    _sink, _repo, _reg, container = _stubs()
    with structlog.testing.capture_logs() as logs:
        text = _refused(await _tool().run(_args(), _ctx(container, case_id=None)))
    assert "case" in text.lower()
    assert any(e["log_level"] == "error" for e in logs)  # the seam lost the case


async def test_refuses_an_unknown_kind_naming_all_four() -> None:
    """fix-4 post-work: `_KINDS` is enum-derived, so the refusal names every
    kind — incl. `preliminary_approved` (F2-67); a hardcoded 3-member list
    would silently stop teaching the brain the fourth kind exists."""
    _sink, _repo, _reg, container = _stubs()
    text = _refused(await _tool().run(_args(kind="maybe"), _ctx(container)))
    assert "approved" in text and "cure_first" in text and "rejected" in text
    assert "preliminary_approved" in text


async def test_refuses_when_the_cited_author_is_a_stranger() -> None:
    # B1: rights key on the CITED author now, not the presser — a #id pointing at
    # a non-rights-holder is refused.
    sink, _repo, _reg, container = _stubs()
    text = _refused(
        await _tool().run(_args(), _ctx(container, speakers={_MID: _STRANGER_TG}))
    )
    assert "authorize" in text or "duty" in text
    sink.doctor_verdict.assert_not_awaited()


async def test_refuses_when_the_cited_author_is_a_nurse() -> None:
    sink, _repo, reg_repo, container = _stubs()
    reg_repo.nurse_id_of_group.return_value = 42  # she IS a nurse of this group
    text = _refused(
        await _tool().run(_args(), _ctx(container, speakers={_MID: _NURSE_TG}))
    )
    assert "authorize" in text or "duty" in text
    sink.doctor_verdict.assert_not_awaited()


async def test_uncited_verdict_is_refused_with_the_citation_directive() -> None:
    _sink, _repo, _reg, container = _stubs()
    text = _refused(
        await _tool().run(_args(authorized_by_message_id=None), _ctx(container))
    )
    assert "cite the #id" in text


async def test_unknown_message_id_is_refused() -> None:
    _sink, _repo, _reg, container = _stubs()
    # a #id the code never saw (not in speakers) — the model cannot invent one.
    text = _refused(
        await _tool().run(_args(authorized_by_message_id=999), _ctx(container))
    )
    assert "cite the #id" in text


async def test_bool_id_is_not_an_int() -> None:
    _sink, _repo, _reg, container = _stubs()
    text = _refused(
        await _tool().run(_args(authorized_by_message_id=True), _ctx(container))
    )
    assert "cite the #id" in text


async def test_cited_nurse_is_refused_but_cited_doctor_commits() -> None:
    """B1 double-lock split: the verdict's clinician is the CITED author; the
    presser is `created_by` (a DIFFERENT id) — cite the nurse → refused, cite the
    doctor → committed under the doctor's rights."""
    sink, _repo, _reg, container = _stubs()
    speakers = {700: _NURSE_TG, 701: _DOCTOR_TG}
    # citing the nurse's line → refused
    refused = await _tool().run(
        _args(authorized_by_message_id=700), _ctx(container, speakers=speakers)
    )
    assert refused.get("is_error") is True
    sink.doctor_verdict.assert_not_awaited()
    # citing the doctor's line → committed, presser stays created_by
    ok = await _tool().run(
        _args(authorized_by_message_id=701),
        _ctx(container, telegram_id=_CHIEF_TG, speakers=speakers),
    )
    assert ok.get("is_error") is not True
    record = sink.doctor_verdict.await_args.args[0]
    assert record.clinician_kind == "doctor"
    assert record.clinician_id == 10  # the cited doctor
    assert record.created_by == _CHIEF_TG  # the presser — a different id


async def test_rejected_requires_motivation_and_evidence() -> None:
    # Policy B (owner Q3): motivation + evidence are mandatory ONLY on rejected.
    _sink, _repo, _reg, container = _stubs()
    text = _refused(
        await _tool().run(
            _args(kind="rejected", motivation="  ", plan=[]), _ctx(container)
        )
    )
    assert "motivation" in text
    text = _refused(
        await _tool().run(
            _args(kind="rejected", evidence_file_nos=[], plan=[]), _ctx(container)
        )
    )
    assert "evidence" in text


async def test_approved_allows_empty_motivation_and_evidence() -> None:
    # Policy B: approved records as voiced — empty motivation/evidence are valid.
    # fix-1 F2-59: a BARE approved verdict (empty plan) additionally needs the
    # doctor's live manager-card summary — supplied here so this test keeps
    # pinning Policy B and not the new belt (which has its own tests below).
    sink, _repo, _reg, container = _stubs()
    result = await _tool().run(
        _args(
            kind="approved",
            motivation="",
            evidence_file_nos=[],
            plan=[],
            composed_ru="Подходит.",
            composed_uz="Mos keladi.",
        ),
        _ctx(container),
    )
    assert not result.get("is_error"), result
    record = sink.doctor_verdict.await_args.args[0]
    assert record.kind.value == "approved"
    assert record.motivation == ""
    assert record.evidence_file_nos == []


async def test_refuses_an_unknown_reason_code_listing_the_allowed() -> None:
    _sink, _repo, _reg, container = _stubs()
    text = _refused(await _tool().run(_args(reason_code="vibes"), _ctx(container)))
    assert "hemoglobin" in text and "other" in text


async def test_refuses_an_unknown_file_number_with_the_valid_range() -> None:
    # G4 / F-Z8a: the model carries NUMBERS; the code resolves the ids and names
    # the range instead of trusting an invented one.
    _sink, _repo, _reg, container = _stubs()
    text = _refused(await _tool().run(_args(evidence_file_nos=[9]), _ctx(container)))
    assert "9" in text and "1..7" in text


async def test_refuses_cure_first_without_a_closing_step() -> None:
    _sink, _repo, _reg, container = _stubs()
    args = _args()
    args["plan"] = [args["plan"][0]]  # treatment only — nothing closes the loop
    text = _refused(await _tool().run(args, _ctx(container)))
    assert "closing" in text
    # ...while `approved` + the same plan is exempt (a re-take is not always needed)
    ok = await _tool().run(_args(kind="approved", plan=args["plan"]), _ctx(container))
    assert ok.get("is_error") is not True


async def test_refuses_when_no_round_was_delivered_yet() -> None:
    sink, case_repo, _reg, container = _stubs()
    case_repo.read_snapshot.return_value = DoctorCaseSnapshot()
    text = _refused(await _tool().run(_args(), _ctx(container)))
    assert "round" in text
    sink.doctor_verdict.assert_not_awaited()


async def test_tool_is_gated_to_the_doctor_surface_only() -> None:
    assert _tool().surfaces == frozenset({Surface.DOCTOR_OPERATOR})


async def test_rights_are_scoped_to_the_cases_routed_group() -> None:
    """ф5а §4.9: a case routed under group 2 resolves verdict rights against
    GROUP 2 — a doctor holding a duty ONLY in group 1 is refused; the group-2
    duty doctor commits. Closes the two-group mis-route landmine."""

    def _row(
        doctor_id: int, duty: DoctorDutyKind, tg: int, gid: int, tgg: int
    ) -> DutyRow:
        return DutyRow(
            duty_id=doctor_id,
            doctor_id=doctor_id,
            doctor_telegram_id=tg,
            doctor_full_name="Доктор",
            duty=duty,
            group_db_id=gid,
            tg_group_id=tgg,
            is_primary=True,
        )

    registry = DoctorRegistry(
        groups=(
            DoctorGroupConfig(
                group_db_id=1, tg_group_id=-100_1, label=DoctorGroupLabel.DOCTOR_1
            ),
            DoctorGroupConfig(
                group_db_id=2, tg_group_id=-100_2, label=DoctorGroupLabel.DOCTOR_2
            ),
        ),
        duties=(
            _row(10, DoctorDutyKind.SURROGATE_VERDICT, 500, 1, -100_1),
            _row(20, DoctorDutyKind.DONOR_VERDICT, 600, 2, -100_2),
        ),
    )
    case = DoctorCase(
        id=_CASE_ID,
        contact_id=_CONTACT_ID,
        doctor_id=20,  # routed to the group-2 doctor
        topic_thread_id=42,
        pending_question=False,
        last_activity_at=datetime(2026, 7, 14, tzinfo=UTC),
        group_db_id=2,
    )
    _sink, case_repo, _reg_repo, container = _stubs()
    case_repo.get.return_value = case
    container._by_type[DoctorRegistry] = registry
    tool = _tool()

    # citing doctor A (serves group 1 ONLY) — refused against the case's group 2.
    refused = await tool.run(_args(), _ctx(container, speakers={_MID: 500}))
    assert refused.get("is_error") is True

    # citing the group-2 duty doctor — commits.
    ok = await tool.run(_args(), _ctx(container, speakers={_MID: 600}))
    assert ok.get("is_error") is not True


# ---- fix-1 T16: the composed-text belt (F2-59) --------------------------------


async def test_bare_approved_without_composed_text_is_refused() -> None:
    """F2-59: approved + empty plan leaves the manager's card with nothing
    human on it — the doctor's live summary is mandatory there."""
    sink, _repo, _reg, container = _stubs()

    out = await _tool().run(
        _args(kind="approved", motivation="", evidence_file_nos=[], plan=[]),
        _ctx(container),
    )

    assert out.get("is_error")
    assert "composed_ru" in out["content"][0]["text"]
    sink.doctor_verdict.assert_not_awaited()


async def test_bare_approved_with_composed_text_commits_them() -> None:
    sink, _repo, _reg, container = _stubs()

    out = await _tool().run(
        _args(
            kind="approved",
            motivation="",
            evidence_file_nos=[],
            plan=[],
            composed_ru="Подходит. Претензий нет.",
            composed_uz="Mos keladi. E'tiroz yo'q.",
        ),
        _ctx(container),
    )

    assert not out.get("is_error")
    record = sink.doctor_verdict.await_args.args[0]
    assert record.composed_ru == "Подходит. Претензий нет."
    assert record.composed_uz == "Mos keladi. E'tiroz yo'q."


async def test_approved_with_a_plan_needs_no_composed_text() -> None:
    """A plan IS the human content — no summary demanded."""
    sink, _repo, _reg, container = _stubs()

    out = await _tool().run(
        _args(
            kind="approved",
            motivation="",
            evidence_file_nos=[],
            plan=[
                {
                    "order": 1,
                    "step": "treatment",
                    "text_ru": "Пить фолиевую",
                    "text_uz": "Foliy ichish",
                    "closing": False,
                }
            ],
        ),
        _ctx(container),
    )

    assert not out.get("is_error")
    sink.doctor_verdict.assert_awaited()


@pytest.mark.parametrize(
    "half",
    [
        {"composed_ru": "Подходит."},
        {"composed_uz": "Mos keladi."},
    ],
    ids=["ru_only", "uz_only"],
)
async def test_bare_approved_half_bilingual_composed_is_refused(
    half: dict[str, str],
) -> None:
    """Post-work mutation gap: the belt's `and` — one language alone must
    still refuse (F2-59 guarantees a FULLY bilingual manager-card line)."""
    sink, _repo, _reg, container = _stubs()

    out = await _tool().run(
        _args(kind="approved", motivation="", evidence_file_nos=[], plan=[], **half),
        _ctx(container),
    )

    assert out.get("is_error")
    sink.doctor_verdict.assert_not_awaited()


async def test_composed_uz_is_latinized_before_commit() -> None:
    """Post-work mutation gap: the guard_uzbek_latin call on composed_uz —
    a Cyrillic leak in the doctor brain's Uzbek line must be transliterated
    before the record is committed (deleting the call kept the suite green)."""
    from libs.core.uzbek_latin import contains_cyrillic

    sink, _repo, _reg, container = _stubs()

    out = await _tool().run(
        _args(
            kind="approved",
            motivation="",
            evidence_file_nos=[],
            plan=[],
            composed_ru="Подходит.",
            composed_uz="Мос келади.",  # Cyrillic Uzbek leak
        ),
        _ctx(container),
    )

    assert not out.get("is_error")
    record = sink.doctor_verdict.await_args.args[0]
    assert not contains_cyrillic(record.composed_uz)
    assert record.composed_ru == "Подходит."  # RU untouched


async def test_an_unpronounced_kind_is_refused_with_the_fixed_question() -> None:
    # Owner 2026-08-18: every kind is the rights holder's OWN expressed
    # decision — an inferred kind (the live bare-prescription case) is sent
    # back to the fixed question.
    sink, _repo, _reg, container = _stubs()
    result = await _tool().run(
        _args(kind="approved", plan=[], verdict_pronounced=False), _ctx(container)
    )
    assert result.get("is_error") is True
    assert "fixed question" in _refused(result)
    sink.doctor_verdict.assert_not_awaited()


async def test_a_rejected_verdict_with_a_plan_is_refused() -> None:
    # The consistency matrix: «does not fit, but treat her» is a contradiction.
    sink, _repo, _reg, container = _stubs()
    result = await _tool().run(
        _args(kind="rejected", motivation="анемия", evidence_file_nos=[3]),
        _ctx(container),
    )
    assert result.get("is_error") is True
    assert "cannot carry plan steps" in _refused(result)
    sink.doctor_verdict.assert_not_awaited()


async def test_every_pronounced_combination_commits() -> None:
    """Owner 2026-08-18 — the 100% outcome matrix: every legal kind+plan
    combination records once pronounced; the sink sees exactly the steps."""
    treatment = {
        "order": 1,
        "step": "treatment",
        "text_ru": "Полижинакс 1 свеча на ночь, 10 дней",
        "text_uz": "Polijinaks 1 sham kechasi, 10 kun",
        "closing": False,
    }
    retake = {
        "order": 2,
        "step": "analyses",
        "text_ru": "ОАК повторно после курса",
        "text_uz": "Kursdan keyin UQT qayta",
        "closing": True,
    }
    combos: list[dict[str, Any]] = [
        # подходит (bare — needs the composed summary)
        {
            "kind": "approved",
            "plan": [],
            "composed_ru": "Всё в норме, подходит.",
            "composed_uz": "Hammasi normada, to'g'ri keladi.",
        },
        # подходит и лечение
        {"kind": "approved", "plan": [treatment]},
        # подходит и доп. анализы
        {"kind": "approved", "plan": [retake]},
        # подходит, лечение и доп. анализы
        {"kind": "approved", "plan": [treatment, retake]},
        # сначала лечение (закрывающий шаг обязателен)
        {"kind": "cure_first", "plan": [treatment, retake]},
        # сначала только досдать анализы
        {"kind": "cure_first", "plan": [retake]},
        # не подходит (причина + доказательства, БЕЗ плана)
        {
            "kind": "rejected",
            "plan": [],
            "motivation": "анемия",
            "evidence_file_nos": [3],
        },
    ]
    for combo in combos:
        sink, _repo, _reg, container = _stubs()
        result = await _tool().run(_args(**combo), _ctx(container))
        assert result.get("is_error") is not True, (combo["kind"], result)
        record = sink.doctor_verdict.await_args.args[0]
        assert record.kind.value == combo["kind"]
        assert len(record.plan) == len(combo["plan"])
