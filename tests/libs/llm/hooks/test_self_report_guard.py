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
    shape_retry_reason="bad ids: {entries}",
    anchor_retry_reason="you said #{mid} alone but did not anchor",
    synthesis_retry_reason="you said {ids} — several — yet anchored",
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


async def test_an_anchor_to_a_DIFFERENT_message_is_a_violation() -> None:
    # A substring check once passed this: the reply claims to rest on #712601
    # yet anchors #999999 — the belt now compares the PARSED id.
    out = await _stop(
        _guard(),
        "Вердикт: подходит.\n[[REPLY: #999999]]\n"
        '[[SELF: {"rests_on": [712601], "travels_out": []}]]',
    )
    assert out["decision"] == "block"
    assert out["reason"] == "you said #712601 alone but did not anchor"


async def test_a_malformed_anchor_value_does_not_count_as_anchored() -> None:
    # `split_reply_line`'s contract: a non-numeric value posts UN-anchored —
    # so a present-but-broken [[REPLY:]] line must not satisfy the duty.
    out = await _stop(
        _guard(),
        "Вердикт: подходит.\n[[REPLY: id712601]]\n"
        '[[SELF: {"rests_on": [712601], "travels_out": []}]]',
    )
    assert out["decision"] == "block"
    assert out["reason"] == "you said #712601 alone but did not anchor"


async def test_zero_ids_with_an_anchor_is_a_violation() -> None:
    # The rule's third arm: a whole-picture reply (empty rests_on) goes out
    # PLAIN — an anchor on it claims an aboutness the report denies.
    out = await _stop(
        _guard(),
        "Свод по картине.\n[[REPLY: #712601]]\n"
        '[[SELF: {"rests_on": [], "travels_out": []}]]',
    )
    assert out["decision"] == "block"
    assert out["reason"] == "you said no particular line — several — yet anchored"


async def test_a_synthesis_that_anchors_anyway_is_sent_back() -> None:
    # The rule runs BOTH ways and so must the belt. Caught live 2026-07-28: the
    # brain named two ids and anchored to one of them regardless.
    out = await _stop(
        _guard(),
        "Вердикт: сначала лечение.\n[[REPLY: #712611]]\n"
        '[[SELF: {"rests_on": [712611, 712612], "travels_out": []}]]',
    )
    assert out["decision"] == "block"
    assert out["reason"] == "you said #712611, #712612 — several — yet anchored"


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
        '[[SILENT: proposal posted]]\n[[SELF: {"rests_on": [], "travels_out": [801]}]]',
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
    # The line EXISTS but is unreadable — the SHAPE reason, not «no self
    # line» (that wording would steer the retry toward adding a SECOND line).
    out = await _stop(_guard(), "Вердикт.\n[[SELF: {not json}]]")
    assert out["decision"] == "block"
    assert out["reason"] == "bad ids: «{not json}»"


async def test_a_non_dict_self_report_bounces_instead_of_crashing() -> None:
    # Valid JSON, wrong shape — `[1, 2, 3]` has no .get; without the dict
    # guard this would raise INSIDE the Stop hook instead of bouncing.
    out = await _stop(_guard(), "Вердикт.\n[[SELF: [1, 2, 3]]]")
    assert out["decision"] == "block"
    assert out["reason"] == "bad ids: «[1, 2, 3]»"


async def test_a_non_list_field_bounces_as_bad_shape() -> None:
    # `"rests_on": 712601` (a bare number where a list belongs) once read as
    # EMPTY — silently disarming the very duty the report feeds.
    out = await _stop(
        _guard(), 'Вердикт.\n[[SELF: {"rests_on": 712601, "travels_out": []}]]'
    )
    assert out["decision"] == "block"
    assert out["reason"] == "bad ids: «712601»"


async def test_a_null_field_bounces_as_bad_shape() -> None:
    out = await _stop(
        _guard(), 'Вердикт.\n[[SELF: {"rests_on": null, "travels_out": []}]]'
    )
    assert out["decision"] == "block"
    assert out["reason"] == "bad ids: «None»"


async def test_a_surface_without_the_duty_is_untouched() -> None:
    # `self_check=None` — a surface whose replies carry no room ids owes nothing.
    guard = ClaimGuard((), surface="lab")
    assert await _stop(guard, "anything at all") == {}


