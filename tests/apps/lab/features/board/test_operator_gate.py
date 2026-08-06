"""The board's membership gate.

Was (1c §4.9): the `lab_partner_operators` whitelist plus an active-OWNER bypass.
Is (T25): the ROOM ROSTER's union — lab operators, managers, the owner, doctors
and nurses — because a room now holds all of them at once. The two admitted sets
overlap exactly where they must: everybody the old gate let in, this one lets in.
"""

from __future__ import annotations

from unittest.mock import AsyncMock

import pytest
from dishka import Provider, Scope, make_async_container, provide

from apps.lab.config import LabConfig
from apps.lab.features.board import _make_is_allowed
from libs.models.enums import SpeakerRole
from libs.rooms.roster import RoomRoster
from tests.apps.lab.conftest import one_room, two_rooms

_LAB = LabConfig(lab_id=7, name="Lab", rooms=one_room(-100123))
_PAIR = LabConfig(lab_id=7, name="Lab", rooms=two_rooms(-100123, -100124))


class _GateDeps(Provider):
    def __init__(self, roster: RoomRoster) -> None:
        super().__init__()
        self._roster = roster

    @provide(scope=Scope.REQUEST)
    def roster(self) -> RoomRoster:
        return self._roster


async def _gate(
    *, role: SpeakerRole | None, lab: LabConfig = _LAB, chat_id: int | None = None
) -> bool:
    roster = AsyncMock(spec=RoomRoster)
    roster.role_of.return_value = role
    roster.is_allowed.return_value = role is not None
    container = make_async_container(_GateDeps(roster))
    try:
        is_allowed = _make_is_allowed(container, {7: lab})
        return await is_allowed(
            lab.primary_room.group_id if chat_id is None else chat_id, 555
        )
    finally:
        await container.close()


async def test_whitelisted_operator_allowed() -> None:
    assert await _gate(role=SpeakerRole.LAB_OPERATOR) is True


async def test_active_owner_allowed() -> None:
    assert await _gate(role=SpeakerRole.OWNER) is True


@pytest.mark.parametrize(
    "role",
    [
        SpeakerRole.MANAGER,
        SpeakerRole.DOCTOR,
        SpeakerRole.CHIEF_DOCTOR,
        SpeakerRole.NURSE,
    ],
)
async def test_guard_admits_every_profession_the_room_holds(
    role: SpeakerRole,
) -> None:
    # The old gate refused a plain manager, a doctor and a nurse. A room is a
    # shared workplace now, so all four belong.
    assert await _gate(role=role) is True


async def test_unknown_user_denied() -> None:
    assert await _gate(role=None) is False


async def test_a_chat_outside_the_registry_is_refused_without_a_query() -> None:
    roster = AsyncMock(spec=RoomRoster)
    container = make_async_container(_GateDeps(roster))
    try:
        is_allowed = _make_is_allowed(container, {7: _LAB})
        assert await is_allowed(-999_999, 555) is False
    finally:
        await container.close()
    roster.is_allowed.assert_not_awaited()


async def test_both_rooms_of_a_lab_resolve_to_the_same_lab() -> None:
    for room in _PAIR.rooms_in_order:
        assert (
            await _gate(
                role=SpeakerRole.LAB_OPERATOR, lab=_PAIR, chat_id=room.group_id
            )
            is True
        )
