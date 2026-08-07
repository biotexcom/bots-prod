"""The lab room's ONE seatbelt, after the relay teardown (T42).

C13/F2-49 is the proven disease: an answer meant for the manager is read as
staff chatter and dies as a silent pass. What CATCHES it changed shape — the
lab's `RelayDutyCheck` is unwired (queue §13 step C; the check itself and its
doctor siblings are untouched), because its whole premise was «the answer never
leaves this room, so raise the confirm instead» and there is no confirm and no
«instead»: the manager READS the Russian room, and an answer leaves by being
said.

What survives is `SelfReportCheck`, discharging `travels_out` by REPLY
(`relay_by_reply`) rather than by a button that no longer exists. Only the
mechanical half is checked here — the wording half is the brain's judge grades.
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


def _reply(
    *,
    body: str = "Probirka tayyor.",
    rests_on: list[int] | None = None,
    travels_out: list[int] | None = None,
    anchor: int | None = QUESTION_ID,
    silent: bool = False,
) -> str:
    lines = []
    if silent:
        lines.append("[[SILENT: staff chatter]]")
    else:
        # T41/T42: no `[[CONFIRM]]`. What is WRITTEN is what is sent, so a body
        # is the discharge — `relay_by_reply`.
        lines.append(body)
    if anchor is not None:
        lines.append(f"[[REPLY: #{anchor}]]")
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


async def test_words_that_must_leave_the_room_and_a_silent_pass_blocks() -> None:
    """The collapse form the tool-call belt cannot see: the reply itself says
    these words must travel, and then says nothing at all."""
    _disarm()
    out = await _stop(_reply(silent=True))
    assert out["decision"] == "block"
    assert "reach nobody" in str(out["reason"])


async def test_an_answer_that_says_something_discharges_it() -> None:
    """T42: the REPLY is the outgoing message now. Anything that is not a silent
    pass carries the words out — reading `[[CONFIRM]]` here would have blocked
    every correct reply the moment the marker left the brain."""
    _disarm()
    out = await _stop(_reply())
    assert out.get("decision") != "block"


async def test_a_reply_about_one_message_still_has_to_anchor_to_it() -> None:
    _disarm()
    out = await _stop(_reply(anchor=None, travels_out=[]))
    assert out["decision"] == "block"
    assert "[[REPLY:" in str(out["reason"])


async def test_a_reply_carrying_nothing_out_is_left_alone() -> None:
    _disarm()
    out = await _stop(_reply(travels_out=[]))
    assert out.get("decision") != "block"


async def test_a_missing_self_report_blocks() -> None:
    _disarm()
    out = await _stop("Probirka tayyor.")
    assert out["decision"] == "block"
    assert "[[SELF:" in str(out["reason"])


async def test_second_violation_passes_loudly() -> None:
    """The retry budget: one block, then the turn goes through and the failure
    is paged instead of looping."""
    _disarm()
    with structlog.testing.capture_logs() as logs:
        out = await _stop(_reply(silent=True), retried=True)
    assert out.get("decision") != "block"
    assert any(e["event"] == "lab_self_report_unbacked" for e in logs)


async def test_the_open_question_var_no_longer_gates_anything() -> None:
    """T42: `RelayDutyCheck` is unwired, so arming the room changes no verdict.
    The ContextVar itself STAYS — the runner still stamps it, and T44's sweep
    decides the check's own fate."""
    _arm()
    armed = await _stop(_reply())
    _disarm()
    disarmed = await _stop(_reply())
    assert armed.get("decision") == disarmed.get("decision")


def test_the_turn_budget_is_six() -> None:
    """D9: compose ≤2 + 2 belt redos + margin 2. It stays at 6 through T42: the
    surface carries ONE blocking belt now instead of two, but a cured answer
    still needs room to be re-composed, and shrinking a budget is a change with
    its own evidence — not a side effect of unwiring something else."""
    from pathlib import Path

    body = Path("apps/lab/providers/dialog.py").read_text(encoding="utf-8")
    assert "max_turns=6," in body
    assert "max_turns=5," not in body
