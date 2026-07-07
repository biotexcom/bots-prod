"""#12B: the lab-operator brain must record a non-form as seen BEFORE the
intent fork (rule applied c96be667) — a regression to ask-first re-opens the
C-1 park/re-run/paid-double-read cascade."""

from pathlib import Path


def test_record_as_seen_precedes_the_intent_fork() -> None:
    brain = Path("ai/surfaces/lab-operator/CLAUDE.md").read_text()
    record_pos = brain.find("record it as seen")
    fork_pos = brain.find("act on intent")
    assert record_pos != -1, "the record-first rule vanished"
    assert fork_pos != -1, "the intent fork vanished"
    assert record_pos < fork_pos
