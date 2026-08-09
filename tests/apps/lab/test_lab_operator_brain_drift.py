"""Drift-locks on the lab-operator brain — the tokens it shares with the code.

lab-one §4.13 moved slotting into code, so the brain lost its write tools. The
pins below were re-seated in that change: what used to be a PROSE promise the
brain had to keep is now a property of the construction, and what remains
pinned here is only what a rename on either side would silently disarm.
"""

from pathlib import Path


def test_the_brain_holds_the_two_hands_and_their_discipline() -> None:
    """The manager's word is a command: the brain files a file ONLY through its
    place hand, never claims the deed without the call, and NOTHING is ever
    deleted (owner 2026-08-09) — a wrong file is simply not filed."""
    brain = Path("ai/surfaces/lab-operator/CLAUDE.md").read_text()
    assert "place_file" in brain
    assert "discard_file" not in brain  # nothing is ever deleted (owner 2026-08-09)
    assert "Nothing is ever DELETED" in brain
    assert "without the tool call" in brain
    assert "silence-on-success" in brain  # the confirm-after-command exception


def test_guess_first_and_tool_tokens_survive() -> None:
    # f8b T12: the guess-first principle rides the lab brain; a rewrite must not
    # drop it OR the lab's tool tokens (edit safety net).
    brain = Path("ai/surfaces/lab-operator/CLAUDE.md").read_text()
    assert "Guess the outcome first" in brain
    # lab-one §4.13 + owner 2026-08-07: `read-file` is the ONE tool, full stop.
    # `deliver-to-topic` died with the relay (T42 unwired it; tools="" in
    # build_lab_operator_config) and the brain must neither advertise it nor
    # offer to send anything to the manager — the rooms mirror is the whole
    # transport.
    assert "read-file" in brain, "the lab brain dropped the `read-file` tool token"
    assert "deliver-to-topic" not in brain, (
        "the deleted deliver-to-topic tool crept back into the brain"
    )
    assert "never offer to send" in brain, (
        "the never-offer-to-send prohibition left the brain"
    )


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
        # `mark_collected` left this list with the tool (lab-one §4.13); its
        # composed-summary ARGS stayed, because the brain still supplies them
        # — code calls the write path, the words are still the brain's.
        "composed_ru",
        "composed_uz",
        # F2-56 evolved (owner 2026-08-09): the single `uzi_video` slot became
        # per-organ video slots — the brain must still teach the video ask.
        "video slot",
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


def test_the_four_escalation_reasons_are_byte_identical_to_the_enum() -> None:
    """lab-one §4.13: code writes the reason into the file's marker line and the
    brain answers a different way for each. A rename on either side leaves the
    brain answering the wrong case with no error anywhere — so the enum is the
    single source and this pin is what ties the prose to it."""
    from apps.lab.services.slot_matcher import EscalationReason

    brain = Path("ai/surfaces/lab-operator/CLAUDE.md").read_text()
    for reason in EscalationReason:
        assert reason.value in brain, (
            f"the brain never names the `{reason.value}` case, so it cannot "
            "answer it by principle"
        )


def test_the_wrong_dob_case_and_its_marker_grammar_are_taught() -> None:
    """lab-dob-cross-check §4.6: the code writes `wrong_dob` into the file's
    marker and the brain must answer THAT case — a STATEMENT, not a question.
    `wrong_dob` is deliberately NOT an `EscalationReason` member (the four
    reasons all mean «the code declined to decide», and this one means the
    opposite), so this pin is what ties the two together."""
    brain = Path("ai/surfaces/lab-operator/CLAUDE.md").read_text()
    for token in ("wrong_dob", "printed=", "passport="):
        assert token in brain, token


def test_the_mixup_answer_facts_grammar_is_taught() -> None:
    """The worker answers the ONE mix-up question in their own words; the brain
    turns that into a typed line the CODE parses. A drifted key here means the
    answer is read, understood, and then silently dropped."""
    brain = Path("ai/surfaces/lab-operator/CLAUDE.md").read_text()
    for token in ('"kind": "mixup_answer"', '"mixed_up"', '"file"'):
        assert token in brain, token


def test_the_hard_ladder_is_taught() -> None:
    # Owner 2026-08-10: a hard hierarchy — silent re-look, hint promising only
    # a re-read, place-by-word strictly last; a named list item overtakes.
    brain = Path("ai/surfaces/lab-operator/CLAUDE.md").read_text()
    for token in (
        "HARD hierarchy",
        "Look again yourself, silently",
        "promising only a re-read",
        "Only after the hinted re-read also failed",
        "The one overtake",
    ):
        assert token in brain, f"the ladder dropped `{token}`"
