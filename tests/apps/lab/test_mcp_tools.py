"""The lab hands — place_file / discard_file (owner 2026-08-09).

Unit-level: the container is a stub whose request scope hands back mocks; what
is proven is the seam discipline (no send → loud error), the word→slot
resolution, the record() routing, and the both-rooms delete + journal of a
discard."""

from __future__ import annotations

from contextlib import asynccontextmanager
from types import SimpleNamespace
from typing import Any
from unittest.mock import AsyncMock

import pytest

from apps.lab.config import LabConfig
from apps.lab.mcp_tools import _run_discard_file, _run_place_file
from apps.lab.models.enums import LabProgram
from apps.lab.models.snapshot import build_initial_snapshot
from apps.lab.repositories.lab_repo import LabRepository
from apps.lab.services.lab_intake_service import LabIntakeService
from libs.files.repo import FilesRepository
from libs.llm.mcp.registry import ToolContext, all_tools
from libs.models.enums import Surface
from libs.rooms.feed import RoomFeed
from libs.rooms.models import RoomRef

pytestmark = [pytest.mark.asyncio]

UZ_GROUP, RU_GROUP = -1_001_000_000_001, -1_001_000_000_002


def _registry() -> dict[int, LabConfig]:
    return {
        7: LabConfig(
            lab_id=7,
            name="Lab",
            rooms={
                "uz": RoomRef(room_id=11, group_id=UZ_GROUP, language="uz"),
                "ru": RoomRef(room_id=12, group_id=RU_GROUP, language="ru"),
            },
        )
    }


class _Container:
    """A stub Dishka container: `async with c() as req: req.get(T)` → mocks."""

    def __init__(self, deps: dict[type, Any]) -> None:
        self._deps = deps

    def __call__(self):  # type: ignore[no-untyped-def]
        deps = self._deps

        @asynccontextmanager
        async def scope():  # type: ignore[no-untyped-def]
            class _Req:
                @staticmethod
                async def get(key: Any) -> Any:
                    return deps[key]

            yield _Req()

        return scope()


def _ctx(deps: dict[type, Any], **overrides: Any) -> ToolContext:
    kwargs: dict[str, Any] = {
        "telegram_id": 9,
        "bot": AsyncMock(),
        "container": _Container(deps),
        "surface": Surface.LAB_OPERATOR,
        "lab_send_id": 5,
        "chat_id": UZ_GROUP,
        "thread_id": 55,
    }
    kwargs.update(overrides)
    return ToolContext(**kwargs)


def _deps() -> dict[type, Any]:
    files = AsyncMock(spec=FilesRepository)
    files.by_id.return_value = SimpleNamespace(id=42, telegram_file_id="TG42")
    repo = AsyncMock(spec=LabRepository)
    repo.read_snapshot.return_value = build_initial_snapshot(
        LabProgram.SURROGATE, "X"
    )
    svc = AsyncMock(spec=LabIntakeService)
    svc.record.return_value = {"verdict": "accepted"}
    feed = AsyncMock(spec=RoomFeed)
    feed.twin_of.return_value = None
    return {
        FilesRepository: files,
        LabRepository: repo,
        LabIntakeService: svc,
        RoomFeed: feed,
        dict[int, LabConfig]: _registry(),
    }


async def test_both_hands_are_registered_for_the_lab_surface_only() -> None:
    by_name = {t.name: t for t in all_tools()}
    for name in ("place_file", "discard_file"):
        assert name in by_name, f"{name} is not registered"
        assert by_name[name].surfaces == frozenset({Surface.LAB_OPERATOR})


async def test_place_file_refuses_loudly_without_a_send() -> None:
    deps = _deps()
    out = await _run_place_file(
        {"file": 42, "slot": "анкета"}, _ctx(deps, lab_send_id=None)
    )
    assert out.get("is_error")


async def test_place_file_resolves_the_managers_words_and_records() -> None:
    deps = _deps()
    out = await _run_place_file({"file": 42, "slot": "анкета"}, _ctx(deps))
    assert not out.get("is_error")
    assert "placed: anketa" in out["content"][0]["text"]
    kwargs = deps[LabIntakeService].record.await_args.kwargs
    assert kwargs["send_id"] == 5
    inp = kwargs["inp"]
    assert inp.file_id == "TG42"
    assert [d.panel_item for d in inp.decisions] == ["anketa"]
    assert inp.form_date is None  # the manager's word overrides the date


async def test_place_file_relays_a_code_gate_refusal() -> None:
    deps = _deps()
    deps[LabIntakeService].record.return_value = {
        "verdict": "rejected_duplicate_foreign"
    }
    out = await _run_place_file({"file": 42, "slot": "анкета"}, _ctx(deps))
    assert not out.get("is_error")
    assert "rejected_duplicate_foreign" in out["content"][0]["text"]


async def test_place_file_refuses_unknown_slot_words_naming_the_panel() -> None:
    deps = _deps()
    out = await _run_place_file({"file": 42, "slot": "чепуха"}, _ctx(deps))
    assert out.get("is_error")
    assert "anketa" in out["content"][0]["text"]  # her panel is named back


async def test_discard_file_deletes_in_both_rooms_and_journals() -> None:
    deps = _deps()
    deps[RoomFeed].twin_of.return_value = SimpleNamespace(room_id=12, message_id=930)
    ctx = _ctx(deps)
    out = await _run_discard_file({"file": 42, "message_ids": [900, 901]}, ctx)
    assert not out.get("is_error")
    bot: Any = ctx.bot
    calls = bot.delete_messages.await_args_list
    assert {c.kwargs["chat_id"] for c in calls} == {UZ_GROUP, RU_GROUP}
    ru_call = next(c for c in calls if c.kwargs["chat_id"] == RU_GROUP)
    assert ru_call.kwargs["message_ids"] == [930, 930]
    deps[LabRepository].journal_file_discarded.assert_awaited_once_with(
        5, "TG42", created_by=9
    )


async def test_discard_file_refuses_loudly_without_the_seam() -> None:
    deps = _deps()
    out = await _run_discard_file(
        {"file": 42, "message_ids": [900]}, _ctx(deps, chat_id=None)
    )
    assert out.get("is_error")
