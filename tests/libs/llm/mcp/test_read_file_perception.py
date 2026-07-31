"""vision-speed §4.2: on the MANAGER surface the eye's contract is fixed by
CODE — a per-type PERCEPTION prompt, not whatever the brain felt like asking.
Lab and doctor keep the caller's prompt byte-identically.

Lives beside `test_read_file_tool.py` on purpose: one tool, one test home.
"""

from __future__ import annotations

import importlib
import json
from collections.abc import Callable
from typing import TYPE_CHECKING
from unittest.mock import AsyncMock

from libs.llm.engine.document_reader import DocumentFacts
from libs.llm.mcp.registry import all_tools, clear_registry
from libs.models.enums import Surface
from libs.vision.prefetch import VisionPrefetchService
from libs.vision.prompt import PERCEPTION_PROMPT_IMAGE, PERCEPTION_PROMPT_VIDEO
from tests.libs.llm.mcp.conftest import tool_container_get

if TYPE_CHECKING:
    from libs.llm.mcp.registry import AssistantTool, ToolContext


def _read_file_tool() -> AssistantTool:
    import libs.llm.mcp.tools.read_file as rf

    clear_registry()
    importlib.reload(rf)
    return next(t for t in all_tools() if t.name == "read_file")


def _service(doc_type: str = "passport") -> AsyncMock:
    svc = AsyncMock()
    svc.read.return_value = DocumentFacts(doc_type=doc_type, parse_ok=True, raw="{}")
    return svc


async def test_manager_surface_reads_with_the_perception_prompt(
    make_tool_context: Callable[..., ToolContext],
) -> None:
    tool = _read_file_tool()
    service = _service()
    ctx = make_tool_context(
        role=None, surface=Surface.MANAGER_ANALYSES, file_id="F1", file_kind="photo"
    )
    ctx.container.get = tool_container_get(service=service)  # type: ignore[method-assign]

    await tool.run({"prompt": "read her passport"}, ctx)

    assert service.read.await_args.kwargs["prompt"] is PERCEPTION_PROMPT_IMAGE
    clear_registry()


async def test_lab_surface_keeps_the_caller_prompt(
    make_tool_context: Callable[..., ToolContext],
) -> None:
    tool = _read_file_tool()
    service = _service("analysis_form")
    ctx = make_tool_context(
        role=None, surface=Surface.LAB_OPERATOR, file_id="F1", file_kind="document"
    )
    ctx.container.get = tool_container_get(service=service)  # type: ignore[method-assign]

    await tool.run({"prompt": "read the form"}, ctx)

    assert service.read.await_args.kwargs["prompt"] == "read the form"
    clear_registry()


async def test_a_video_on_the_manager_surface_gets_the_video_prompt(
    make_tool_context: Callable[..., ToolContext],
) -> None:
    tool = _read_file_tool()
    service = _service("other")
    ctx = make_tool_context(
        role=None, surface=Surface.MANAGER_ANALYSES, file_id="F1", file_kind="video"
    )
    ctx.container.get = tool_container_get(service=service)  # type: ignore[method-assign]

    await tool.run({"prompt": "what is on it"}, ctx)

    assert service.read.await_args.kwargs["prompt"] is PERCEPTION_PROMPT_VIDEO
    clear_registry()


async def test_the_manager_read_claims_the_prefetch_instead_of_reading(
    make_tool_context: Callable[..., ToolContext],
) -> None:
    # vision-speed §4.6: the read was started at CAPTURE time — the tool awaits
    # a task already in flight rather than starting a second one.
    tool = _read_file_tool()
    service = _service()
    prefetcher = AsyncMock(spec=VisionPrefetchService)
    prefetcher.claim.return_value = DocumentFacts(doc_type="passport", parse_ok=True)
    ctx = make_tool_context(
        role=None, surface=Surface.MANAGER_ANALYSES, file_id="tg-1", file_kind="photo"
    )
    ctx.container.get = tool_container_get(  # type: ignore[method-assign]
        service=service, prefetcher=prefetcher
    )

    out = await tool.run({"prompt": "read it"}, ctx)

    prefetcher.claim.assert_awaited_once_with("tg-1")
    service.read.assert_not_awaited()
    assert json.loads(out["content"][0]["text"])["doc_type"] == "passport"
    clear_registry()


async def test_a_prefetch_miss_falls_back_to_a_live_read(
    make_tool_context: Callable[..., ToolContext],
) -> None:
    tool = _read_file_tool()
    service = _service()
    prefetcher = AsyncMock(spec=VisionPrefetchService)
    prefetcher.claim.return_value = None
    ctx = make_tool_context(
        role=None, surface=Surface.MANAGER_ANALYSES, file_id="tg-1", file_kind="photo"
    )
    ctx.container.get = tool_container_get(  # type: ignore[method-assign]
        service=service, prefetcher=prefetcher
    )

    await tool.run({"prompt": "read it"}, ctx)

    service.read.assert_awaited_once()
    clear_registry()


async def test_the_lab_surface_never_touches_the_prefetch(
    make_tool_context: Callable[..., ToolContext],
) -> None:
    # The registry belongs to the manager dialog; a lab read must not claim a
    # manager's file nor pay a lookup for one.
    tool = _read_file_tool()
    service = _service("analysis_form")
    prefetcher = AsyncMock(spec=VisionPrefetchService)
    ctx = make_tool_context(
        role=None, surface=Surface.LAB_OPERATOR, file_id="tg-1", file_kind="document"
    )
    ctx.container.get = tool_container_get(  # type: ignore[method-assign]
        service=service, prefetcher=prefetcher
    )

    await tool.run({"prompt": "read the form"}, ctx)

    prefetcher.claim.assert_not_awaited()
    service.read.assert_awaited_once()
    clear_registry()
