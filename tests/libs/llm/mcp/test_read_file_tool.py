import importlib
import json
from collections.abc import Callable
from typing import Any
from unittest.mock import AsyncMock, MagicMock

from libs.llm.engine.document_reader import DocumentFacts
from libs.llm.mcp.registry import ToolContext, all_tools, clear_registry
from libs.models.enums import Surface
from tests.libs.llm.mcp.conftest import tool_container_get


def test_read_file_registers_with_caller_surfaces() -> None:
    import libs.llm.mcp.tools.read_file as rf

    # Initial import may already have registered the tool (collection order);
    # clear THEN reload so the module's register_tool runs exactly once.
    clear_registry()
    importlib.reload(rf)
    tool = next(t for t in all_tools() if t.name == "read_file")
    assert tool.roles == frozenset()
    assert tool.surfaces == frozenset(
        {Surface.LAB_OPERATOR, Surface.DOCTOR_OPERATOR, Surface.MANAGER_ANALYSES}
    )
    clear_registry()


async def test_read_file_run_resolves_service_from_container(
    make_tool_context: Callable[..., ToolContext],
) -> None:
    import libs.llm.mcp.tools.read_file as rf

    # Initial import may already have registered the tool (collection order);
    # clear THEN reload so the module's register_tool runs exactly once.
    clear_registry()
    importlib.reload(rf)
    tool = next(t for t in all_tools() if t.name == "read_file")

    svc = AsyncMock()
    svc.read.return_value = DocumentFacts(
        doc_type="analysis_form", fields={"hemoglobin": "120"}, parse_ok=True, raw="{}"
    )
    ctx = make_tool_context(role=None, surface=Surface.LAB_OPERATOR, file_id="F1")
    assert isinstance(ctx.container, MagicMock)  # conftest builds a MagicMock container
    ctx.container.get = AsyncMock(return_value=svc)

    result = await tool.run({"prompt": "read this form"}, ctx)
    payload = json.loads(result["content"][0]["text"])
    assert payload["doc_type"] == "analysis_form"
    assert payload["fields"]["hemoglobin"] == "120"
    assert "is_error" not in result
    # The tool forwards the code-supplied file_id + surface to the service (D1).
    assert svc.read.call_args.kwargs["file_id"] == "F1"
    assert svc.read.call_args.kwargs["surface"] is Surface.LAB_OPERATOR
    clear_registry()


async def test_read_file_fires_reading_stage(
    make_tool_context: Callable[..., ToolContext],
) -> None:
    # The optional on_stage hook lets the conduit paint a 👀 ladder icon while the
    # vision read runs; a None hook (every non-lab caller) is a no-op.
    import dataclasses

    import libs.llm.mcp.tools.read_file as rf

    clear_registry()
    importlib.reload(rf)
    tool = next(t for t in all_tools() if t.name == "read_file")

    svc = AsyncMock()
    svc.read.return_value = DocumentFacts(
        doc_type="analysis_form", fields={}, parse_ok=True, raw="{}"
    )
    stages: list[str] = []
    base = make_tool_context(role=None, surface=Surface.LAB_OPERATOR, file_id="F1")
    ctx = dataclasses.replace(base, on_stage=stages.append)
    assert isinstance(ctx.container, MagicMock)  # conftest builds a MagicMock container
    ctx.container.get = AsyncMock(return_value=svc)

    await tool.run({"prompt": "read it"}, ctx)
    assert stages == ["reading"]
    clear_registry()


async def test_read_file_defaults_surface_to_document_reader_when_absent(
    make_tool_context: Callable[..., ToolContext],
) -> None:
    # read_file.py:48 falls back to Surface.DOCUMENT_READER when ctx.surface is
    # None (the branch changed in 1b: `ctx.surface or Surface.DOCUMENT_READER`).
    # A wrong member here would silently mistag the usage/log surface.
    import libs.llm.mcp.tools.read_file as rf

    clear_registry()
    importlib.reload(rf)
    tool = next(t for t in all_tools() if t.name == "read_file")

    svc = AsyncMock()
    svc.read.return_value = DocumentFacts(
        doc_type="analysis_form", fields={}, parse_ok=True, raw="{}"
    )
    ctx = make_tool_context(role=None, surface=None, file_id="F1")
    assert isinstance(ctx.container, MagicMock)
    ctx.container.get = AsyncMock(return_value=svc)

    await tool.run({"prompt": "read this form"}, ctx)
    assert svc.read.call_args.kwargs["surface"] is Surface.DOCUMENT_READER
    clear_registry()


