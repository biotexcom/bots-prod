"""lab-one §4.21 — no identity candidate is dropped silently (case C39).

The live failure: `search_identity` returned four candidates, the brain spoke
about three, and the fourth vanished with no identity event and no word to the
manager. Nobody could see it. This guard reads what the turn DID — the search's
result and every covering call's arguments, both from PostToolUse — so the check
is a comparison, never a judgment about the reply's prose.
"""

from __future__ import annotations

import json
from typing import Any

import structlog.testing

from apps.potential.providers.normalizer import producer_identity_guard


def _search_result(*contact_ids: int) -> list[dict[str, str]]:
    """The CONTENT BLOCK LIST shape the CLI actually delivers for an MCP tool
    (proven by the lab-one T2 probe) — not the dict the tool returned."""
    rows = [{"contact_id": cid, "name": f"girl-{cid}"} for cid in contact_ids]
    return [{"type": "text", "text": json.dumps(rows, ensure_ascii=False)}]


async def _turn(
    *,
    found: list[dict[str, str]] | str | None,
    covering: list[tuple[str, dict[str, Any]]] = [],  # noqa: B006 — read-only
    retried: bool = False,
    session: str = "s1",
) -> dict[str, object]:
    guard = producer_identity_guard()
    if found is not None:
        await guard.on_tool_use(
            {
                "session_id": session,
                "tool_name": "search_identity",
                "tool_input": {},
                "tool_response": found,
            },
            None,
            {},
        )
    for name, args in covering:
        await guard.on_tool_use(
            {
                "session_id": session,
                "tool_name": name,
                "tool_input": args,
                "tool_response": [],
            },
            None,
            {},
        )
    return dict(
        await guard.on_stop(
            {
                "session_id": session,
                "last_assistant_message": "Готово.",
                "stop_hook_active": retried,
            },
            None,
            {},
        )
    )


async def test_a_dropped_candidate_blocks_once_and_names_it() -> None:
    out = await _turn(
        found=_search_result(11, 22),
        covering=[("link_by_passport", {"linked_contact_id": 11})],
    )
    assert out["decision"] == "block"
    assert "#22" in str(out["reason"])
    assert "2 candidates" in str(out["reason"])


async def test_every_candidate_covered_passes() -> None:
    out = await _turn(
        found=_search_result(11, 22),
        covering=[
            ("link_by_passport", {"linked_contact_id": 11}),
            ("record_identity_answer", {"other_contact_id": 22, "answer": "no"}),
        ],
    )
    assert out == {}


async def test_the_C39_shape_exactly_four_found_three_answered() -> None:
    """The live case, reproduced: candidate #4 vanishes."""
    out = await _turn(
        found=_search_result(1, 2, 3, 4),
        covering=[
            ("record_identity_answer", {"other_contact_id": i, "answer": "no"})
            for i in (1, 2, 3)
        ],
    )
    assert out["decision"] == "block"
    assert "#4" in str(out["reason"])


async def test_no_matches_never_blocks() -> None:
    """«no matches» is prose, not a payload — nothing was found, so nothing is
    owed."""
    out = await _turn(found="no matches")
    assert out == {}


async def test_a_turn_with_no_search_at_all_never_blocks() -> None:
    out = await _turn(found=None)
    assert out == {}


async def test_a_repeat_violation_passes_LOUDLY() -> None:
    with structlog.testing.capture_logs() as logs:
        out = await _turn(found=_search_result(11, 22), retried=True)
    assert out == {}
    assert any(
        e["event"] == "identity_candidate_dropped" and e["log_level"] == "error"
        for e in logs
    ), logs


async def test_an_unreadable_tool_response_goes_QUIET_not_loud() -> None:
    """A CLI that changes the payload shape must degrade to «found nothing»,
    never to a crashed turn or a false block."""
    out = await _turn(found=[{"type": "text", "text": "{not json"}])
    assert out == {}


def test_the_producer_manager_is_built_with_the_guard() -> None:
    guard = producer_identity_guard()
    hooks = guard.hooks()
    assert set(hooks) == {"PostToolUse", "Stop"}
