"""T27: General opens for talk on the LAB's rooms, stays cards-only for the doctor.

The flag is the whole difference, and it has no default — a future surface cannot
inherit whichever answer happened to be written into the guard.
"""

from __future__ import annotations

import inspect
from pathlib import Path
from unittest.mock import AsyncMock

import pytest

from libs.middleware.feature.topic_group_guard import TopicGroupGuard
from libs.templates.topic_group import TopicGroupTemplates
from tests.libs.middleware.test_topic_group_guard import _allow, _message

_GROUP = -100500
_GENERAL = 2


def _guard(*, allowed: bool, cards_only: bool) -> TopicGroupGuard:
    return TopicGroupGuard(
        _allow(allowed),
        group_id=_GROUP,
        board_topic_id=_GENERAL,
        general_is_cards_only=cards_only,
    )


async def test_general_talk_is_allowed_when_not_cards_only() -> None:
    guard = _guard(allowed=True, cards_only=False)
    msg = _message(is_bot=False, content_type="text")
    msg.message_thread_id = _GENERAL
    handler = AsyncMock(return_value="ok")

    assert await guard(handler, msg, {}) == "ok"
    msg.answer.assert_not_awaited()  # no «here you may not write» hint


async def test_general_stays_cards_only_for_the_doctor() -> None:
    guard = _guard(allowed=True, cards_only=True)
    msg = _message(is_bot=False, content_type="text")
    msg.message_thread_id = _GENERAL
    handler = AsyncMock()

    await guard(handler, msg, {})

    handler.assert_not_called()
    msg.answer.assert_awaited_once_with(TopicGroupTemplates.no_writing_here())


async def test_stranger_in_general_still_gets_no_access() -> None:
    # Opening a room to TALK does not open it to everyone.
    guard = _guard(allowed=False, cards_only=False)
    msg = _message(is_bot=False, content_type="text")
    msg.message_thread_id = _GENERAL
    handler = AsyncMock()

    await guard(handler, msg, {})

    handler.assert_not_called()
    msg.answer.assert_awaited_once_with(TopicGroupTemplates.no_access())


async def test_a_member_may_send_a_file_into_an_open_general() -> None:
    guard = _guard(allowed=True, cards_only=False)
    msg = _message(is_bot=False, content_type="photo")
    msg.message_thread_id = _GENERAL
    handler = AsyncMock(return_value="ok")

    assert await guard(handler, msg, {}) == "ok"


@pytest.mark.parametrize("cards_only", [True, False])
async def test_service_plaques_are_still_deleted_in_both_modes(
    cards_only: bool,
) -> None:
    guard = _guard(allowed=True, cards_only=cards_only)
    msg = _message(is_bot=True, content_type="pinned_message")
    msg.message_thread_id = _GENERAL
    handler = AsyncMock()

    await guard(handler, msg, {})

    handler.assert_not_called()


@pytest.mark.parametrize("cards_only", [True, False])
async def test_a_girls_topic_is_unaffected_by_the_flag(cards_only: bool) -> None:
    # The flag is about GENERAL only — a member's line in a girl's topic always
    # reached the handler and still does.
    guard = _guard(allowed=True, cards_only=cards_only)
    msg = _message(is_bot=False, content_type="text")
    msg.message_thread_id = 55
    handler = AsyncMock(return_value="ok")

    assert await guard(handler, msg, {}) == "ok"


def test_all_construction_sites_pass_the_flag_explicitly() -> None:
    # A source drift-lock: the flag has no default, so a NEW site cannot forget
    # it — but an existing one could be flipped by accident, and these answers
    # are a product decision, not an implementation detail. The LAB's answer
    # lives ONCE in the shared wiring helper (post-work extraction, dry clone
    # radar); every lab feature setup must route through it, or a hand-rolled
    # guard could carry the wrong answer unpinned.
    expected = {
        "apps/lab/features/wiring.py": "general_is_cards_only=False",
        "apps/doctor/features/board/__init__.py": "general_is_cards_only=True",
        "apps/doctor/features/dialog/__init__.py": "general_is_cards_only=True",
    }
    for path, flag in expected.items():
        assert flag in Path(path).read_text(encoding="utf-8"), f"{path} needs {flag}"
    for setup in (
        "apps/lab/features/board/__init__.py",
        "apps/lab/features/dialog/__init__.py",
        "apps/lab/features/rooms/__init__.py",
    ):
        body = Path(setup).read_text(encoding="utf-8")
        assert "scope_router_to_lab_rooms(" in body, f"{setup} bypasses the wiring"


def test_the_flag_has_no_default() -> None:
    parameter = inspect.signature(TopicGroupGuard.__init__).parameters[
        "general_is_cards_only"
    ]
    assert parameter.default is inspect.Parameter.empty


def test_the_lab_never_renders_the_cards_only_hint() -> None:
    # `no_writing_here` and `flood_wait` SURVIVE — the doctor still calls both.
    # What T27 removes is the LAB's reach to the first of them.
    for path in (
        "apps/lab/features/board/__init__.py",
        "apps/lab/features/dialog/__init__.py",
    ):
        assert "no_writing_here" not in Path(path).read_text(encoding="utf-8")
