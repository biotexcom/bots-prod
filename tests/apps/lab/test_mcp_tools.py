import importlib
from unittest.mock import AsyncMock

import pytest

from libs.llm.mcp.registry import ToolContext, all_tools, clear_registry
from libs.models.enums import Surface


def test_record_schema_requires_is_ultrasound() -> None:
    import apps.lab.mcp_tools

    importlib.reload(apps.lab.mcp_tools)
    assert "is_ultrasound" in apps.lab.mcp_tools._RECORD_SCHEMA["required"]


def test_record_schema_required_list_unchanged() -> None:
    # fix-1 #13: `unreadable` is OPTIONAL — old queued rows re-run against the
    # SAME required contract (backward-read-safe).
    import apps.lab.mcp_tools

    importlib.reload(apps.lab.mcp_tools)
    schema = apps.lab.mcp_tools._RECORD_SCHEMA
    assert schema["required"] == [
        "send_id",
        "file_id",
        "name_match",
        "is_form",
        "in_panel",
        "is_ultrasound",
        "seen_description",
        "slots",
    ]
    assert schema["properties"]["unreadable"]["type"] == "boolean"


@pytest.mark.asyncio
async def test_record_analysis_fires_crosscheck_stage() -> None:
    # record_analysis reports a 🧾 crosscheck stage before the write — the intake
    # orchestrator paints the ladder from it.
    import dataclasses

    clear_registry()
    import apps.lab.mcp_tools

    importlib.reload(apps.lab.mcp_tools)
    tool = next(t for t in all_tools() if t.name == "record_analysis")

    svc = AsyncMock()
    svc.record.return_value = {"verdict": "accepted", "filled": 1, "total": 11}
    container = AsyncMock()
    container.get.return_value = svc
    stages: list[str] = []
    ctx = dataclasses.replace(
        ToolContext(
            telegram_id=5,
            role=None,
            bot=AsyncMock(),
            container=container,
            surface=Surface.LAB_OPERATOR,
        ),
        on_stage=stages.append,
    )
    await tool.run(
        {
            "send_id": 1,
            "file_id": "f1",
            "name_match": True,
            "is_form": True,
            "in_panel": True,
            "is_ultrasound": False,
            "seen_description": "AMH",
            "slots": [{"panel_item": "amh", "analysis_name": "AMH", "parameters": []}],
        },
        ctx,
    )
    assert stages == ["crosscheck"]


@pytest.mark.asyncio
async def test_record_analysis_calls_service_and_returns_verdict() -> None:
    clear_registry()
    import apps.lab.mcp_tools

    importlib.reload(apps.lab.mcp_tools)
    tool = next(t for t in all_tools() if t.name == "record_analysis")
    assert tool.surfaces == frozenset({Surface.LAB_OPERATOR})

    svc = AsyncMock()
    svc.record.return_value = {"verdict": "accepted", "filled": 1, "total": 11}
    container = AsyncMock()
    container.get.return_value = svc
    ctx = ToolContext(
        telegram_id=5,
        role=None,
        bot=AsyncMock(),
        container=container,
        surface=Surface.LAB_OPERATOR,
    )

    out = await tool.run(
        {
            "send_id": 1,
            "file_id": "f1",
            "name_match": True,
            "is_form": True,
            "in_panel": True,
            "is_ultrasound": False,
            "form_date": "2026-06-20",
            "seen_description": "AMH",
            "slots": [{"panel_item": "amh", "analysis_name": "AMH", "parameters": []}],
        },
        ctx,
    )
    svc.record.assert_awaited_once()
    assert "accepted" in out["content"][0]["text"]


@pytest.mark.asyncio
async def test_mark_collected_calls_service() -> None:
    clear_registry()
    import apps.lab.mcp_tools

    importlib.reload(apps.lab.mcp_tools)
    tool = next(t for t in all_tools() if t.name == "mark_collected")
    assert tool.surfaces == frozenset({Surface.LAB_OPERATOR})

    svc = AsyncMock()
    svc.mark_collected.return_value = {"ok": True}
    container = AsyncMock()
    container.get.return_value = svc
    ctx = ToolContext(
        telegram_id=9,
        role=None,
        bot=AsyncMock(),
        container=container,
        surface=Surface.LAB_OPERATOR,
    )

    out = await tool.run({"send_id": 1}, ctx)
    svc.mark_collected.assert_awaited_once()
    assert "content" in out


