"""f7 post-work test-quality: property tests over the pure observer logic —
`_classify_reply` must survive ANY facts payload the brain emits (it feeds the
fate hook, which owns its errors but must not depend on that catch), and
`build_observer_state_lines` must keep the label/line contract for any row mix.
"""

from __future__ import annotations

from datetime import UTC, datetime

from hypothesis import given, settings
from hypothesis import strategies as st

from libs.flows.brain_dialog import ReplyPosted
from libs.flows.observer_proposals import (
    STATE_LABEL_OPEN_QUESTIONS,
    STATE_LABEL_PENDING,
    STATE_LABEL_RECENT_RELAYS,
    ObserverProposalKind,
    ProposalConfidence,
    ProposalFate,
    ProposalRow,
    _classify_reply,
    build_observer_state_lines,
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
        trigger_span={},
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


@given(
    facts_raw=st.none()
    | st.just("not json")
    | st.just("{}")
    | st.just('{"kind": "made_up_kind"}')
    | st.just('["a-list"]')
)
def test_classify_confirm_without_known_kind_falls_to_verdict(
    facts_raw: str | None,
) -> None:
    # Deliberate contract (hand-off gotcha): a confirm whose [[FACTS:]] carries
    # no recognizable kind IS a verdict — killed mutant M4 (fallback → CLARIFY).
    posted = ReplyPosted(body="b", is_confirm=True, facts_raw=facts_raw, msg_ids=(1,))
    assert _classify_reply(posted) == (
        ObserverProposalKind.VERDICT,
        ProposalConfidence.CONFIDENT,
    )


@given(pending=_rows, open_relays=_rows, recent=_rows, incoming=st.lists(_summaries, max_size=3))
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
