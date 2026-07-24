"""f7 post-work test-quality: property tests over the pure observer logic —
`_classify_reply` must survive ANY facts payload the brain emits (it feeds the
fate hook, which owns its errors but must not depend on that catch), and
`build_observer_state_lines` must keep the label/line contract for any row mix.
"""

from __future__ import annotations

from datetime import UTC, datetime

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st
from pydantic import ValidationError

from libs.flows.brain_dialog import ReplyPosted
from libs.flows.observer_proposals import (
    STATE_LABEL_OPEN_QUESTIONS,
    STATE_LABEL_PENDING,
    STATE_LABEL_RECENT_RELAYS,
    ClarifyPayload,
    DecisionPayload,
    ObserverProposalKind,
    PressClass,
    ProposalConfidence,
    ProposalFate,
    ProposalRow,
    RelayOutPayload,
    TriggerSpan,
    _classify_reply,
    build_observer_state_lines,
    parse_payload,
)

_summaries = st.text(min_size=1, max_size=40).filter(lambda s: s.strip())


def _row(rid: int, summary: str) -> ProposalRow:
    return ProposalRow(
        id=rid,
        contact_id=None,
        surface="doctor_1st",
        chat_id=-100,
        thread_id=7,
        kind=ObserverProposalKind.RELAY_OUT,
        confidence=ProposalConfidence.CONFIDENT,
        summary=summary,
        payload={},
        trigger_span=None,
        brain_version="abc",
        model="m",
        proposal_msg_id=None,
        fate=ProposalFate.CONFIRMED,
        fate_at=None,
        fate_actor_id=None,
        fate_actor_role=None,
        edit_diff=None,
        superseded_by=None,
        wrong_role_presses=0,
        effect_event_id=None,
        relay={"sent_at": datetime(2026, 7, 16, tzinfo=UTC).isoformat()},
        created_at=None,
    )


_rows = st.lists(
    st.tuples(st.integers(min_value=1, max_value=10_000), _summaries).map(
        lambda t: _row(*t)
    ),
    max_size=5,
)


@given(facts_raw=st.none() | st.text(max_size=200), is_confirm=st.booleans())
@settings(max_examples=100)
def test_classify_reply_total_over_any_facts(
    facts_raw: str | None, is_confirm: bool
) -> None:
    kind, confidence = _classify_reply(
        ReplyPosted(body="b", is_confirm=is_confirm, facts_raw=facts_raw, msg_ids=(1,))
    )
    assert isinstance(kind, ObserverProposalKind)
    if is_confirm:
        assert confidence is ProposalConfidence.CONFIDENT
    else:
        assert (kind, confidence) == (
            ObserverProposalKind.CLARIFY,
            ProposalConfidence.UNSURE,
        )


@given(kind=st.sampled_from(ObserverProposalKind))
def test_classify_reply_reads_known_kind_verbatim(kind: ObserverProposalKind) -> None:
    posted = ReplyPosted(
        body="b",
        is_confirm=True,
        facts_raw=f'{{"kind": "{kind.value}"}}',
        msg_ids=(1,),
    )
    assert _classify_reply(posted) == (kind, ProposalConfidence.CONFIDENT)


def test_facts_kind_pre_entry_classifies_as_pre_entry() -> None:
    # f9 §4.5 / grill §5.1: without the enum member this falls back to VERDICT
    # and a pre-entry deny would be committed as a REAL reject.
    posted = ReplyPosted(
        body="deny",
        is_confirm=True,
        facts_raw='{"kind": "pre_entry", "answer": "no"}',
        msg_ids=(5,),
    )
    kind, confidence = _classify_reply(posted)
    assert kind is ObserverProposalKind.PRE_ENTRY
    assert confidence is ProposalConfidence.CONFIDENT


@given(
    facts_raw=st.none()
    | st.just("not json")
    | st.just("{}")
    | st.just('["a-list"]')
)
def test_classify_confirm_with_no_declared_kind_is_verdict(
    facts_raw: str | None,
) -> None:
    # Deliberate contract (F2-06): a confirm whose [[FACTS:]] declares NO kind
    # (absent / unparsable / non-dict) IS a verdict — the legacy lenient default
    # (the brain emits FACTS on real decisions; its absence stays a verdict).
    posted = ReplyPosted(body="b", is_confirm=True, facts_raw=facts_raw, msg_ids=(1,))
    assert _classify_reply(posted) == (
        ObserverProposalKind.VERDICT,
        ProposalConfidence.CONFIDENT,
    )


@given(kind=st.just("made_up_kind") | st.just("tomorrow_kind") | st.just("xyz"))
def test_classify_confirm_with_present_unknown_kind_is_clarify(kind: str) -> None:
    # F2-06 (owner 2026-07-21): a PRESENT but unrecognized kind must never file a
    # confident VERDICT — the next forgotten kind degrades to an unsure clarify
    # (the donor-answer row-17 lie is impossible). Replaces the old M4 contract.
    posted = ReplyPosted(
        body="b", is_confirm=True, facts_raw=f'{{"kind": "{kind}"}}', msg_ids=(1,)
    )
    assert _classify_reply(posted) == (
        ObserverProposalKind.CLARIFY,
        ProposalConfidence.UNSURE,
    )


