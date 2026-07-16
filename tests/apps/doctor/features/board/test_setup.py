"""Doctor board setup — the group filter + handler registration (ф4 T12)."""

from __future__ import annotations

from datetime import UTC, datetime

import pytest
from aiogram.types import Chat, Message

from apps.doctor.features.board.filters import DoctorGroupFilter
from apps.doctor.features.board.handlers import create_board_router

pytestmark = [pytest.mark.asyncio(loop_scope="session")]


def _msg(chat_id: int) -> Message:
    return Message.model_construct(
        message_id=1,
        date=datetime(2026, 1, 1, tzinfo=UTC),
        chat=Chat(id=chat_id, type="supergroup"),
    )


async def test_empty_registry_filter_matches_no_chat() -> None:
    empty = DoctorGroupFilter(frozenset())
    assert await empty(_msg(-100)) is False


async def test_configured_group_is_matched() -> None:
    f = DoctorGroupFilter(frozenset({-100}))
    assert await f(_msg(-100)) is True
    assert await f(_msg(-999)) is False


async def test_board_router_registers_topic_and_list_handlers() -> None:
    router = create_board_router()
    assert router.name == "doctor_board"
    # ф4: 📂 topic + 📋 list toggle. f7 §4.9: the verdict-kind taps are DEAD —
    # the kind is classified from words; no tap handler may return.
    assert [h.callback.__name__ for h in router.callback_query.handlers] == [
        "on_topic",
        "on_list_toggle",
    ]