async def test_passport_read_appends_date_checks(
    make_tool_context: Callable[..., ToolContext],
) -> None:
    # fix-1 #2: doc_type == "passport" → the tool result carries date_checks
    # (relative-date facts computed in CODE, not by the model).
    import libs.llm.mcp.tools.read_file as rf

    clear_registry()
    importlib.reload(rf)
    tool = next(t for t in all_tools() if t.name == "read_file")

    svc = AsyncMock()
    svc.read.return_value = DocumentFacts(
        doc_type="passport",
        fields={"Дата рождения": "12.03.1991"},
        parse_ok=True,
        raw="{}",
    )
    ctx = make_tool_context(role=None, surface=Surface.LAB_OPERATOR, file_id="F1")
    ctx.container.get = AsyncMock(return_value=svc)  # type: ignore[method-assign]

    result = await tool.run({"prompt": "read passport"}, ctx)
    payload = json.loads(result["content"][0]["text"])
    assert payload["date_checks"]["age"] == 35
    assert payload["date_checks"]["expired"] is None
    clear_registry()


async def test_non_passport_read_has_no_date_checks(
    make_tool_context: Callable[..., ToolContext],
) -> None:
    import libs.llm.mcp.tools.read_file as rf

    clear_registry()
    importlib.reload(rf)
    tool = next(t for t in all_tools() if t.name == "read_file")

    svc = AsyncMock()
    svc.read.return_value = DocumentFacts(
        doc_type="analysis_form", fields={"hemoglobin": "120"}, parse_ok=True, raw="{}"
    )
    ctx = make_tool_context(role=None, surface=Surface.LAB_OPERATOR, file_id="F1")
    ctx.container.get = AsyncMock(return_value=svc)  # type: ignore[method-assign]

    result = await tool.run({"prompt": "read this form"}, ctx)
    payload = json.loads(result["content"][0]["text"])
    assert "date_checks" not in payload
    clear_registry()


def test_read_file_registered_for_manager_analyses() -> None:
    # C1 pin (1c): the producer's passport reads go through read_file — the
    # surface gate must keep MANAGER_ANALYSES registered (shipped 1a/1b).
    import importlib

    import libs.llm.mcp.tools.read_file as rf

    # clear THEN reload (the sibling tests' pattern) — a bare reload is
    # collection-order-dependent: it crashes with "already registered" when
    # no earlier test on this worker cleared the registry.
    clear_registry()
    importlib.reload(rf)
    from libs.llm.mcp.registry import all_tools

    tool = next(t for t in all_tools() if t.name == "read_file")
    assert Surface.MANAGER_ANALYSES in tool.surfaces


# ---- fix-3 §4.1 (C32): the MRZ is validated at READ time ---------------------

_MISREAD = "AC19315751UZB9210273F2905244271092054009784"  # 43 chars — the C32 eye
_TRUE = "AC19315751UZB9210273F29052244271092054009784"  # 44 chars — ground truth


def _passport(mrz: str) -> DocumentFacts:
    return DocumentFacts(
        doc_type="passport",
        fields={"mrz": mrz, "surname": "SARTBAEVA"},
        parse_ok=True,
        raw="{}",
    )


async def _read(
    make_tool_context: Callable[..., ToolContext], svc: AsyncMock
) -> dict[str, Any]:
    import libs.llm.mcp.tools.read_file as rf

    clear_registry()
    importlib.reload(rf)
    tool = next(t for t in all_tools() if t.name == "read_file")
    ctx = make_tool_context(role=None, surface=Surface.MANAGER_ANALYSES, file_id="F1")
    assert isinstance(ctx.container, MagicMock)
    ctx.container.get = tool_container_get(service=svc)
    result = await tool.run({"prompt": "read the passport"}, ctx)
    clear_registry()
    return dict(json.loads(result["content"][0]["text"]))


async def test_a_green_mrz_reads_once(
    make_tool_context: Callable[..., ToolContext],
) -> None:
    svc = AsyncMock()
    svc.read.return_value = _passport(_TRUE)

    payload = await _read(make_tool_context, svc)

    assert payload["mrz_checks"] == {
        "present": True,
        "shape_ok": True,
        "doc_number_ok": True,
        "dob_ok": True,
        "expiry_ok": True,
        "composite_ok": True,
        "all_ok": True,
    }
    assert svc.read.await_count == 1


async def test_a_failing_mrz_triggers_exactly_one_re_read(
    make_tool_context: Callable[..., ToolContext],
) -> None:
    # C32: the first read is one character short — the arithmetic says so, and
    # the tool asks the eye to look again ONCE. The re-read wins.
    svc = AsyncMock()
    svc.read.side_effect = [_passport(_MISREAD), _passport(_TRUE)]

    payload = await _read(make_tool_context, svc)

    assert svc.read.await_count == 2
    assert payload["fields"]["mrz"] == _TRUE
    assert payload["mrz_checks"]["all_ok"] is True
    # the retry prompt NAMES what failed, so the eye knows where to look
    assert "44" in svc.read.await_args.kwargs["prompt"]


