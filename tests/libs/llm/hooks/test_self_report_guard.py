"""The self-report belt (owner 2026-07-28).

The brain states two FACTS about the INPUT up front — which ids its answer is
built on, which ids carry content addressed outside the room — and the duty
follows from the fact by RULE. That turns two duties which previously had NO
«said» half (the reply anchor, and the relay COLLAPSE form the tool-call belt
explicitly cannot see) into plain mechanical comparisons at Stop time.
"""

from __future__ import annotations

from typing import Any

from libs.llm.hooks.claim_guard import ClaimGuard, SelfReportCheck

_CHECK = SelfReportCheck(
    relay_tools=frozenset({"propose_relay"}),
    missing_retry_reason="no self line",
    anchor_retry_reason="you said #{mid} alone but did not anchor",
    relay_retry_reason="you said {ids} travel out but raised no relay",
    alert_event="doctor_self_report_unbacked",
)


def _guard() -> ClaimGuard:
    return ClaimGuard((), surface="doctor", self_check=_CHECK)


async def _stop(guard: ClaimGuard, text: str, *, retried: bool = False) -> Any:
    return await guard.on_stop(
        {
            "session_id": "s1",
            "last_assistant_message": text,
            "stop_hook_active": retried,
        },
        None,
        {},
    )


async def _tool(guard: ClaimGuard, name: str) -> None:
    await guard.on_tool_use({"tool_name": name, "session_id": "s1"}, None, {})


async def test_a_reply_with_no_self_line_is_sent_back() -> None:
    out = await _stop(_guard(), "Вердикт: подходит.\n[[CONFIRM]]")
    assert out["decision"] == "block"
    assert out["reason"] == "no self line"


async def test_one_id_without_an_anchor_is_sent_back_quoting_her_own_report() -> None:
    # The retry never asks «should you have anchored?» — it quotes the fact she
    # herself stated, so there is nothing to rationalise.
    out = await _stop(
        _guard(),
        'Вердикт: подходит.\n[[SELF: {"rests_on": [712601], "travels_out": []}]]',
    )
    assert out["decision"] == "block"
    assert out["reason"] == "you said #712601 alone but did not anchor"


async def test_one_id_with_the_anchor_passes() -> None:
    out = await _stop(
        _guard(),
        "Вердикт: подходит.\n[[REPLY: #712601]]\n"
        '[[SELF: {"rests_on": [712601], "travels_out": []}]]',
    )
    assert out == {}


async def test_a_synthesis_from_several_ids_passes_without_an_anchor() -> None:
    # The other half of the rule: a judgment assembled from several messages
    # goes out plain. The belt must NOT push toward anchoring.
    out = await _stop(
        _guard(),
        "Вердикт: сначала лечение.\n"
        '[[SELF: {"rests_on": [712611, 712612], "travels_out": []}]]',
    )
    assert out == {}


async def test_an_empty_rests_on_passes_without_an_anchor() -> None:
    out = await _stop(
        _guard(), 'Пока ничего.\n[[SELF: {"rests_on": [], "travels_out": []}]]'
    )
    assert out == {}


async def test_words_travelling_out_without_a_relay_call_are_sent_back() -> None:
    # THE collapse form: the brain folded the hand-off into its verdict and made
    # no propose_relay call. There is no lie to catch — only her own report.
    out = await _stop(
        _guard(),
        "Вердикт: отказ.\n"
        '[[SELF: {"rests_on": [801], "travels_out": [801]}]]\n[[REPLY: #801]]',
    )
    assert out["decision"] == "block"
    assert out["reason"] == "you said #801 travel out but raised no relay"


async def test_words_travelling_out_pass_once_the_relay_call_was_made() -> None:
    guard = _guard()
    await _tool(guard, "mcp__doctor__propose_relay")  # namespaced, as the SDK sends
    out = await _stop(
        guard,
        "[[SILENT: proposal posted]]\n"
        '[[SELF: {"rests_on": [], "travels_out": [801]}]]',
    )
    assert out == {}


async def test_a_second_violation_pages_instead_of_looping() -> None:
    # The owner's one-retry cap: never a loop, never a silent drop.
    out = await _stop(
        _guard(),
        'Вердикт.\n[[SELF: {"rests_on": [1], "travels_out": []}]]',
        retried=True,
    )
    assert out == {}


async def test_a_malformed_self_line_is_sent_back_not_silently_ignored() -> None:
    out = await _stop(_guard(), "Вердикт.\n[[SELF: {not json}]]")
    assert out["decision"] == "block"
    assert out["reason"] == "no self line"


async def test_a_surface_without_the_duty_is_untouched() -> None:
    # `self_check=None` — a surface whose replies carry no room ids owes nothing.
    guard = ClaimGuard((), surface="lab")
    assert await _stop(guard, "anything at all") == {}


async def test_the_self_line_never_reaches_a_human() -> None:
    from libs.flows.brain_markers import parse_reply_markers

    parsed = parse_reply_markers(
        "Вердикт: подходит.\n"
        '[[SELF: {"rests_on": [712601], "travels_out": []}]]\n[[CONFIRM]]'
    )
    assert "[[SELF:" not in parsed.body
    assert "rests_on" not in parsed.body
    assert parsed.is_confirm is True
    assert parsed.self_report == '{"rests_on": [712601], "travels_out": []}'