@given(
    pending=_rows,
    open_relays=_rows,
    recent=_rows,
    incoming=st.lists(_summaries, max_size=3),
)
@settings(max_examples=100)
def test_state_lines_label_contract(
    pending: list[ProposalRow],
    open_relays: list[ProposalRow],
    recent: list[ProposalRow],
    incoming: list[str],
) -> None:
    lines = build_observer_state_lines(
        pending=pending,
        open_relays=open_relays,
        recent=recent,
        incoming_open=incoming,
    )
    expected = (
        (1 if pending else 0)
        + (1 if open_relays or incoming else 0)
        + (1 if recent else 0)
    )
    assert len(lines) == expected
    labels = [ln.split(" [", 1)[0].split(" ", 2) for ln in lines]
    assert all(
        ln.startswith(
            (STATE_LABEL_PENDING, STATE_LABEL_OPEN_QUESTIONS, STATE_LABEL_RECENT_RELAYS)
        )
        for ln in lines
    ), labels
    if pending:
        assert lines[0].startswith(STATE_LABEL_PENDING)
        for r in pending:
            assert f"[p{r.id}]" in lines[0]
    if recent:
        assert lines[-1].startswith(STATE_LABEL_RECENT_RELAYS)


# --- f8b post-work test-quality: the typed proposal boundary (§4.7) ---------

_span_ids = st.integers(min_value=-(2**62), max_value=2**62)


@settings(max_examples=50)
@given(from_id=_span_ids, to_id=_span_ids)
def test_trigger_span_dump_parse_roundtrip(from_id: int, to_id: int) -> None:
    span = TriggerSpan(from_message_id=from_id, to_message_id=to_id)
    assert TriggerSpan.parse(span.dump()) == span


@settings(max_examples=50)
@given(
    raw=st.dictionaries(
        keys=st.sampled_from(["from_message_id", "to_message_id", "junk"]),
        values=st.one_of(st.none(), st.integers(), st.text(max_size=4), st.floats()),
        max_size=3,
    )
)
def test_trigger_span_parse_total_over_any_jsonb(raw: dict[str, object]) -> None:
    # {} and every malformed legacy shape read as None — never a raise
    # (a span must never block a row read).
    span = TriggerSpan.parse(raw)
    if span is not None:
        assert span.dump() == {
            "from_message_id": raw["from_message_id"],
            "to_message_id": raw["to_message_id"],
        }


_relay_payloads = st.builds(
    RelayOutPayload,
    recipient=st.sampled_from(["manager", "lab"]),
    text=st.text(max_size=60),
    text_ru=st.text(max_size=60),
    file_nos=st.lists(st.integers(min_value=1, max_value=999), max_size=3),
    file_ids=st.lists(st.text(min_size=1, max_size=8), max_size=3),
    file_kinds=st.lists(st.sampled_from(["photo", "video", "document"]), max_size=3),
    answers_ref=st.none() | st.from_regex(r"[pm][0-9]{1,4}", fullmatch=True),
    press_class=st.sampled_from(PressClass),
    body=st.text(max_size=60),
    album_msg_ids=st.lists(st.integers(min_value=1), max_size=3),
)

_decision_payloads = st.builds(
    DecisionPayload,
    body=st.text(max_size=60),
    facts=st.dictionaries(
        keys=st.text(min_size=1, max_size=10),
        values=st.one_of(st.text(max_size=10), st.integers(), st.booleans()),
        max_size=3,
    ),
    album_msg_ids=st.lists(st.integers(min_value=1), max_size=3),
)


@settings(max_examples=50)
@given(payload=_relay_payloads)
def test_relay_payload_dump_parse_roundtrip(payload: RelayOutPayload) -> None:
    assert (
        parse_payload(ObserverProposalKind.RELAY_OUT, payload.model_dump()) == payload
    )


@settings(max_examples=50)
@given(
    payload=_decision_payloads,
    kind=st.sampled_from(
        [
            ObserverProposalKind.VERDICT,
            ObserverProposalKind.REPEAT_ENTRY,
            ObserverProposalKind.PROGRAM_SWITCH,
        ]
    ),
)
def test_decision_payload_dump_parse_roundtrip(
    payload: DecisionPayload, kind: ObserverProposalKind
) -> None:
    assert parse_payload(kind, payload.model_dump()) == payload


@settings(max_examples=50)
@given(body=st.text(max_size=200))
def test_clarify_payload_dump_parse_roundtrip(body: str) -> None:
    payload = ClarifyPayload(body=body)
    assert parse_payload(ObserverProposalKind.CLARIFY, payload.model_dump()) == payload


@settings(max_examples=50)
@given(
    recipient=st.text(max_size=10).filter(lambda s: s not in ("manager", "lab")),
)
def test_relay_unknown_recipient_is_a_loud_parse_failure(recipient: str) -> None:
    # §4.7: an unknown recipient must NEVER silently route to the lab.
    with pytest.raises(ValidationError):
        parse_payload(
            ObserverProposalKind.RELAY_OUT,
            {
                "recipient": recipient,
                "text": "t",
                "text_ru": "t",
                "press_class": "qa",
            },
        )


def test_every_proposal_kind_has_a_payload_model() -> None:
    # f8b post-work drift-lock (the GateCause↔popup precedent): an unmapped
    # kind would KeyError inside parse_payload at press time — make it a RED
    # test the moment a new ObserverProposalKind member lands.
    from libs.flows.observer_proposals import _PAYLOAD_MODEL_BY_KIND

    assert set(_PAYLOAD_MODEL_BY_KIND) == set(ObserverProposalKind)


def test_trigger_span_parse_rejects_bools() -> None:
    # bool is an int subclass — a malformed jsonb row with true/false must
    # read as None (the parse contract), never become a "span".
    assert TriggerSpan.parse({"from_message_id": True, "to_message_id": False}) is None
    assert TriggerSpan.parse({"from_message_id": 1, "to_message_id": True}) is None
