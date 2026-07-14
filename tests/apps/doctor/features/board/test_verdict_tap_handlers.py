"""ф5 §4.7 / R1: a tap IS pronouncing a verdict — so the tap handlers re-check
the rights in CODE (never trusting the keyboard a stale client still shows) and
re-check whether the round is already committed before they change anything."""

from __future__ import annotations

from datetime import UTC, datetime
from unittest.mock import AsyncMock, MagicMock

import pytest
import structlog
from aiogram.types import CallbackQuery, Chat, InlineKeyboardMarkup, Message, User
from dishka import Provider, Scope, make_async_container, provide

from apps.doctor.config import DoctorGroupConfig, DoctorRegistry, DutyRow
from apps.doctor.features.board.callbacks import DoctorVerdictAction, DoctorVerdictCb
from apps.doctor.features.board.handlers import create_board_router
from apps.doctor.models.case import DoctorCase
from apps.doctor.models.enums import (
    ChosenKind,
    DoctorCaseEventType,
    DoctorDutyKind,
    DoctorGroupLabel,
    RoundKind,
)
from apps.doctor.models.snapshot import CaseRound, DoctorCaseSnapshot
from apps.doctor.repositories.case_repo import DoctorCaseRepository
from apps.doctor.repositories.registry_repo import DoctorRegistryRepository
from libs.telegram.group_sender import GroupSender

pytestmark = [pytest.mark.asyncio(loop_scope="session")]

_GROUP = -100_1
_DOCTOR_TG = 555
_NURSE_TG = 800
_CASE_ID = 11

_REGISTRY = DoctorRegistry(
    groups=(
        DoctorGroupConfig(
            group_db_id=1, tg_group_id=_GROUP, label=DoctorGroupLabel.DOCTOR_1
        ),
    ),
    duties=(
        DutyRow(
            duty_id=1,
            doctor_id=9,
            doctor_telegram_id=_DOCTOR_TG,
            doctor_full_name="Иванова Наталья",
            duty=DoctorDutyKind.SURROGATE_VERDICT,
            group_db_id=1,
            tg_group_id=_GROUP,
            is_primary=True,
        ),
    ),
)


def _handler(act: DoctorVerdictAction):  # type: ignore[no-untyped-def]
    """The registered callback handler for one verdict action."""
    router = create_board_router()
    for h in router.callback_query.handlers:
        if (
            h.callback.__name__
            == {
                DoctorVerdictAction.CHOOSE: "on_verdict_choose",
                DoctorVerdictAction.BACK: "on_verdict_back",
                DoctorVerdictAction.CONFIRM: "on_verdict_confirm",
            }[act]
        ):
            return h.callback
    raise AssertionError(f"no handler registered for {act}")


def _callback(act: DoctorVerdictAction, kind: ChosenKind, *, user_id: int):  # type: ignore[no-untyped-def]
    cb = MagicMock(spec=CallbackQuery)
    cb.data = DoctorVerdictCb(act=act, kind=kind, cid=_CASE_ID).pack()
    cb.from_user = User(id=user_id, is_bot=False, first_name="X")
    cb.message = Message.model_construct(
        message_id=77,
        date=datetime(2026, 7, 14, tzinfo=UTC),
        chat=Chat(id=_GROUP, type="supergroup"),
        message_thread_id=42,
    )
    return cb


def _snapshot(chosen: ChosenKind | None = None) -> DoctorCaseSnapshot:
    return DoctorCaseSnapshot(
        rounds=[
            CaseRound(
                no=1,
                kind=RoundKind.PRIMARY,
                send_id=5,
                chosen_kind=chosen,
                topic_card_message_id=77,
            )
        ]
    )


def _case_repo(
    *, committed: bool = False, chosen: ChosenKind | None = None
) -> AsyncMock:
    repo = AsyncMock()
    repo.get.return_value = DoctorCase(
        id=_CASE_ID,
        contact_id=77,
        doctor_id=9,
        topic_thread_id=42,
        pending_question=False,
        last_activity_at=datetime(2026, 7, 14, tzinfo=UTC),
    )
    repo.read_snapshot.return_value = _snapshot(chosen)
    repo.has_verdict_committed.return_value = committed
    repo.apply_to_snapshot.return_value = _snapshot(chosen)
    return repo


class _Deps(Provider):
    """The four injected deps of a verdict tap handler."""

    def __init__(self, case_repo: AsyncMock, reg_repo: AsyncMock, sender: AsyncMock):
        super().__init__()
        self._case_repo = case_repo
        self._reg_repo = reg_repo
        self._sender = sender

    @provide(scope=Scope.APP)
    def case_repo(self) -> DoctorCaseRepository:
        return self._case_repo

    @provide(scope=Scope.APP)
    def registry(self) -> DoctorRegistry:
        return _REGISTRY

    @provide(scope=Scope.APP)
    def registry_repo(self) -> DoctorRegistryRepository:
        return self._reg_repo

    @provide(scope=Scope.APP)
    def sender(self) -> GroupSender:
        return self._sender


