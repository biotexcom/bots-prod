"""ClaimGuard — the claimed-action seatbelt for brain surfaces.

A brain turn that CLAIMS a silent action in its final text (e.g.
`[[SILENT: proposal posted]]`) without the matching tool call in the same
turn is blocked ONCE with a retry reason (the brain finishes the turn with
its context hot); a repeat violation is let through LOUDLY — `logger.error`
so the error topic pages the developer instead of a silent drop.
"""

from __future__ import annotations

from typing import Any

import structlog

from libs.llm.hooks.claim_guard import ClaimGuard, ExcuseClaim, ToolClaim

_RETRY_REASON = (
    "You claimed a posted proposal but made no propose_relay call — call it now."
)

RELAY_CLAIM = ToolClaim(
    claim_substring="[[SILENT: proposal posted",
    required_tools=frozenset({"propose_relay"}),
    retry_reason=_RETRY_REASON,
    alert_event="doctor_claim_without_tool_call",
)

_CTX: dict[str, Any] = {"signal": None}


def make_guard() -> ClaimGuard:
    return ClaimGuard((RELAY_CLAIM,), surface="doctor")


def stop_input(
    text: str | None,
    *,
    session: str = "s1",
    active: bool = False,
) -> dict[str, Any]:
    data: dict[str, Any] = {
        "session_id": session,
        "transcript_path": "/tmp/transcript.jsonl",
        "cwd": "/",
        "hook_event_name": "Stop",
        "stop_hook_active": active,
    }
    if text is not None:
        data["last_assistant_message"] = text
    return data


def tool_input(name: str, *, session: str = "s1") -> dict[str, Any]:
    return {
        "session_id": session,
        "transcript_path": "/tmp/transcript.jsonl",
        "cwd": "/",
        "hook_event_name": "PostToolUse",
        "tool_name": name,
        "tool_input": {},
        "tool_response": None,
        "tool_use_id": "tu1",
    }


async def test_claim_without_call_blocks_with_reason() -> None:
    guard = make_guard()
    out = await guard.on_stop(stop_input("[[SILENT: proposal posted]]."), None, _CTX)
    assert out == {"decision": "block", "reason": _RETRY_REASON}


async def test_claim_with_namespaced_call_allows() -> None:
    guard = make_guard()
    await guard.on_tool_use(tool_input("mcp__assistant__propose_relay"), "tu1", _CTX)
    out = await guard.on_stop(stop_input("[[SILENT: proposal posted]]."), None, _CTX)
    assert out == {}


async def test_claim_with_exact_name_call_allows() -> None:
    guard = make_guard()
    await guard.on_tool_use(tool_input("propose_relay"), "tu1", _CTX)
    out = await guard.on_stop(stop_input("[[SILENT: proposal posted]]."), None, _CTX)
    assert out == {}


async def test_unrelated_tool_call_does_not_satisfy() -> None:
    guard = make_guard()
    await guard.on_tool_use(tool_input("mcp__assistant__read_case_file"), "tu1", _CTX)
    out = await guard.on_stop(stop_input("[[SILENT: proposal posted]]."), None, _CTX)
    assert out == {"decision": "block", "reason": _RETRY_REASON}


async def test_repeat_violation_alerts_and_allows() -> None:
    guard = make_guard()
    with structlog.testing.capture_logs() as logs:
        out = await guard.on_stop(
            stop_input("[[SILENT: proposal posted]].", active=True), None, _CTX
        )
    assert out == {}
    errors = [e for e in logs if e["event"] == "doctor_claim_without_tool_call"]
    assert len(errors) == 1
    assert errors[0]["log_level"] == "error"


async def test_no_claim_allows() -> None:
    guard = make_guard()
    out = await guard.on_stop(
        stop_input("[[SILENT: room chatter — nothing to relay]]"), None, _CTX
    )
    assert out == {}


async def test_missing_final_text_allows_but_pages_at_error() -> None:
    # The guard's own kill-switch: without the CLI field EVERY belt on the
    # surface is dark, so this must reach the error topic (ERROR, not a
    # WARNING nobody sees — fix-6 Post-work, silent-failure review).
    guard = make_guard()
    with structlog.testing.capture_logs() as logs:
        out = await guard.on_stop(stop_input(None), None, _CTX)
    assert out == {}
    pages = [e for e in logs if e["event"] == "claim_guard_no_final_text"]
    assert len(pages) == 1
    assert pages[0]["log_level"] == "error"


async def test_sessions_are_isolated() -> None:
    guard = make_guard()
    await guard.on_tool_use(
        tool_input("mcp__assistant__propose_relay", session="other"), "tu1", _CTX
    )
    out = await guard.on_stop(
        stop_input("[[SILENT: proposal posted]].", session="s1"), None, _CTX
    )
    assert out == {"decision": "block", "reason": _RETRY_REASON}


async def test_state_clears_after_allowed_stop() -> None:
    guard = make_guard()
    await guard.on_tool_use(tool_input("mcp__assistant__propose_relay"), "tu1", _CTX)
    first = await guard.on_stop(stop_input("[[SILENT: proposal posted]]."), None, _CTX)
    assert first == {}
    second = await guard.on_stop(stop_input("[[SILENT: proposal posted]]."), None, _CTX)
    assert second == {"decision": "block", "reason": _RETRY_REASON}


