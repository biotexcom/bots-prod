from __future__ import annotations

import importlib
from unittest.mock import AsyncMock, MagicMock

import pytest

from libs.llm.mcp.registry import ToolContext, all_tools, clear_registry
from libs.models.enums import ManagerRole


def test_report_tool_registered_for_all_roles() -> None:
    clear_registry()
    import apps.potential.mcp_tools

    importlib.reload(apps.potential.mcp_tools)  # re-run register_tool
    names = {t.name for t in all_tools()}
    assert "report_potential" in names
    tool = next(t for t in all_tools() if t.name == "report_potential")
    assert ManagerRole.OWNER in tool.roles
    assert ManagerRole.TRAINEE in tool.roles  # report identical for all roles
    assert ManagerRole.MANAGER in tool.roles


@pytest.mark.asyncio
async def test_tool_run_surfaces_build_failure_as_is_error() -> None:
    # A build failure inside the tool must NOT vanish into the MCP layer: _run
    # returns is_error so Claude apologizes instead of hallucinating a result.
    from apps.potential.errors import ReportBuildError
    from apps.potential.mcp_tools import _run

    svc = AsyncMock()
    svc.build_file.side_effect = ReportBuildError("boom")
    container = MagicMock()
    container.get = AsyncMock(return_value=svc)
    ctx = ToolContext(
        telegram_id=7, role=ManagerRole.OWNER, bot=AsyncMock(), container=container
    )
    out = await _run({"start": "2026-06-01", "end": "2026-06-15", "mode": "file"}, ctx)
    assert out["is_error"] is True


def test_counts_tool_registered_for_all_roles() -> None:
    clear_registry()
    import apps.potential.mcp_tools

    importlib.reload(apps.potential.mcp_tools)
    tool = next((t for t in all_tools() if t.name == "potential_counts"), None)
    assert tool is not None
    # Domain-scoped name + first words bind it to Потенциальные.
    # (MCP2 will add a separate obzvon_counts tool.)
    assert tool.description.startswith("Потенциальные")
    assert ManagerRole.OWNER in tool.roles and ManagerRole.MANAGER in tool.roles


@pytest.mark.asyncio
async def test_counts_tool_surfaces_build_failure_as_is_error() -> None:
    from apps.potential.errors import ReportBuildError
    from apps.potential.mcp_tools import _run_counts

    svc = AsyncMock()
    svc.compact_counts.side_effect = ReportBuildError("boom")
    container = MagicMock()
    container.get = AsyncMock(return_value=svc)
    ctx = ToolContext(
        telegram_id=7, role=ManagerRole.OWNER, bot=AsyncMock(), container=container
    )
    out = await _run_counts({"start": "2026-06-01", "end": "2026-06-15"}, ctx)
    assert out["is_error"] is True


@pytest.mark.asyncio
async def test_counts_tool_returns_json_payload() -> None:
    import json

    from apps.potential.mcp_tools import _run_counts
    from apps.potential.services.pipeline_report_service import ManagerCounts

    svc = AsyncMock()
    svc.compact_counts.return_value = {
        "Aynura": ManagerCounts(now={"🧪": 1}, period={"Зашло": 1})
    }
    container = MagicMock()
    container.get = AsyncMock(return_value=svc)
    ctx = ToolContext(
        telegram_id=7, role=ManagerRole.OWNER, bot=AsyncMock(), container=container
    )
    out = await _run_counts({"start": "2026-06-01", "end": "2026-06-15"}, ctx)
    assert "is_error" not in out
    payload = json.loads(out["content"][0]["text"])
    assert payload["Aynura"]["now"] == {"🧪": 1}
