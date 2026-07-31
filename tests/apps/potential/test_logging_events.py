"""Drift-locks for the producer flow: every flow emits both *_started AND
*_completed, and every event this phase added is documented (logging.md §13).

Scope note: the potential project's OTHER flows (track A/C/D, the archive, the
transfer) still owe their own enumeration — this file covers the surface
vision-speed owns. A flow that emits NO events at all is invisible to the
repo-wide pairing guard, which is exactly why a per-project enumeration exists.
"""

from __future__ import annotations

from pathlib import Path

import pytest

_TOOLS = Path("apps/potential/mcp_producer_tools.py")
_DIALOG = Path(
    "apps/potential/features/potential_pipeline/handlers/track_b/producer_dialog.py"
)
_PREFETCH = Path("libs/vision/prefetch.py")
_DOC = Path("docs/system/apps/potential/logging-events.md")


@pytest.mark.parametrize(
    "flow",
    [
        "producer_tool_send_to_lab",
        "producer_tool_link_by_passport",
        "producer_tool_set_switch_program",
        "producer_tool_reschedule_send",
        "producer_tool_close_send",
        "producer_tool_search_identity",
        "producer_tool_record_identity_answer",
    ],
)
def test_every_producer_tool_flow_has_start_and_complete(flow: str) -> None:
    src = _TOOLS.read_text(encoding="utf-8")
    assert f"{flow}_started" in src, flow
    assert f"{flow}_completed" in src, flow


def test_the_press_flow_has_start_and_complete() -> None:
    src = _DIALOG.read_text(encoding="utf-8")
    assert "producer_press_started" in src
    assert "producer_press_completed" in src


def test_the_prefetch_flow_has_start_and_complete() -> None:
    src = _PREFETCH.read_text(encoding="utf-8")
    assert "vision_prefetch_started" in src
    assert "vision_prefetch_completed" in src


@pytest.mark.parametrize(
    "event",
    [
        "vision_prefetch_started",
        "vision_prefetch_completed",
        "vision_prefetch_claim_hit",
        "vision_prefetch_claim_miss",
        "vision_prefetch_crashed",
        "claude_turn_limit",
        "claude_session_lost",
        "producer_link_expiry_unparsed",
        "read_file_perception_prompt",
    ],
)
def test_every_new_event_is_documented(event: str) -> None:
    assert event in _DOC.read_text(encoding="utf-8"), event
