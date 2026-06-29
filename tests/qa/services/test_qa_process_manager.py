"""QA-side contract of the shared Claude engine (SDK boundary).

The engine internals are locked in tests/libs/llm/engine/test_claude_process_manager.py;
here only the QA-specific configuration mapping (Skill tool, uncapped turns) and
the StreamEvent value-object contract are asserted.
"""

from __future__ import annotations

from collections.abc import AsyncGenerator
from typing import Any
from unittest.mock import patch

import pytest
from claude_agent_sdk.types import ResultMessage

from libs.llm.engine.claude_process_manager import ClaudeProcessManager, StreamEvent


class TestStreamEvent:
    def test_frozen(self) -> None:
        ev = StreamEvent(kind="end", text="hello")
        with pytest.raises(AttributeError):
            ev.kind = "error"  # type: ignore[misc]

    def test_slots(self) -> None:
        ev = StreamEvent(kind="end", text="done")
        assert not hasattr(ev, "__dict__")


async def test_qa_configuration_maps_to_sdk_options() -> None:
    # The QA assistant's Skills flow (specs-index → topic skill → answer) needs
    # the Skill tool and no turn cap — the provider passes tools="Skill",
    # max_turns=None; the engine must map both onto ClaudeAgentOptions.
    captured: dict[str, Any] = {}

    async def fake(*, prompt: str, options: Any) -> AsyncGenerator[Any]:
        captured["options"] = options
        yield ResultMessage(
            subtype="success",
            duration_ms=1,
            duration_api_ms=1,
            is_error=False,
            num_turns=1,
            session_id="sid-1",
            result="ok",
        )

    mgr = ClaudeProcessManager(cwd="/tmp/qa", max_turns=None, tools="Skill")
    with patch("libs.llm.engine.claude_process_manager.query", fake):
        events = [ev async for ev in mgr.send(42, "q")]

    assert events[-1] == StreamEvent(kind="end", text="ok")
    assert captured["options"].tools == ["Skill"]
    assert captured["options"].max_turns is None
