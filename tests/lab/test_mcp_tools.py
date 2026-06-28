import importlib
from unittest.mock import AsyncMock

import pytest

from libs.mcp.registry import ToolContext, all_tools, clear_registry
from libs.models.enums import ManagerRole, Surface


def test_record_schema_requires_is_ultrasound() -> None:
    import lab.mcp_tools

    importlib.reload(lab.mcp_tools)
    assert "is_ultrasound" in lab.mcp_tools._RECORD_SCHEMA["required"]


@pytest.mark.asyncio
async def test_record_analysis_calls_service_and_returns_verdict() -> None:
    clear_registry()
    import lab.mcp_tools

    importlib.reload(lab.mcp_tools)
    tool = next(t for t in all_tools() if t.name == "record_analysis")
    assert tool.surfaces == frozenset({Surface.LAB_OPERATOR})

    svc = AsyncMock()
    svc.record.return_value = {"verdict": "accepted", "filled": 1, "total": 11}
    container = AsyncMock()
    container.get.return_value = svc
    ctx = ToolContext(
        telegram_id=5,
        role=ManagerRole.LABORATORY,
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
    import lab.mcp_tools

    importlib.reload(lab.mcp_tools)
    tool = next(t for t in all_tools() if t.name == "mark_collected")
    assert tool.surfaces == frozenset({Surface.LAB_OPERATOR})

    svc = AsyncMock()
    svc.mark_collected.return_value = {"ok": True}
    container = AsyncMock()
    container.get.return_value = svc
    ctx = ToolContext(
        telegram_id=9,
        role=ManagerRole.LABORATORY,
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
    import lab.mcp_tools

    importlib.reload(lab.mcp_tools)
    tool = next(t for t in all_tools() if t.name == "record_analysis")

    captured: dict[str, object] = {}

    async def fake_record(
        *, send_id: int, inp: object, operator_id: int
    ) -> dict[str, object]:
        captured["is_ultrasound"] = inp.is_ultrasound  # type: ignore[attr-defined]
        return {"verdict": "not_an_ultrasound", "filled": 0, "total": 5}

    svc = AsyncMock()
    svc.record.side_effect = fake_record
    container = AsyncMock()
    container.get.return_value = svc
    ctx = ToolContext(
        telegram_id=5,
        role=ManagerRole.LABORATORY,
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
