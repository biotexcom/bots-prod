"""ф6 T7 — `record_donor_answer`: the §4.1-6 donor-try tool CODE floor.

Every precondition is proven by its own refusal; «yes» crosses the seam via
DonorTrySink, «no» writes nothing.
"""

from __future__ import annotations

import importlib
from collections.abc import Mapping
from datetime import UTC, datetime
from typing import Any, cast
from unittest.mock import AsyncMock

import pytest

from apps.doctor.config import DoctorGroupConfig, DoctorRegistry, DutyRow
from apps.doctor.models.case import DoctorCase
from apps.doctor.models.enums import DoctorDutyKind, DoctorGroupLabel
from apps.doctor.repositories.case_repo import DoctorCaseRepository
from apps.doctor.repositories.registry_repo import DoctorRegistryRepository
from libs.doctor_link import DonorTryPreconditions, DonorTrySink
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
_STRANGER_TG = 900
_CASE_ID = 11
_CONTACT_ID = 77
_MID = 601


def _registry() -> DoctorRegistry:
    row = DutyRow(
        duty_id=1,
        doctor_id=10,
        doctor_telegram_id=_DOCTOR_TG,
        doctor_full_name="Иванова Наталья",
        duty=DoctorDutyKind.SURROGATE_VERDICT,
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
        duties=(row,),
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
    def __init__(self, *, sink: AsyncMock, case_repo: AsyncMock, reg_repo: AsyncMock):
        self._by_type: dict[Any, Any] = {
            DonorTrySink: sink,
            DoctorCaseRepository: case_repo,
            DoctorRegistryRepository: reg_repo,
            DoctorRegistry: _registry(),
        }

    async def get(self, key: Any) -> Any:
        return self._by_type[key]


def _sink(
    *, rejected: bool = True, gate_open: bool = True, program: str = "surrogate_donor"
) -> AsyncMock:
    s = AsyncMock()
    s.donor_try_preconditions.return_value = DonorTryPreconditions(
        latest_d1_rejected=rejected,
        donor_age_gate_open=gate_open,
        effective_program=program,
    )
    return s


def _container(sink: AsyncMock) -> _Container:
    case_repo = AsyncMock()
    case_repo.get.return_value = _case()
    reg_repo = AsyncMock()
    return _Container(sink=sink, case_repo=case_repo, reg_repo=reg_repo)


def _tool() -> AssistantTool:
    clear_registry()
    import apps.doctor.mcp_tools_donor

    importlib.reload(apps.doctor.mcp_tools_donor)
    return next(t for t in all_tools() if t.name == "record_donor_answer")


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
    a: dict[str, Any] = {"answer": "yes", "authorized_by_message_id": _MID}
    a.update(over)
    return a


def _is_error(result: ToolResult) -> bool:
    return bool(result.get("is_error"))


async def test_yes_crosses_the_seam() -> None:
    sink = _sink()
    ctx = _ctx(_container(sink))
    result = await _tool().run(_args(), ctx)
    assert not _is_error(result)
    sink.record_donor_try_yes.assert_awaited_once()
    kwargs = sink.record_donor_try_yes.await_args.kwargs
    assert kwargs["contact_id"] == _CONTACT_ID
    assert kwargs["case_id"] == _CASE_ID
    # F2-05: the ✅ press's C7 seatbelt reads decision_committed — without it
    # every donor press ends in a false «outcome missing» error-topic page.
    assert ctx.signals.decision_committed is True
    assert ctx.signals.decision_kind == "donor_answer"
    assert ctx.signals.decision_answer == "yes"


async def test_no_writes_nothing() -> None:
    sink = _sink()
    ctx = _ctx(_container(sink))
    result = await _tool().run(_args(answer="no"), ctx)
    assert not _is_error(result)
    sink.record_donor_try_yes.assert_not_awaited()
    # F2-05: a «no» is still a committed ruling (the full stop stands).
    assert ctx.signals.decision_committed is True
    assert ctx.signals.decision_kind == "donor_answer"
    assert ctx.signals.decision_answer == "no"


async def test_refuses_without_confirm() -> None:
    sink = _sink()
    result = await _tool().run(_args(), _ctx(_container(sink), confirmed=False))
    assert _is_error(result)
    sink.record_donor_try_yes.assert_not_awaited()


async def test_refuses_uncited_author() -> None:
    sink = _sink()
    result = await _tool().run(
        _args(authorized_by_message_id=None), _ctx(_container(sink))
    )
    assert _is_error(result)
    sink.record_donor_try_yes.assert_not_awaited()


async def test_refuses_when_author_has_no_rights() -> None:
    sink = _sink()
    result = await _tool().run(
        _args(), _ctx(_container(sink), speakers={_MID: _STRANGER_TG})
    )
    assert _is_error(result)


async def test_refuses_when_latest_d1_not_a_reject() -> None:
    sink = _sink(rejected=False)
    result = await _tool().run(_args(), _ctx(_container(sink)))
    assert _is_error(result)
    sink.record_donor_try_yes.assert_not_awaited()


async def test_refuses_when_age_gate_closed() -> None:
    sink = _sink(gate_open=False)
    result = await _tool().run(_args(), _ctx(_container(sink)))
    assert _is_error(result)


async def test_refuses_for_pure_donor_program() -> None:
    sink = _sink(program="donor")
    result = await _tool().run(_args(), _ctx(_container(sink)))
    assert _is_error(result)