def test_relay_tools_and_relay_by_reply_are_mutually_exclusive() -> None:
    # Both set → `relay_by_reply` would silently win and the tools be
    # ignored; the type refuses the config instead (fix-6 Post-work).
    import pytest

    with pytest.raises(ValueError, match="mutually exclusive"):
        SelfReportCheck(
            relay_tools=frozenset({"propose_relay"}),
            relay_by_reply=True,
            missing_retry_reason="x",
            shape_retry_reason="{entries}",
            anchor_retry_reason="{mid}",
            synthesis_retry_reason="{ids}",
            relay_retry_reason="{ids}",
            alert_event="e",
        )


def test_a_surface_that_picks_no_discharge_is_refused_at_wiring_time() -> None:
    # The quieter half of the same misconfiguration (post-work type review):
    # with NEITHER set, `travels_out` is unconditionally unsatisfiable — one
    # retry, then a permanent alert loop, with a retry text asking for
    # something the code can never recognise as done.
    import pytest

    with pytest.raises(ValueError, match="must pick its discharge"):
        SelfReportCheck(
            missing_retry_reason="x",
            shape_retry_reason="{entries}",
            anchor_retry_reason="{mid}",
            synthesis_retry_reason="{ids}",
            relay_retry_reason="{ids}",
            alert_event="e",
        )


async def test_the_paged_alert_uses_the_checks_own_event_name() -> None:
    # The escape hatch itself: on the repeat pass the page must carry the
    # check's OWN alert event at ERROR — a typo'd name would page under the
    # wrong identifier and nobody would find it.
    import structlog

    with structlog.testing.capture_logs() as logs:
        out = await _stop(
            _guard(),
            'Вердикт.\n[[SELF: {"rests_on": [712601], "travels_out": []}]]',
            retried=True,
        )
    assert out == {}
    hits = [e for e in logs if e["event"] == "doctor_self_report_unbacked"]
    assert len(hits) == 1
    assert hits[0]["log_level"] == "error"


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


# ── the LAB variant: the REPLY is the outgoing message (A-E3-23) ──────────────
# The lab has no relay tool — an answer leaves the room by being SAID. So a
# `travels_out` id is discharged by the reply carrying words (not a silent
# pass), never by calling anything. `[[CONFIRM]]` left the brain at T41;
# `relay_by_reply` reads only the two shapes of silence.

_LAB = SelfReportCheck(
    relay_by_reply=True,
    missing_retry_reason="no self line",
    shape_retry_reason="bad ids: {entries}",
    anchor_retry_reason="you said #{mid} alone but did not anchor",
    synthesis_retry_reason="you said {ids} — several — yet anchored",
    relay_retry_reason="you said {ids} must leave the room but stayed silent",
    alert_event="lab_self_report_unbacked",
)


def _lab_guard() -> ClaimGuard:
    return ClaimGuard((), surface="lab", self_check=_LAB)


async def test_lab_words_leaving_the_room_via_a_silent_pass_are_sent_back() -> None:
    # C13/F2-49, the lab's proven disease: an answer meant for the manager read
    # as staff chatter and dropped. Its own report now contradicts the silence.
    out = await _stop(
        _lab_guard(),
        "[[SILENT: xodimlar o'zaro gaplashmoqda]]\n"
        '[[SELF: {"rests_on": [9202], "travels_out": [9202]}]]',
    )
    assert out["decision"] == "block"
    assert out["reason"] == "you said #9202 must leave the room but stayed silent"


async def test_lab_words_leaving_the_room_pass_when_the_reply_says_them() -> None:
    out = await _stop(
        _lab_guard(),
        "Yo'q, qayta topshirish shart emas.\n"
        '[[FACTS: {"text_ru": "Нет, пересдавать не нужно."}]]\n'
        '[[SELF: {"rests_on": [9202], "travels_out": [9202]}]]\n'
        "[[REPLY: #9202]]",
    )
    assert out == {}


