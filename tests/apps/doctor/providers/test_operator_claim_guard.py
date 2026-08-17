"""Doctor observer claim-guard wiring — the relay silent-drop seatbelt.

The doctor brain is instructed to reply `[[SILENT: proposal posted]]` ONLY
after a returned `propose_relay` call (CLAUDE.md + 1-observer.md). The guard
enforces exactly that contract at runtime; these tests pin the config to the
brain text (drift-lock) and the provider to the guard (source grep, testing
§27)."""

from __future__ import annotations

import re
from pathlib import Path

from apps.doctor.providers.operator import doctor_claim_guard

_REPO = Path(__file__).resolve().parents[4]


def test_claim_matches_the_record_tools() -> None:
    guard = doctor_claim_guard()
    claims = guard._claims
    # fix-1: THREE shapes of the same lie — the naked claim (below), plus the
    # two narrated-call patterns (F2-13). The excuse shape (F2-22) lives on
    # `_excuses`, asserted by the drift test at the bottom. Reworked with the
    # no-button flow: the lie is now a claimed RECORDING without the call.
    assert len(claims) == 3
    claim = claims[0]
    # «Записа» matches both renderings the model produces («Записал…» /
    # «Записано…») — a full word would silently miss one of them.
    assert claim.claim_substring == "Записа"
    assert claim.required_tools == frozenset({"record_response", "record_decision"})
    assert "record_response" in claim.retry_reason
    assert claim.alert_event == "doctor_claim_without_tool_call"


def test_the_guard_carries_a_live_self_check() -> None:
    # fix-6 Post-work (test-coverage review): the whole self-report belt was
    # deletable from the PRODUCTION factory with zero reds — the dedicated
    # guard tests build their own check and never touch this wiring.
    check = doctor_claim_guard()._self_check
    assert check is not None
    # The no-button rework: no transport exists from this room, so the reply
    # itself is the only discharge (the lab precedent) and the brain reports
    # travels_out as [].
    assert check.relay_tools == frozenset()
    assert check.relay_by_reply is True
    assert check.selftalk_retry_reason  # RU surface — the check exists
    assert check.alert_event == "doctor_self_report_unbacked"


def test_claim_substring_pinned_to_brain_contract() -> None:
    # The no-button rework: the brain (pure English) teaches the close stem
    # «Recorded:» which the model renders in the dialog's OUTPUT-LANGUAGE
    # (Russian → «Записал»), and the guard fires on THAT runtime stem. Both
    # halves are pinned here so neither can drift silently: the brain must
    # keep teaching the stem, and the guard must keep requiring the record
    # tools behind it.
    brain = (_REPO / "ai/surfaces/doctor-operator/CLAUDE.md").read_text(
        encoding="utf-8"
    )
    assert "Recorded:" in brain
    claim = doctor_claim_guard()._claims[0]
    # «Записа» matches both renderings the model produces («Записал…» /
    # «Записано…») — a full word would silently miss one of them.
    assert claim.claim_substring == "Записа"
    assert claim.required_tools == frozenset({"record_response", "record_decision"})


def test_provider_passes_guard_hooks() -> None:
    src = (_REPO / "apps/doctor/providers/operator.py").read_text(encoding="utf-8")
    assert re.search(r"hooks=doctor_claim_guard\(\)\.hooks\(\)", src)
    # The guard retry needs turn headroom — the default cap (3) can cut the
    # cured tool call short (belt-proven 2026-07-21).
    assert re.search(r"max_turns=5", src)


def test_doctor_guard_carries_the_fix1_trigger_shapes() -> None:
    """fix-1 F2-13/F2-22 drift-lock: the narration + excuse triggers stay
    wired on the doctor provider (source grep, testing.md §27)."""
    src = (_REPO / "apps/doctor/providers/operator.py").read_text(encoding="utf-8")
    for marker in (
        "[calling record_",
        '<invoke name="record_',
        "doctor_tool_call_narrated",
        "ExcuseClaim",
        "doctor_tool_excuse_without_attempt",
    ):
        assert marker in src, f"doctor guard lost the {marker!r} trigger (F2-13/F2-22)"