async def test_a_repeated_misread_ships_the_first_read_with_red_checks(
    make_tool_context: Callable[..., ToolContext],
) -> None:
    # A systematic misread does not cure itself (C32) — cap at one retry and
    # hand the brain an HONEST failed validation instead of a silent guess.
    # Post-work (test-analyzer gap 7): the two failed reads DIFFER, so this
    # test can tell «kept the first» from «silently adopted the second».
    second_misread = _MISREAD[:-1] + "0"
    svc = AsyncMock()
    svc.read.side_effect = [_passport(_MISREAD), _passport(second_misread)]

    payload = await _read(make_tool_context, svc)

    assert svc.read.await_count == 2
    assert payload["mrz_checks"]["shape_ok"] is False
    assert payload["mrz_checks"]["all_ok"] is False
    assert payload["fields"]["mrz"] == _MISREAD  # the FIRST read is what ships


async def test_a_passport_without_an_mrz_is_a_fact_not_a_failure(
    make_tool_context: Callable[..., ToolContext],
) -> None:
    svc = AsyncMock()
    svc.read.return_value = DocumentFacts(
        doc_type="passport", fields={"surname": "SARTBAEVA"}, parse_ok=True, raw="{}"
    )

    payload = await _read(make_tool_context, svc)

    assert payload["mrz_checks"] == {"present": False}
    assert svc.read.await_count == 1  # nothing to re-read


class _ReqScope:
    """ctx.container() → async-CM request scope resolving FilesRepository."""

    def __init__(self, record: Any) -> None:
        self._record = record

    def __call__(self) -> "_ReqScope":
        return self

    async def __aenter__(self) -> "_ReqScope":
        return self

    async def __aexit__(self, *_a: object) -> bool:
        return False

    async def get(self, _t: type) -> Any:
        files = AsyncMock()
        files.by_id.return_value = self._record
        return files


async def test_read_file_reads_a_stored_file_by_marker_number(
    make_tool_context: Callable[..., ToolContext],
) -> None:
    # Live gap 2026-08-11 (`read_file_no_file_id`): a hint arrives on a
    # TEXT-only turn — the `file` marker number is how the hand addresses the
    # stored file, exactly as place_file already does.
    import types as _types

    import libs.llm.mcp.tools.read_file as rf

    clear_registry()
    importlib.reload(rf)
    tool = next(t for t in all_tools() if t.name == "read_file")
    assert "file" in tool.input_schema["properties"]

    svc = AsyncMock()
    svc.read.return_value = DocumentFacts(
        doc_type="analysis_form", fields={}, parse_ok=True, raw="{}"
    )
    ctx = make_tool_context(
        role=None, surface=Surface.LAB_OPERATOR, file_id=None, contact_id=21
    )
    record = _types.SimpleNamespace(id=153, telegram_file_id="TG153", contact_id=21)
    container = MagicMock()
    container.return_value = _ReqScope(record)  # ctx.container() → request scope
    container.get = AsyncMock(return_value=svc)
    object.__setattr__(ctx, "container", container)

    result = await tool.run({"prompt": "re-read: cytology", "file": 153}, ctx)
    assert "is_error" not in result
    assert svc.read.call_args.kwargs["file_id"] == "TG153"
    clear_registry()


async def test_read_file_refuses_a_foreign_girls_marker_number(
    make_tool_context: Callable[..., ToolContext],
) -> None:
    """IDOR belt: another girl's file number answers exactly like a missing
    file — no cross-topic reads, no enumeration oracle."""
    import types as _types

    import libs.llm.mcp.tools.read_file as rf

    clear_registry()
    importlib.reload(rf)
    tool = next(t for t in all_tools() if t.name == "read_file")

    ctx = make_tool_context(
        role=None, surface=Surface.LAB_OPERATOR, file_id=None, contact_id=21
    )
    foreign = _types.SimpleNamespace(id=154, telegram_file_id="TG154", contact_id=99)
    container = MagicMock()
    container.return_value = _ReqScope(foreign)
    object.__setattr__(ctx, "container", container)

    result = await tool.run({"prompt": "re-read", "file": 154}, ctx)
    assert result.get("is_error")
    assert "no stored file" in result["content"][0]["text"]
    clear_registry()


async def test_read_file_refuses_an_unknown_marker_number(
    make_tool_context: Callable[..., ToolContext],
) -> None:
    import libs.llm.mcp.tools.read_file as rf

    clear_registry()
    importlib.reload(rf)
    tool = next(t for t in all_tools() if t.name == "read_file")

    ctx = make_tool_context(role=None, surface=Surface.LAB_OPERATOR, file_id=None)
    scope = _ReqScope(None)
    container = MagicMock()
    container.return_value = scope
    object.__setattr__(ctx, "container", container)

    result = await tool.run({"prompt": "re-read", "file": 999}, ctx)
    assert result.get("is_error")
    assert "999" in result["content"][0]["text"]
    clear_registry()
