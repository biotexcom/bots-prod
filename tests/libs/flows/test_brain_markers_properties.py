"""Property tests for the marker grammar (Post-work test-quality gate, fix-1).

The example tests pin the known shapes; these pin the INVARIANTS for any
brain output: no marker line ever survives the scrubber, the scrubber is
idempotent and identity on clean text, and `parse_reply_markers` recovers
every whole-line marker regardless of order (F2-16 + F2-46 — the CONFIRM
sentinel holds even when value markers sit below it).
"""

from __future__ import annotations

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from libs.flows.brain_markers import (
    CONFIRM_SENTINEL,
    MARKER_LINE_RE,
    parse_reply_markers,
    scrub_marker_fragments,
)

#: A body line that can never read as a marker line: printable, no newline,
#: and filtered against the ONE grammar the scrubber uses.
_body_line = (
    st.text(
        alphabet=st.characters(codec="utf-8", exclude_characters="\n\r"),
        max_size=60,
    )
    .filter(lambda s: not MARKER_LINE_RE.match(s.strip()))
    .filter(lambda s: s.strip() != CONFIRM_SENTINEL)
)
_body = st.lists(_body_line, min_size=1, max_size=6).map("\n".join)

#: Marker values: non-empty, single-line, and safe inside `[[X: …]]`.
_value = st.text(
    alphabet=st.characters(categories=("L", "Nd", "Zs")), min_size=1, max_size=30
).filter(lambda s: s.strip())


@given(text=_body)
@settings(max_examples=50)
def test_scrub_is_identity_on_clean_text(text: str) -> None:
    assert scrub_marker_fragments(text, {}) == text


@given(
    body=_body,
    toast=_value,
    facts=_value,
    photo=_value,
    order=st.permutations(range(4)),
)
@settings(max_examples=100)
def test_parse_recovers_markers_in_any_order(
    body: str, toast: str, facts: str, photo: str, order: list[int]
) -> None:
    """F2-16/F2-46: value markers strip FIRST, CONFIRM checks LAST — so the
    sentinel is a confirm in ANY position among the trailing marker lines."""
    markers = [
        f"[[TOAST: {toast}]]",
        f"[[FACTS: {facts}]]",
        f"[[PHOTO: {photo}]]",
        CONFIRM_SENTINEL,
    ]
    text = "\n".join([body, *(markers[i] for i in order)])
    parsed = parse_reply_markers(text)
    assert parsed.toast == toast.strip()
    assert parsed.facts == facts.strip()
    # vision-speed: the marker carries N ids, comma- or space-separated. A
    # Telegram file_id contains neither, so splitting on both is lossless.
    assert parsed.photo_ids == tuple(photo.replace(",", " ").split())
    assert parsed.is_confirm is True
    assert parsed.body.strip() == body.strip()
    # Nothing marker-shaped may survive into the display body.
    assert not any(MARKER_LINE_RE.match(ln.strip()) for ln in parsed.body.split("\n"))


@given(
    body=_body,
    fragments=st.lists(
        st.sampled_from(
            [
                "[[TOAST: half",  # unterminated — reason wrapped to next line
                "continuation]]",
                "[[SILENT: unknown-to-parser]]",
                "[[NEWMARKER: future]]",
                '[[SELF: {"rests_on": [1]}]]',  # fix-6 — machine-only line
                CONFIRM_SENTINEL,
            ]
        ),
        max_size=5,
    ),
    positions=st.data(),
)
@settings(max_examples=100)
def test_scrub_output_never_contains_a_marker_line(
    body: str, fragments: list[str], positions: st.DataObject
) -> None:
    """The engine-wide safety net: whatever leaks in, no line of the scrubbed
    output may match the marker grammar — and scrubbing twice changes nothing."""
    lines = body.split("\n")
    for frag in fragments:
        at = positions.draw(st.integers(min_value=0, max_value=len(lines)))
        lines.insert(at, frag)
    leaked = "\n".join(lines)
    out = scrub_marker_fragments(leaked, {})
    assert not any(MARKER_LINE_RE.match(ln.strip()) for ln in out.split("\n"))
    assert scrub_marker_fragments(out, {}) == out  # idempotent


@pytest.mark.parametrize("marker", ["[[TOAST: x]]", "[[CONFIRM]]"])
def test_mid_line_marker_is_not_stripped(marker: str) -> None:
    """Structural contract: only WHOLE lines are markers — a mid-line mention
    survives both the parser and the scrubber (C5: never regex free text)."""
    text = f"the brain wrote {marker} mid-sentence"
    assert parse_reply_markers(text).body == text
    assert scrub_marker_fragments(text, {}) == text


@given(mid=st.integers(min_value=1, max_value=2**31))
def test_reply_marker_roundtrip(mid: int) -> None:
    """F2-12: any legal message id survives the parse, and the CONFIRM sentinel
    below the value markers still reads as a confirm (the F2-16 order)."""
    parsed = parse_reply_markers(f"body\n[[REPLY: #{mid}]]\n[[CONFIRM]]")
    assert parsed.reply_to_id == mid
    assert parsed.is_confirm


@given(
    body=_body,
    facts=_value,
    self_json=_value,
    reply_id=st.integers(min_value=1, max_value=10**9),
    order=st.permutations(range(4)),
)
@settings(max_examples=100)
def test_parse_recovers_the_fix6_marker_family_in_any_order(
    body: str, facts: str, self_json: str, reply_id: int, order: list[int]
) -> None:
    """fix-6: `[[REPLY:]]` + `[[SELF:]]` joined the family under the same F2-16
    law — value markers strip in ANY order, the sentinel stays a confirm, and
    the machine-only self-report NEVER survives into the display body."""
    markers = [
        f"[[SELF: {self_json}]]",
        f"[[FACTS: {facts}]]",
        f"[[REPLY: #{reply_id}]]",
        CONFIRM_SENTINEL,
    ]
    text = "\n".join([body, *(markers[i] for i in order)])
    parsed = parse_reply_markers(text)
    assert parsed.self_report == self_json.strip()
    assert parsed.facts == facts.strip()
    assert parsed.reply_to_id == reply_id
    assert parsed.is_confirm is True
    assert parsed.body.strip() == body.strip()
    assert "[[SELF" not in parsed.body
    # Stripping is idempotent: a second parse finds no residual self-report.
    assert parse_reply_markers(parsed.body).self_report is None