@pytest.mark.asyncio
async def test_record_analysis_threads_is_ultrasound() -> None:
    clear_registry()
    import apps.lab.mcp_tools

    importlib.reload(apps.lab.mcp_tools)
    tool = next(t for t in all_tools() if t.name == "record_analysis")

    captured: dict[str, object] = {}

    async def fake_record(
        *,
        send_id: int,
        inp: object,
        operator_id: int,
        file_kind: str | None,
        dialog_id: int | None = None,  # ф2 two-way link
    ) -> dict[str, object]:
        captured["is_ultrasound"] = inp.is_ultrasound  # type: ignore[attr-defined]
        return {"verdict": "not_an_ultrasound", "filled": 0, "total": 5}

    svc = AsyncMock()
    svc.record.side_effect = fake_record
    container = AsyncMock()
    container.get.return_value = svc
    ctx = ToolContext(
        telegram_id=5,
        role=None,
        bot=AsyncMock(),
        container=container,
        surface=Surface.LAB_OPERATOR,
    )

    await tool.run(
        {
            "send_id": 1,
            "file_id": "v1",
            "name_match": True,
            "is_form": True,
            "in_panel": True,
            "is_ultrasound": False,
            "seen_description": "selfi",
            "slots": [],
        },
        ctx,
    )
    assert captured["is_ultrasound"] is False


@pytest.mark.asyncio
async def test_record_analysis_omitted_is_ultrasound_parsed_as_none() -> None:
    # Defensive parse guard: if the model omits is_ultrasound entirely, the tool
    # must thread None into the service (so the video gate can reject it), never
    # raise KeyError on the missing key.
    clear_registry()
    import apps.lab.mcp_tools

    importlib.reload(apps.lab.mcp_tools)
    tool = next(t for t in all_tools() if t.name == "record_analysis")

    captured: dict[str, object] = {}

    async def fake_record(
        *,
        send_id: int,
        inp: object,
        operator_id: int,
        file_kind: str | None,
        dialog_id: int | None = None,  # ф2 two-way link
    ) -> dict[str, object]:
        captured["is_ultrasound"] = inp.is_ultrasound  # type: ignore[attr-defined]
        return {"verdict": "not_an_ultrasound", "filled": 0, "total": 5}

    svc = AsyncMock()
    svc.record.side_effect = fake_record
    container = AsyncMock()
    container.get.return_value = svc
    ctx = ToolContext(
        telegram_id=5,
        role=None,
        bot=AsyncMock(),
        container=container,
        surface=Surface.LAB_OPERATOR,
        file_kind="video",
    )

    await tool.run(
        {
            "send_id": 1,
            "file_id": "v1",
            "name_match": True,
            "is_form": False,
            "in_panel": True,
            "seen_description": "uzi",
            "slots": [],
        },
        ctx,
    )
    assert captured["is_ultrasound"] is None


@pytest.mark.asyncio
@pytest.mark.parametrize("kind", ["video", "photo", None])
async def test_record_analysis_threads_file_kind_from_ctx(kind: str | None) -> None:
    # The CODE-supplied ctx.file_kind (not a hardcoded value) must reach record():
    # parametrizing over distinct kinds pins the passthrough — a regression to a
    # literal "video" would fail the "photo"/None cases.
    clear_registry()
    import apps.lab.mcp_tools

    importlib.reload(apps.lab.mcp_tools)
    tool = next(t for t in all_tools() if t.name == "record_analysis")

    captured: dict[str, object] = {}

    async def fake_record(
        *,
        send_id: int,
        inp: object,
        operator_id: int,
        file_kind: str | None,
        dialog_id: int | None = None,  # ф2 two-way link
    ) -> dict[str, object]:
        captured["file_kind"] = file_kind
        return {"verdict": "accepted", "filled": 1, "total": 5}

    svc = AsyncMock()
    svc.record.side_effect = fake_record
    container = AsyncMock()
    container.get.return_value = svc
    ctx = ToolContext(
        telegram_id=5,
        role=None,
        bot=AsyncMock(),
        container=container,
        surface=Surface.LAB_OPERATOR,
        file_kind=kind,
    )

    await tool.run(
        {
            "send_id": 1,
            "file_id": "v1",
            "name_match": True,
            "is_form": False,
            "in_panel": True,
            "is_ultrasound": True,
            "seen_description": "uzi",
            "slots": [{"panel_item": "us_breast", "analysis_name": "US"}],
        },
        ctx,
    )
    assert captured["file_kind"] == kind