async def _run(
    act: DoctorVerdictAction,
    kind: ChosenKind,
    *,
    user_id: int,
    case_repo: AsyncMock | None = None,
    reg_repo: AsyncMock | None = None,
) -> tuple[AsyncMock, AsyncMock, MagicMock]:
    repo = case_repo or _case_repo()
    registry_repo = reg_repo or AsyncMock()
    if reg_repo is None:
        registry_repo.nurse_id_of_group.return_value = None
    sender = AsyncMock()
    answer = MagicMock()
    answer.text = None
    container = make_async_container(_Deps(repo, registry_repo, sender))
    try:
        async with container() as request_container:
            await _handler(act)(
                _callback(act, kind, user_id=user_id),
                callback_answer=answer,
                dishka_container=request_container,
            )
    finally:
        await container.close()
    return repo, sender, answer


async def test_duty_doctor_choose_paints_the_confirm_row() -> None:
    repo, sender, _answer = await _run(
        DoctorVerdictAction.CHOOSE, ChosenKind.CURE_FIRST, user_id=_DOCTOR_TG
    )
    sender.edit_message_reply_markup.assert_awaited_once()
    kb = sender.edit_message_reply_markup.await_args.args[2]
    assert isinstance(kb, InlineKeyboardMarkup)
    labels = [b.text for row in kb.inline_keyboard for b in row]
    assert "✅ Да, лечение" in labels
    repo.apply_to_snapshot.assert_not_awaited()  # nothing persisted on a CHOOSE


async def test_stranger_tap_is_refused_with_a_toast_and_changes_nothing() -> None:
    repo, sender, answer = await _run(
        DoctorVerdictAction.CHOOSE, ChosenKind.APPROVED, user_id=999_999
    )
    assert answer.text  # the plain no-access toast (parent §4.16-C)
    sender.edit_message_reply_markup.assert_not_awaited()
    repo.apply_to_snapshot.assert_not_awaited()


async def test_nurse_tap_is_refused_on_a_non_repeat_girl() -> None:
    reg_repo = AsyncMock()
    reg_repo.nurse_id_of_group.return_value = 42  # she IS a nurse of this group
    repo, sender, answer = await _run(
        DoctorVerdictAction.CHOOSE,
        ChosenKind.APPROVED,
        user_id=_NURSE_TG,
        reg_repo=reg_repo,
    )
    assert answer.text
    sender.edit_message_reply_markup.assert_not_awaited()
    repo.apply_to_snapshot.assert_not_awaited()


async def test_confirm_persists_the_kind_and_logs_the_event() -> None:
    repo = _case_repo()
    with structlog.testing.capture_logs() as logs:
        _repo, sender, _answer = await _run(
            DoctorVerdictAction.CONFIRM,
            ChosenKind.CURE_FIRST,
            user_id=_DOCTOR_TG,
            case_repo=repo,
        )
    repo.apply_to_snapshot.assert_awaited_once()
    # the pure mutate sets chosen_kind on the LATEST round (idempotent, G2)
    mutate = repo.apply_to_snapshot.await_args.args[1]
    assert mutate(_snapshot()).rounds[-1].chosen_kind is ChosenKind.CURE_FIRST
    repo.insert_event.assert_awaited_once()
    assert repo.insert_event.await_args.args[1] is DoctorCaseEventType.KIND_CHOSEN
    sender.edit_message_reply_markup.assert_awaited_once()
    assert any(e["event"] == "doctor_kind_chosen" for e in logs)


async def test_confirm_on_a_committed_round_repaints_and_writes_nothing() -> None:
    repo = _case_repo(committed=True)
    _repo, sender, _answer = await _run(
        DoctorVerdictAction.CONFIRM,
        ChosenKind.APPROVED,
        user_id=_DOCTOR_TG,
        case_repo=repo,
    )
    repo.apply_to_snapshot.assert_not_awaited()  # the verdict already stands
    repo.insert_event.assert_not_awaited()
    kb = sender.edit_message_reply_markup.await_args.args[2]
    assert [b.text for row in kb.inline_keyboard for b in row] == ["📋 Список"]


async def test_back_re_derives_the_keyboard() -> None:
    repo, sender, _answer = await _run(
        DoctorVerdictAction.BACK, ChosenKind.APPROVED, user_id=_DOCTOR_TG
    )
    kb = sender.edit_message_reply_markup.await_args.args[2]
    labels = [b.text for row in kb.inline_keyboard for b in row]
    assert "🟢 Подходит" in labels  # back to state 1
    repo.apply_to_snapshot.assert_not_awaited()
