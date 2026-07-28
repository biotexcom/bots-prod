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


def test_guess_first_and_tool_tokens_survive() -> None:
    # f8b T12: the guess-first principle rides the lab brain; a rewrite must not
    # drop it OR the lab's tool tokens (edit safety net).
    brain = Path("ai/surfaces/lab-operator/CLAUDE.md").read_text()
    assert "Guess the outcome first" in brain
    for tool in ("record-analysis", "read-file"):
        assert tool in brain, f"the lab brain dropped the `{tool}` tool token"


def test_general_relay_interface_tokens_are_pinned() -> None:
    # f8c row 29/30: the lab brain's General-thread relay + file-marker interface
    # tokens are a contract with the code (fate-hook FACTS + capture marker) — they
    # must stay byte-identical (harden-skill brain-template.md interface-token pin).
    brain = Path("ai/surfaces/lab-operator/CLAUDE.md").read_text()
    for token in ("[file", '"kind": "relay_out"', '"recipient"', '"text_ru"'):
        assert token in brain, f"the lab brain dropped the `{token}` interface token"
    # the two legal recipients on the lab surface
    for recipient in ('"manager"', '"doctor"'):
        assert recipient in brain, f"the lab brain dropped recipient {recipient}"


def test_fix6_interface_tokens_are_pinned() -> None:
    # fix-6 T2: the `mark_collected` approval + its composed-summary args
    # (the tool refuses without them), the ONE mandatory УЗИ video slot, and the
    # fix-2 room interface (`[#id]` lines + the `[[REPLY:]]` anchor) are all
    # contracts with shipped code — byte-identical or the model misses them.
    brain = Path("ai/surfaces/lab-operator/CLAUDE.md").read_text()
    for token in (
        "mark_collected",
        "composed_ru",
        "composed_uz",
        "uzi_video",
        "[[REPLY:",
        "[#",
    ):
        assert token in brain, f"the lab brain dropped the `{token}` token"


def test_the_self_report_line_is_taught() -> None:
    # owner 2026-07-28: the lab had NO seatbelt at all. Its belt reads exactly
    # these keys off the reply, so a rename on either side disarms it silently.
    # The duty moved to the shared rule (owner 2026-07-28); the bundle keeps
    # its own `travels_out` cases and cites the section.
    shared = Path("ai/common/rules/self-report.md").read_text()
    for token in ("[[SELF:", '"rests_on"', '"travels_out"'):
        assert token in shared, f"the shared rule never names `{token}`"
    brain = Path("ai/surfaces/lab-operator/CLAUDE.md").read_text()
    assert "«Self-report»" in brain, "the lab brain stopped citing the rule"
