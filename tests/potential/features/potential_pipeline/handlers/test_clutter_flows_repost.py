"""Drift-lock: every clutter-generating flow re-posts the card / list (Bug #1).

Source-greps each flow file's SAVE/confirm handler. Card-terminal flows MUST
call `repost_main_card_fresh`; list-terminal flows (archive / return / fly-ok)
MUST call `repost_list_fresh`. New clutter flows must be added to the right tuple
— this drift-lock is the completion gate for the Bug #1 rollout.
"""

from __future__ import annotations

from pathlib import Path

import pytest

_BASE = Path("potential/features/potential_pipeline/handlers")

# Flows that spawn clutter (CLI/LLM text and/or calendar messages), write an
# event, and land back on the CARD → re-post the card fresh.
_CLUTTER_FLOWS = (
    "track_a/coke_extend_flow.py",
    "track_a/period_reschedule_flow.py",
    "track_a/period_cancel_flow.py",
    "track_a/coke_stop_flow.py",
    "track_b/treatment_prolong_flow.py",
    "track_b/treatment_cancel_flow.py",
    "track_b/analyses_reschedule_flow.py",
    "track_b/analyses_cancel_flow.py",
    "track_b/analyses_result_reschedule_flow.py",
    "track_b/verdict_rejected_flow.py",
    "track_b/verdict_treatment_flow.py",
    "track_b/donor_verdict_rejected_flow.py",
    "track_c/other_text_flow.py",
    "track_c/other_cancel_flow.py",
    "track_c/other_reschedule_picker.py",
    "track_d/dif_reschedule_flow.py",
    "track_d/dif_skip_flow.py",
    "track_d/flight_reschedule_flow.py",
    "track_d/not_flown_flow.py",
)

# Flows that spawn intermediate messages (CLI draft + a confirmation message)
# and END on the LIST → re-post the list fresh so it never sinks under a
# leftover blanked draft. fly_ok is intentionally EXCLUDED: its calendar is an
# in-place edit of the card message (no separate messages, no CLI draft), so the
# list it renders in place is already the bottom message — nothing to re-post.
_LIST_TERMINAL_FLOWS = (
    "archive/archive_flow.py",
    "callback/return_flow.py",
)


@pytest.mark.parametrize("rel", _CLUTTER_FLOWS)
def test_clutter_flow_reposts_card(rel: str) -> None:
    src = (_BASE / rel).read_text(encoding="utf-8")
    assert "repost_main_card_fresh" in src, (
        f"{rel} must re-post the card fresh after its write (Bug #1)"
    )


@pytest.mark.parametrize("rel", _LIST_TERMINAL_FLOWS)
def test_list_terminal_flow_reposts_list(rel: str) -> None:
    src = (_BASE / rel).read_text(encoding="utf-8")
    assert "repost_list_fresh" in src, (
        f"{rel} ends on the list — it must re-post the list fresh (Bug #1)"
    )