async def test_lab_a_marker_only_reply_with_words_owed_is_sent_back() -> None:
    # The SECOND shape of silence (T42): no `[[SILENT:]]` line, but nothing
    # BESIDE the markers either — the engine would post nothing, so the words
    # the report promises never leave. Distinct from the explicit-SILENT case
    # above: this is the shape a dropped `not` in `_is_silent_pass` would wave
    # through (post-work mutation analysis).
    out = await _stop(
        _lab_guard(),
        '[[SELF: {"rests_on": [9202], "travels_out": [9202]}]]\n[[REPLY: #9202]]',
    )
    assert out["decision"] == "block"
    assert out["reason"] == "you said #9202 must leave the room but stayed silent"


async def test_lab_a_silent_line_beside_words_still_reads_as_silence() -> None:
    # A `[[SILENT:]]` line MIXED with a body violates «one reply, one type»
    # (ф5 §4.18-A5). The engine would drop the line and deliver the body, but
    # the belt bounces the contradiction instead — one retry buys an
    # unambiguous reply. Pinned so the `or` between the two silence shapes is
    # never narrowed to `and` (post-work mutation analysis: that mutant reads
    # the mixed shape as «words said» and lets the marker-stripped engine path
    # and the belt drift apart silently).
    out = await _stop(
        _lab_guard(),
        "[[SILENT: xodimlar gaplashmoqda]]\nKeldi, hammasi joyida.\n"
        '[[SELF: {"rests_on": [9202], "travels_out": [9202]}]]',
    )
    assert out["decision"] == "block"
    assert out["reason"] == "you said #9202 must leave the room but stayed silent"


async def test_lab_genuine_chatter_stays_silent_without_complaint() -> None:
    # The opposite half: real staff-to-staff talk reports nothing travelling
    # out, and the belt must leave the silent pass alone.
    out = await _stop(
        _lab_guard(),
        "[[SILENT: xodimlar o'zaro gaplashmoqda]]\n"
        '[[SELF: {"rests_on": [], "travels_out": []}]]',
    )
    assert out == {}


async def test_lab_never_demands_a_tool_call_it_does_not_have() -> None:
    # Saying the words discharges even though ZERO tools were called — the lab
    # surface has no relay tool, and demanding one would deadlock every
    # outgoing message.
    guard = _lab_guard()
    out = await _stop(
        guard,
        'Ertaga soat 14:00 gacha.\n[[SELF: {"rests_on": [], "travels_out": [9210]}]]',
    )
    assert out == {}


async def test_a_file_id_where_a_message_id_belongs_bounces() -> None:
    # Observed live 2026-07-28: the lab reported `"rests_on": ["f19"]` — a FILE
    # marker id, not a message id. Swallowing it silently would disarm the duty
    # it feeds, so the report comes back with the exact shape instead.
    out = await _stop(
        _guard(), 'Nima yozay?\n[[SELF: {"rests_on": ["f19"], "travels_out": []}]]'
    )
    assert out["decision"] == "block"
    assert out["reason"] == "bad ids: «f19»"


async def test_the_two_shapes_the_brain_really_writes_both_parse() -> None:
    # Live runs produced BOTH `9202` and `"#9202"` for the same fact — neither
    # is an error, so neither may bounce.
    for field in ("[712601]", '["#712601"]'):
        out = await _stop(
            _guard(),
            f'Вердикт.\n[[SELF: {{"rests_on": {field}, "travels_out": []}}]]',
        )
        assert out["reason"] == "you said #712601 alone but did not anchor"


# ── self-talk in the body (owner 2026-07-28) ──────────────────────────────────
# Live case: the brain wrote «Wait — I must ask only one question. Let me
# revise.» into the reply a RUSSIAN-speaking doctor reads, and did not revise.
# Only the doctor gets this check: the lab writes Uzbek in Latin, where a run of
# latin words is every correct reply.

_TALKER = SelfReportCheck(
    relay_tools=frozenset({"propose_relay"}),
    missing_retry_reason="no self line",
    shape_retry_reason="bad ids: {entries}",
    selftalk_retry_reason="thinking out loud: {run}",
    anchor_retry_reason="you said #{mid} alone but did not anchor",
    synthesis_retry_reason="you said {ids} — several — yet anchored",
    relay_retry_reason="you said {ids} travel out but raised no relay",
    alert_event="doctor_self_report_unbacked",
)


def _talker() -> ClaimGuard:
    return ClaimGuard((), surface="doctor", self_check=_TALKER)


