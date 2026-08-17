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
    # Owner 2026-08-18: NO hardcoded claim wordings — the close varies by
    # principle, so only the language-free NARRATION shapes remain here (the
    # excuse shapes live on `_excuses`, asserted by the drift test below).
    assert len(claims) == 2
    for claim in claims:
        assert claim.required_tools == frozenset(
            {"record_response", "record_decision"}
        )
        assert claim.alert_event == "doctor_tool_call_narrated"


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
    # Owner 2026-08-18: the universal said-vs-done belt — machine fact against
    # the turn's real recording calls.
    assert check.record_tools == frozenset({"record_response", "record_decision"})
    assert check.selftalk_retry_reason  # RU surface — the check exists
    assert check.alert_event == "doctor_self_report_unbacked"


def test_no_hardcoded_claim_wordings_survive() -> None:
    # Owner 2026-08-18: the acknowledgement is a brain PRINCIPLE, never a code
    # word list — no claim may pin a natural-language stem.
    for claim in doctor_claim_guard()._claims:
        assert claim.claim_substring.startswith(("[calling", "<invoke"))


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
        # Owner 2026-08-18: the Russian excuse word-list is deleted — the
        # universal `recorded` machine-fact belt replaced it.
        "record_tools=_RECORD_TOOLS",
    ):
        assert marker in src, f"doctor guard lost the {marker!r} trigger (F2-13/F2-22)"
