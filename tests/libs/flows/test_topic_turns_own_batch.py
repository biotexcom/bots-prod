"""№9 (c) / C22: a line may claim its OWN batch, so N unclear files get N turns.

The conductor batches a topic's buffered lines into ONE runner call — which is
exactly right for a burst of human chatter and exactly wrong for a pack of files
the code escalated one by one: the brain would answer all of them in a single
message anchored to nothing. `TopicLine.own_batch` cuts the batch so each such
line is answered alone. Its default is False, which is what keeps the doctor
surface byte-identical.
"""

from __future__ import annotations

from libs.flows.topic_turns import TopicLine, cut_at_own_batch


def _line(message_id: int, *, own_batch: bool = False) -> TopicLine:
    return TopicLine(
        message_id=message_id,
        from_id=1,
        text=f"line {message_id}",
        surface="lab_operator",
        ts="2026-08-06T10:00:00+05:00",
        own_batch=own_batch,
    )


def test_an_own_batch_line_is_answered_alone() -> None:
    lines = [_line(1), _line(2, own_batch=True), _line(3)]

    assert [ln.message_id for ln in cut_at_own_batch(lines)] == [1]


def test_an_own_batch_head_takes_exactly_itself() -> None:
    lines = [_line(2, own_batch=True), _line(3, own_batch=True)]

    assert [ln.message_id for ln in cut_at_own_batch(lines)] == [2]


def test_the_doctor_batching_is_unchanged() -> None:
    """Three plain lines stay ONE batch — the default False is the whole belt."""
    lines = (_line(1), _line(2), _line(3))

    assert cut_at_own_batch(lines) == lines


def test_an_empty_peek_is_returned_untouched() -> None:
    assert cut_at_own_batch(()) == ()


def test_the_flag_round_trips_through_the_redis_json() -> None:
    """The queue stores lines as JSON strings; a new field must survive the trip
    AND an OLD stored line without the key must still load (add-with-default —
    the only safe schema direction for this queue)."""
    line = _line(7, own_batch=True)

    assert TopicLine.load(line.dump()) == line
    legacy = (
        '{"message_id": 8, "from_id": 1, "text": "x", "surface": "lab_operator", '
        '"ts": "2026-08-06T10:00:00+05:00", "reply_to_message_id": null, '
        '"reply_quote": null, "file_id": null, "file_kind": null}'
    )
    assert TopicLine.load(legacy).own_batch is False