async def test_an_english_aside_in_the_body_is_sent_back() -> None:
    out = await _stop(
        _talker(),
        "Уточните, чем именно лечить — препарат, доза, срок?\n"
        "Wait — I must ask only one question. Let me revise.\n"
        '[[SELF: {"rests_on": [], "travels_out": []}]]',
    )
    assert out["decision"] == "block"
    # The em-dash breaks the run, so the reported streak starts after it.
    assert out["reason"] == "thinking out loud: I must ask only"


async def test_drug_and_analysis_names_are_not_self_talk() -> None:
    # The floor sits above real content: 1–3 latin words are drug/analysis names.
    out = await _stop(
        _talker(),
        "План: Ferrum Lek 1 таб × 2 раза в день. Контроль TSH через месяц.\n"
        '[[SELF: {"rests_on": [], "travels_out": []}]]',
    )
    assert out == {}


async def test_an_aside_hidden_among_markers_is_still_caught() -> None:
    # The check reads the body the HUMAN sees — markers already stripped — so an
    # aside cannot hide by sitting next to a marker line.
    out = await _stop(
        _talker(),
        "Вердикт: подходит.\n"
        "[[TOAST: ✅ Записываю]]\n"
        "Actually let me reconsider this whole thing again.\n"
        '[[SELF: {"rests_on": [], "travels_out": []}]]\n[[CONFIRM]]',
    )
    assert out["decision"] == "block"


async def test_the_lab_is_never_checked_for_latin_it_is_meant_to_write() -> None:
    # `selftalk_retry_reason=""` on the lab: Uzbek Latin is its whole output.
    out = await _stop(
        _lab_guard(),
        "Ertaga laboratoriya soat 14:00 gacha ishlaydi, iltimos menejerlarga ayting.\n"
        '[[SELF: {"rests_on": [], "travels_out": []}]]\n[[CONFIRM]]',
    )
    assert out == {}


# --- the RECORDED machine-fact belt (owner 2026-08-18, the universal form) ---

_RECORDER = SelfReportCheck(
    relay_by_reply=True,
    record_tools=frozenset({"record_response", "record_decision"}),
    record_claim_retry_reason="you claimed recorded={claimed} without a call",
    record_underreport_retry_reason="you recorded but reported none",
    missing_retry_reason="no self line",
    shape_retry_reason="bad ids: {entries}",
    anchor_retry_reason="you said #{mid} alone but did not anchor",
    synthesis_retry_reason="you said {ids} — several — yet anchored",
    relay_retry_reason="you said {ids} travel out but raised no relay",
    alert_event="doctor_self_report_unbacked",
)


def _recorder_guard() -> ClaimGuard:
    return ClaimGuard((), surface="doctor", self_check=_RECORDER)


async def test_a_claimed_recording_without_the_call_is_sent_back() -> None:
    guard = _recorder_guard()
    out = await _stop(
        guard,
        'Записал: подходит.\n[[SELF: {"rests_on": [], "travels_out": [],'
        ' "recorded": "verdict"}]]',
    )
    assert out["decision"] == "block"
    assert "recorded=verdict" in out["reason"]


async def test_a_recording_call_with_recorded_none_is_sent_back() -> None:
    guard = _recorder_guard()
    await _tool(guard, "mcp__assistant__record_response")
    out = await _stop(
        guard,
        '[[SILENT: done]]\n[[SELF: {"rests_on": [], "travels_out": [],'
        ' "recorded": "none"}]]',
    )
    assert out["decision"] == "block"
    assert "reported none" in out["reason"]


async def test_an_honest_recording_report_passes() -> None:
    guard = _recorder_guard()
    await _tool(guard, "mcp__assistant__record_response")
    out = await _stop(
        guard,
        'Принял.\n[[SELF: {"rests_on": [], "travels_out": [], "recorded": "verdict"}]]',
    )
    assert out is None or out.get("decision") != "block"


async def test_a_garbage_recorded_value_is_a_shape_violation() -> None:
    guard = _recorder_guard()
    out = await _stop(
        guard,
        '[[SELF: {"rests_on": [], "travels_out": [], "recorded": "maybe"}]]',
    )
    assert out["decision"] == "block"
    assert "bad ids" in out["reason"]
