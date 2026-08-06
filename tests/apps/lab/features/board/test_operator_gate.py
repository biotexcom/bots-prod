"""Board operator gate (1c §4.9): `lab_partner_operators` whitelist + active
OWNER bypass — the `laboratory` manager role is retired."""

from __future__ import annotations

from datetime import UTC, datetime
from unittest.mock import AsyncMock

from dishka import Provider, Scope, make_async_container, provide

from apps.lab.config import LabConfig
from apps.lab.features.board import _make_is_allowed
from apps.lab.repositories.lab_partners_repo import LabPartnersRepository
from libs.models.enums import ManagerRole
from libs.models.manager import Manager
from libs.repositories.protocols import ManagerAuthChecker
from tests.apps.lab.conftest import one_room

_LAB = LabConfig(lab_id=7, name="Lab", rooms=one_room(-100123))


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
        self, partners: LabPartnersRepository, checker: ManagerAuthChecker
    ) -> None:
        super().__init__()
        self._partners = partners
        self._checker = checker

    @provide(scope=Scope.REQUEST)
    def partners(self) -> LabPartnersRepository:
        return self._partners

    @provide(scope=Scope.REQUEST)
    def checker(self) -> ManagerAuthChecker:
        return self._checker


async def _gate(*, is_operator: bool, manager: Manager | None) -> bool:
    partners = AsyncMock(spec=LabPartnersRepository)
    partners.is_operator.return_value = is_operator
    checker = AsyncMock()
    checker.get_by_telegram_id.return_value = manager
    container = make_async_container(_GateDeps(partners, checker))
    try:
        is_allowed = _make_is_allowed(container, {7: _LAB})
        return await is_allowed(_LAB.primary_room.group_id, 555)
    finally:
        await container.close()


async def test_whitelisted_operator_allowed() -> None:
    assert await _gate(is_operator=True, manager=None) is True


async def test_plain_manager_denied() -> None:
    assert (
        await _gate(is_operator=False, manager=_manager(ManagerRole.MANAGER)) is False
    )


async def test_active_owner_allowed() -> None:
    assert await _gate(is_operator=False, manager=_manager(ManagerRole.OWNER)) is True


async def test_inactive_owner_denied() -> None:
    assert (
        await _gate(
            is_operator=False, manager=_manager(ManagerRole.OWNER, is_active=False)
        )
        is False
    )


async def test_unknown_user_denied() -> None:
    assert await _gate(is_operator=False, manager=None) is False


async def test_unknown_chat_denied() -> None:
    partners = AsyncMock(spec=LabPartnersRepository)
    checker = AsyncMock()
    container = make_async_container(_GateDeps(partners, checker))
    try:
        is_allowed = _make_is_allowed(container, {7: _LAB})
        assert await is_allowed(-999, 555) is False
        partners.is_operator.assert_not_awaited()
    finally:
        await container.close()
