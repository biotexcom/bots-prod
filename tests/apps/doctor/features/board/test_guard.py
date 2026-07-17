"""Doctor group guard (f8a §4.1, owner 2026-07-17): duty holders + nurses write;
managers AND the owner stay read-only (the owner is off the doctor allow-list)."""

from __future__ import annotations

from datetime import UTC, datetime
from unittest.mock import AsyncMock

import pytest
from dishka import Provider, Scope, make_async_container, provide

from apps.doctor.config import DoctorGroupConfig, DoctorRegistry, DutyRow
from apps.doctor.features.board import _make_is_allowed
from apps.doctor.models.enums import DoctorDutyKind, DoctorGroupLabel
from apps.doctor.repositories.registry_repo import DoctorRegistryRepository
from libs.models.enums import ManagerRole
from libs.models.manager import Manager
from libs.repositories.protocols import ManagerAuthChecker

pytestmark = [pytest.mark.asyncio(loop_scope="session")]

_GROUP = -100
_HOLDER_TG = 555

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
            doctor_telegram_id=_HOLDER_TG,
            doctor_full_name="Dr",
            duty=DoctorDutyKind.SURROGATE_VERDICT,
            group_db_id=1,
            tg_group_id=_GROUP,
            is_primary=True,
        ),
    ),
)


def _manager(role: ManagerRole, *, is_active: bool = True) -> Manager:
    return Manager(
        id=1,
        telegram_id=1,
        pseudonym="x",
        role=role,
        is_active=is_active,
        created_at=datetime(2026, 1, 1, tzinfo=UTC),
    )


class _GateDeps(Provider):
    def __init__(
        self, repo: DoctorRegistryRepository, checker: ManagerAuthChecker
    ) -> None:
        super().__init__()
        self._repo = repo
        self._checker = checker

    @provide(scope=Scope.REQUEST)
    def repo(self) -> DoctorRegistryRepository:
        return self._repo

    @provide(scope=Scope.REQUEST)
    def checker(self) -> ManagerAuthChecker:
        return self._checker


async def _gate(
    *, user_id: int, is_nurse: bool = False, manager: Manager | None = None
) -> bool:
    repo = AsyncMock(spec=DoctorRegistryRepository)
    repo.is_nurse_of_group.return_value = is_nurse
    checker = AsyncMock()
    checker.get_by_telegram_id.return_value = manager
    container = make_async_container(_GateDeps(repo, checker))
    try:
        is_allowed = _make_is_allowed(container, _REGISTRY)
        return await is_allowed(_GROUP, user_id)
    finally:
        await container.close()


async def test_duty_holder_allowed() -> None:
    assert await _gate(user_id=_HOLDER_TG) is True


async def test_nurse_allowed() -> None:
    assert await _gate(user_id=999, is_nurse=True) is True


async def test_active_owner_denied() -> None:
    # f8a §4.1: the owner is off the doctor allow-list — even an active OWNER is
    # now read-only in the doctor group (D5 owner-write is superseded).
    assert await _gate(user_id=7, manager=_manager(ManagerRole.OWNER)) is False


async def test_plain_manager_denied() -> None:
    assert await _gate(user_id=7, manager=_manager(ManagerRole.MANAGER)) is False


async def test_stranger_denied() -> None:
    assert await _gate(user_id=7) is False


async def test_unknown_chat_denied() -> None:
    repo = AsyncMock(spec=DoctorRegistryRepository)
    checker = AsyncMock()
    container = make_async_container(_GateDeps(repo, checker))
    try:
        is_allowed = _make_is_allowed(container, _REGISTRY)
        assert await is_allowed(-999, _HOLDER_TG) is False
        repo.is_nurse_of_group.assert_not_awaited()
    finally:
        await container.close()