async def test_retry_call_after_block_satisfies_without_alert() -> None:
    guard = make_guard()
    blocked = await guard.on_stop(
        stop_input("[[SILENT: proposal posted]]."), None, _CTX
    )
    assert blocked == {"decision": "block", "reason": _RETRY_REASON}
    await guard.on_tool_use(tool_input("mcp__assistant__propose_relay"), "tu1", _CTX)
    with structlog.testing.capture_logs() as logs:
        out = await guard.on_stop(
            stop_input("[[SILENT: proposal posted]].", active=True), None, _CTX
        )
    assert out == {}
    assert not [e for e in logs if e["event"] == "doctor_claim_without_tool_call"]


async def test_hooks_mapping_shape() -> None:
    guard = make_guard()
    hooks = guard.hooks()
    assert set(hooks) == {"PostToolUse", "Stop"}
    assert hooks["PostToolUse"][0].hooks == [guard.on_tool_use]
    assert hooks["Stop"][0].hooks == [guard.on_stop]


# ---- fix-1 T15: narration + zero-attempt excuse triggers (F2-13, F2-22) -------


def _narration_guard() -> ClaimGuard:
    return ClaimGuard(
        (
            ToolClaim(
                claim_substring="[calling propose_relay",
                required_tools=frozenset({"propose_relay"}),
                retry_reason="call it for real",
                alert_event="test_narrated",
            ),
        ),
        surface="test",
        excuse_claims=(
            ExcuseClaim(
                substrings=("инструмент", "недоступен"),
                retry_reason="never diagnose infra",
                alert_event="test_excuse",
            ),
        ),
    )


async def test_narration_without_call_blocks_once() -> None:
    guard = _narration_guard()
    out = await guard.on_stop(
        {
            "session_id": "s",
            "last_assistant_message": "[calling propose_relay with the text…] готово",
        },
        None,
        _CTX,
    )
    assert out == {"decision": "block", "reason": "call it for real"}


async def test_narration_with_a_real_call_passes() -> None:
    guard = _narration_guard()
    await guard.on_tool_use(
        {"tool_name": "mcp__assistant__propose_relay", "session_id": "s"}, None, _CTX
    )
    out = await guard.on_stop(
        {"session_id": "s", "last_assistant_message": "[calling propose_relay…]"},
        None,
        _CTX,
    )
    assert out == {}


async def test_excuse_with_zero_attempts_blocks_once() -> None:
    """F2-22 live verbatim: «⚠️ Инструмент отправки сообщения менеджеру
    временно недоступен — попробуйте ещё раз чуть позже» — zero tool events."""
    guard = _narration_guard()
    out = await guard.on_stop(
        {
            "session_id": "s",
            "last_assistant_message": (
                "⚠️ Инструмент отправки сообщения менеджеру временно недоступен"
            ),
        },
        None,
        _CTX,
    )
    assert out == {"decision": "block", "reason": "never diagnose infra"}


async def test_excuse_after_any_tool_attempt_passes() -> None:
    guard = _narration_guard()
    await guard.on_tool_use(
        {"tool_name": "read_case_file", "session_id": "s"}, None, _CTX
    )
    out = await guard.on_stop(
        {"session_id": "s", "last_assistant_message": "инструмент недоступен"},
        None,
        _CTX,
    )
    assert out == {}


async def test_excuse_repeat_pages_and_passes() -> None:
    guard = _narration_guard()
    with structlog.testing.capture_logs() as logs:
        out = await guard.on_stop(
            {
                "session_id": "s",
                "stop_hook_active": True,
                "last_assistant_message": "инструмент недоступен",
            },
            None,
            _CTX,
        )
    assert out == {}
    assert any(e["event"] == "test_excuse" and e["log_level"] == "error" for e in logs)


async def test_honest_reply_with_zero_calls_passes() -> None:
    guard = _narration_guard()
    out = await guard.on_stop(
        {
            "session_id": "s",
            "last_assistant_message": "[[SILENT: сотрудники говорят между собой]]",
        },
        None,
        _CTX,
    )
    assert out == {}


def test_relay_duty_without_self_check_fails_at_wiring_time() -> None:
    """The relay belt reads the [[SELF:]] line; without SelfReportCheck
    enforcing that line, a malformed report reads as «no violation» and the
    belt is silently dark (post-work silent-failure review). The mistake must
    cost a boot failure, not a missed relay."""
    from contextvars import ContextVar

    import pytest

    from libs.llm.hooks.claim_guard import RelayDutyCheck

    var: ContextVar[Any] = ContextVar("test_open_q", default=None)
    with pytest.raises(ValueError, match="self_check"):
        ClaimGuard(
            (),
            surface="test",
            relay_duty=RelayDutyCheck(
                open_question_var=var,
                silent_retry_reason="x {ids}",
                anchor_retry_reason="y {ids}",
                kind_retry_reason="z {ids}",
                alert_event="test_relay_unbacked",
            ),
        )
