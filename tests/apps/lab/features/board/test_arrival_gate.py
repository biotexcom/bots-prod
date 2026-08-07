"""Only a lab operator presses the arrival pair (plan T26, queue §12 (4)/(5)).

A room holds doctors, nurses and managers beside the operator, and every one of
them can SEE the card. Only the person standing at the laboratory knows whether
the girl walked in — so everybody else gets a toast instead of marking her
arrived by accident.
"""

from __future__ import annotations

from datetime import UTC, datetime
from unittest.mock import AsyncMock

import pytest
from aiogram.types import CallbackQuery, Chat, Message, User

from apps.lab.config import LabConfig
from apps.lab.features.board.handlers import _is_operator_press
from apps.lab.repositories.lab_partners_repo import LabPartnersRepository
from libs.core.i18n import _lang_var
from libs.templates.topic_group import TopicGroupTemplates
from tests.apps.lab.conftest import one_room, two_rooms

_GROUP = -1_001_234_567_890
_OTHER_GROUP = -1_009_999_999_999
_OPERATOR = 555
_STAMP = datetime(2026, 8, 6, tzinfo=UTC)
_DOCTOR = 777

_REGISTRY = {7: LabConfig(lab_id=7, name="Lab", rooms=one_room(_GROUP))}


def _press(user_id: int, chat_id: int = _GROUP) -> CallbackQuery:
    chat = Chat(id=chat_id, type="supergroup")
    message = Message(
        message_id=10,
        date=_STAMP,
        chat=chat,
    )
    return CallbackQuery(
        id="1",
        from_user=User(id=user_id, is_bot=False, first_name="X"),
        chat_instance="c",
        message=message,
        data="x",
    )


def _partners(*, is_operator: bool) -> LabPartnersRepository:
    repo = AsyncMock(spec=LabPartnersRepository)
    repo.is_operator.return_value = is_operator
    return repo


async def test_lab_operator_may_press_arrive() -> None:
    assert (
        await _is_operator_press(
            _press(_OPERATOR), _REGISTRY, _partners(is_operator=True)
        )
        is True
    )


async def test_a_doctor_in_the_room_is_refused() -> None:
    assert (
        await _is_operator_press(
            _press(_DOCTOR), _REGISTRY, _partners(is_operator=False)
        )
        is False
    )


async def test_the_gate_asks_about_this_labs_operator_not_any() -> None:
    partners = _partners(is_operator=True)
    await _is_operator_press(_press(_OPERATOR), _REGISTRY, partners)
    partners.is_operator.assert_awaited_once_with(_OPERATOR, 7)  # type: ignore[attr-defined]


async def test_operator_of_lab_a_cannot_mark_arrival_on_lab_b() -> None:
    # The press arrives in a chat this registry does not own at all.
    partners = _partners(is_operator=True)
    assert (
        await _is_operator_press(_press(_OPERATOR, _OTHER_GROUP), _REGISTRY, partners)
        is False
    )
    partners.is_operator.assert_not_awaited()  # type: ignore[attr-defined]


async def test_either_room_of_the_pair_resolves_to_the_same_lab() -> None:
    registry = {7: LabConfig(lab_id=7, name="Lab", rooms=two_rooms(_GROUP, -1_002))}
    for chat_id in (_GROUP, -1_002):
        partners = _partners(is_operator=True)
        assert (
            await _is_operator_press(_press(_OPERATOR, chat_id), registry, partners)
            is True
        )
        partners.is_operator.assert_awaited_once_with(_OPERATOR, 7)  # type: ignore[attr-defined]


def test_the_refusal_is_the_owners_exact_string() -> None:
    _lang_var.set("ru")
    assert (
        TopicGroupTemplates.only_operator_presses()
        == "🔴 Эту кнопку нажимает только лаборант"
    )


def test_uz_branch() -> None:
    _lang_var.set("uz")
    assert (
        TopicGroupTemplates.only_operator_presses()
        == "🔴 Bu tugmani faqat laborant bosadi"
    )


@pytest.mark.parametrize("action", ["ARRIVE", "NO_SHOW", "ARRIVE_OK", "NO_SHOW_OK"])
def test_the_gate_covers_both_presses_and_both_confirm_twins(action: str) -> None:
    # A confirm press is reachable by anyone once somebody else put the row on
    # the card, so gating only the first press would leave the door open.
    # The two OPENERS gate through their shared body `_offer_confirm_row`
    # (post-work extraction, dry clone radar); the two CONFIRMS call the gate
    # directly — so the block must show 2 helper calls + 2 direct calls, and the
    # helper itself must contain the gate or the openers' half is vacuous.
    from pathlib import Path

    source = Path("apps/lab/features/board/handlers.py").read_text(encoding="utf-8")
    helper = source.split("async def _offer_confirm_row", 1)[1].split(
        "def _register_arrival_pair", 1
    )[0]
    assert "_is_operator_press" in helper
    block = source.split("def _register_arrival_pair", 1)[1].split(
        "def create_board_router", 1
    )[0]
    assert f"LabCardAction.{action}))" in block
    assert block.count("_offer_confirm_row(") == 2
    assert block.count("_is_operator_press") == 2
