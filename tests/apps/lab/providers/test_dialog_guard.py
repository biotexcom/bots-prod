"""lab-one §4.6: the lab's relay-duty belt + the D9 turn budget.

The manager asked something in the girl's topic. When the lab's reply says (in
its OWN `[[SELF:]]` report) that it rests on that question, the answer must
LEAVE the room: as an anchored relay card addressed to the manager. Only the
mechanical half is checked — the wording half is the brain's judge grades.
"""

from __future__ import annotations

import json

import structlog.testing

from apps.lab.providers.dialog import LAB_OPEN_QUESTION, lab_self_report_guard
from libs.llm.hooks.claim_guard import OpenQuestion

QUESTION_ID = 500


def _self(rests_on: list[int], travels_out: list[int]) -> str:
    return (
        "[[SELF: "
        + json.dumps({"rests_on": rests_on, "travels_out": travels_out})
        + "]]"
    )


def _facts(kind: str = "relay_out", recipient: str = "manager") -> str:
    return (
        "[[FACTS: "
        + json.dumps({"kind": kind, "recipient": recipient, "text": "javob"})
        + "]]"
    )


def _reply(
    *,
    body: str = "Probirka tayyor.",
    rests_on: list[int] | None = None,
    travels_out: list[int] | None = None,
    anchor: int | None = QUESTION_ID,
    facts: str | None = None,
    silent: bool = False,
    confirm: bool = True,
) -> str:
    lines = []
    if silent:
        lines.append("[[SILENT: staff chatter]]")
    else:
        lines.append(body)
        if confirm:
            # The lab discharges `travels_out` by SHOWING THE CONFIRM — without
            # the sentinel the self-report belt fires first (relay_by_confirm).
            lines.append("[[CONFIRM]]")
    if anchor is not None:
        lines.append(f"[[REPLY: #{anchor}]]")
    if facts is not None:
        lines.append(facts)
    lines.append(
        _self(
            [QUESTION_ID] if rests_on is None else rests_on,
            [QUESTION_ID] if travels_out is None else travels_out,
        )
    )
    return "\n".join(lines)


async def _stop(text: str, *, retried: bool = False) -> dict[str, object]:
    guard = lab_self_report_guard()
    return dict(
        await guard.on_stop(
            {
                "session_id": "s1",
                "last_assistant_message": text,
                "stop_hook_active": retried,
            },
            None,
            {},
        )
    )


def _arm(ids: set[int] | None = None) -> None:
    """Arm the room with an open question. `_disarm()` is the empty case."""
    LAB_OPEN_QUESTION.set(OpenQuestion(frozenset(ids or {QUESTION_ID})))


def _disarm() -> None:
    LAB_OPEN_QUESTION.set(None)


async def test_open_question_silent_pass_blocks() -> None:
    _arm()
    out = await _stop(_reply(silent=True, travels_out=[]))
    assert out["decision"] == "block"
    assert "never leaves this room" in str(out["reason"])


async def test_open_question_answer_that_carries_nothing_out_blocks() -> None:
    _arm()
    out = await _stop(_reply(travels_out=[], facts=_facts()))
    assert out["decision"] == "block"


async def test_open_question_confirm_without_anchor_blocks() -> None:
    """rests_on names TWO ids on purpose: the shipped self-report belt only
    demands an anchor when the reply rests on exactly ONE message, so this is
    the gap the relay duty closes."""
    _arm()
    out = await _stop(_reply(anchor=None, rests_on=[QUESTION_ID, 501], facts=_facts()))
    assert out["decision"] == "block"
    assert "no [[REPLY: …]] line" in str(out["reason"])


async def test_a_single_id_missing_anchor_is_caught_by_the_shipped_belt() -> None:
    """Belt overlap, pinned so nobody "fixes" it: with ONE rests_on id the
    self-report anchor rule fires first. Either way the turn is blocked."""
    _arm()
    out = await _stop(_reply(anchor=None, facts=_facts()))
    assert out["decision"] == "block"


async def test_open_question_wrong_kind_blocks() -> None:
    _arm()
    out = await _stop(_reply(facts=_facts(kind="clarify")))
    assert out["decision"] == "block"
    assert "relay_out" in str(out["reason"])


async def test_open_question_wrong_recipient_blocks() -> None:
    _arm()
    out = await _stop(_reply(facts=_facts(recipient="doctor")))
    assert out["decision"] == "block"


async def test_open_question_correct_relay_passes() -> None:
    _arm()
    assert await _stop(_reply(facts=_facts())) == {}


async def test_no_open_question_never_blocks() -> None:
    _disarm()
    assert await _stop(_reply(silent=True, travels_out=[])) == {}


async def test_a_reply_about_something_else_is_left_alone() -> None:
    """The belt only fires when the reply ITSELF says it rests on the open
    question — staff chatter about another message owes nothing."""
    _arm()
    assert await _stop(_reply(silent=True, rests_on=[999], travels_out=[])) == {}


async def test_second_violation_passes_loudly() -> None:
    _arm()
    with structlog.testing.capture_logs() as logs:
        out = await _stop(_reply(silent=True, travels_out=[]), retried=True)
    assert out == {}
    assert any(
        e["event"] == "lab_relay_duty_unbacked" and e["log_level"] == "error"
        for e in logs
    ), logs


def test_the_turn_budget_is_six() -> None:
    """D9: compose ≤2 + 2 belt redos + margin 2. The lab now carries TWO
    blocking belts, so 5 could cut a cured answer short."""
    from pathlib import Path

    body = Path("apps/lab/providers/dialog.py").read_text(encoding="utf-8")
    assert "max_turns=6," in body
    assert "max_turns=5," not in body
