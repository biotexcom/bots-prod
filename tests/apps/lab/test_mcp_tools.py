"""The lab hand — place_file (owner 2026-08-09; the discard hand was removed
the same day: nothing is ever deleted).

Unit-level: the container is a stub whose request scope hands back mocks; what
is proven is the seam discipline (no send → loud error), the word→slot
resolution and the record() routing."""

from __future__ import annotations

from contextlib import asynccontextmanager
from types import SimpleNamespace
from typing import Any
from unittest.mock import AsyncMock

import pytest

from apps.lab.mcp_tools import _run_place_file
from apps.lab.models.enums import LabProgram
from apps.lab.models.snapshot import build_initial_snapshot
from apps.lab.repositories.lab_repo import LabRepository
from apps.lab.services.lab_intake_service import LabIntakeService
from libs.files.repo import FilesRepository
from libs.llm.mcp.registry import ToolContext, all_tools
from libs.models.enums import Surface

pytestmark = [pytest.mark.asyncio]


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
    }
    kwargs.update(overrides)
    return ToolContext(**kwargs)


def _deps() -> dict[type, Any]:
    files = AsyncMock(spec=FilesRepository)
    files.by_id.return_value = SimpleNamespace(id=42, telegram_file_id="TG42")
    repo = AsyncMock(spec=LabRepository)
    repo.read_snapshot.return_value = build_initial_snapshot(LabProgram.SURROGATE, "X")
    svc = AsyncMock(spec=LabIntakeService)
    svc.record.return_value = {"verdict": "accepted"}
    return {
        FilesRepository: files,
        LabRepository: repo,
        LabIntakeService: svc,
    }


async def test_the_place_hand_is_registered_for_the_lab_surface_only() -> None:
    by_name = {t.name: t for t in all_tools()}
    assert "place_file" in by_name
    assert by_name["place_file"].surfaces == frozenset({Surface.LAB_OPERATOR})
    # Owner 2026-08-09: nothing is ever deleted — the discard hand is GONE.
    assert "discard_file" not in by_name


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


async def test_place_file_repaints_the_card_after_the_record() -> None:
    """Fix (owner 2026-08-10): the hand skipped the repaint/completeness halves
    of the intake path — the card lied 35/39 while the DB said 36/39."""
    deps = _deps()
    out = await _run_place_file({"file": 42, "slot": "анкета"}, _ctx(deps))
    assert "placed" in out["content"][0]["text"]
    svc = deps[LabIntakeService]
    svc.finish_manual_place.assert_awaited_once_with(5, operator_id=9)


async def test_place_file_does_not_repaint_after_a_refusal() -> None:
    deps = _deps()
    deps[LabIntakeService].record.return_value = {"verdict": "duplicate"}
    await _run_place_file({"file": 42, "slot": "анкета"}, _ctx(deps))
    deps[LabIntakeService].finish_manual_place.assert_not_awaited()
