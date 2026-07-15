"""ф5а post-work property pins — the conductor's two serialization boundaries.

Every human line survives a Redis round-trip byte-exact (dump/load), and every
topic key survives the `queue_key_for` → `scan_pending` parse — including the
negative group chat ids the `rsplit(":", 2)` comment exists for.
"""

from __future__ import annotations

import asyncio

from fakeredis.aioredis import FakeRedis
from hypothesis import given, settings
from hypothesis import strategies as st

from libs.flows.topic_turns import TopicKey, TopicLine, TopicTurnQueue

_TEXT = st.text(min_size=0, max_size=300)  # colons, brackets, newlines, emoji
_IDS = st.integers(min_value=1, max_value=2**52)


@st.composite
def _lines(draw: st.DrawFn) -> TopicLine:
    has_reply = draw(st.booleans())
    return TopicLine(
        message_id=draw(_IDS),
        from_id=draw(_IDS),
        text=draw(_TEXT),
        surface=draw(st.sampled_from(("doctor_operator", "lab_operator"))),
        ts=draw(st.text(min_size=1, max_size=40)),
        reply_to_message_id=draw(_IDS) if has_reply else None,
        reply_quote=draw(_TEXT) if has_reply else None,
    )


@given(_lines())
@settings(max_examples=200, deadline=None)
def test_topic_line_json_roundtrip(line: TopicLine) -> None:
    """dump → load is the identity — whatever the human typed (grill №1: the
    queue must never corrupt a line it promised to keep)."""
    assert TopicLine.load(line.dump()) == line


@given(
    chat_id=st.integers(min_value=-(2**52), max_value=2**52).filter(lambda c: c != 0),
    thread_id=st.one_of(st.none(), st.integers(min_value=1, max_value=2**31)),
)
@settings(max_examples=100, deadline=None)
def test_queue_key_survives_the_scan_pending_parse(
    chat_id: int, thread_id: int | None
) -> None:
    """push under any (chat, thread) → scan_pending re-derives the SAME key
    (negative group ids ride the `rsplit(":", 2)` parse; General → slot 0 →
    thread None)."""

    async def _roundtrip() -> list[TopicKey]:
        queue = TopicTurnQueue(FakeRedis(decode_responses=True))
        key = TopicKey(chat_id=chat_id, thread_id=thread_id)
        await queue.push(
            key,
            TopicLine(
                message_id=1, from_id=1, text="x", surface="lab_operator", ts="t"
            ),
        )
        return await queue.scan_pending()

    keys = asyncio.run(_roundtrip())
    assert keys == [TopicKey(chat_id=chat_id, thread_id=thread_id)]
