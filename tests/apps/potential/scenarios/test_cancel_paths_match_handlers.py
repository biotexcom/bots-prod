"""PM-S8-8 drift-lock — keep CANCEL_CASES count in sync with handler tree.

Strategy: grep `FlowStepAction.CANCEL` filter registrations in the handler
source. Any drift (new CANCEL handler added without updating CANCEL_CASES,
or vice versa) surfaces as a count mismatch.

Source-grep approach is robust against aiogram refactors (no fragile
`str(filter.callback)` introspection). Per Phase S8 plan Skill #3 diff.
"""

from __future__ import annotations

import re
from pathlib import Path

import pytest

# testing.md §19: a hung await must not wedge the xdist worker.
pytestmark = [pytest.mark.timeout(30)]

# Repository handler dirs that contribute CANCEL handlers.
_HANDLER_DIRS = (
    Path("apps/potential/features/potential_pipeline/handlers"),
    Path("apps/call_bot/features/trainee/handlers"),
)

# Both shapes counted (matches the audit in plan §"Recon"):
#   - `@parent.callback_query(FlowStepCb.filter(F.step == FlowStepAction.CANCEL))`
#   - `(<StateFilter ...>, FlowStepCb.filter(F.step == FlowStepAction.CANCEL))`
_PATTERN = re.compile(r"FlowStepCb\.filter\(F\.step\s*==\s*FlowStepAction\.CANCEL\)")

# Per Phase S8 plan §"Recon" — verified 2026-04-26: 21 CANCEL filter
# registrations across the handler tree (9 in *_flow.py, 12 in pickers).
# Phase S13 sub-scope C bumped 21 → 22 by adding `stage2_cancel_date_only`
# to `treatment_prolong_choice.py`. Phase S14 Task 8.3 reverted that whole
# screen — the file was deleted along with its single FlowStepAction.CANCEL
# filter registration, bumping the count back to 21. Phase S14 Task 9.1
# added analyses_submit DatePicker CANCEL → 22. Phase S14 Task 10.1
# period_reschedule_flow compound replaces picker (+1 net) → 23.
# analyses_reschedule_flow compound replaces picker (+1 net) → 24.
# analyses_result_reschedule_flow NEW compound flow (+2 CANCEL handlers) → 26.
# treatment_reschedule_flow NEW compound flow (+2 CANCEL handlers) → 28.
# other_reschedule compound flow replaces picker (+1 net: was 1 CANCEL, now 2) → 29.
# coke_extend_flow NEW compound flow (+2 CANCEL handlers) → 31.
# coke_stop_flow refactored to compound (+1 net: was 1 CANCEL, now 2) → 32.
# S15c2: donor_verdict_ok (+1) + donor_verdict_rejected_flow (+1) → 34.
# S16c: Track D handlers — dif_ok(+1) fly_ok(+1) dif_skip(+1) not_flown(+1)
# dif_reschedule(+3) flight_reschedule(+3) → 44.
# S23b: coke_finish_picker(+1) → 45.
# S23c: dif_reschedule compound(-1) + flight_reschedule compound(-1) → 43.
# S27: coke_extend_flow simplified to text-only (removed stage2_cancel) → 44.
# S29: other_cancel_flow compound 2-stage (+1 stage2_cancel) → 46.
# S30: period_cancel+dif_entry+flight_entry+not_flown (+4) → 51.
# S39: doctor_1st/2nd_picker(+2) + verdict_rejected stage2(+1) → 54.
# S40: treatment_reschedule removed(-2), analyses_submit cancel added(+1) → 53.
# S41: +3 (analyses_cancel, donor_verdict_rejected, treatment_done) → 56.
# S50: -2 (finale handlers deleted — dead code).
# Phase A Bug 4: -2 (analyses_result_reschedule_flow deleted — dead screen).
# Phase A Bug 3 (9b): treatment_cancel compound 2-stage (+1 net: was 1, now 2).
# ad4-doctor-reschedule: doctor_reschedule_flow factory (+2 CANCEL handlers —
# stage1_cancel + stage2_cancel; ONE file, both doctor routers share it) → 55.
# Conduit-1d D5b: the manual analyses flows died — analyses_submit(-1),
# analyses_reschedule_flow(-2), analyses_cancel_flow(-2) → 50.
EXPECTED_CANCEL_COUNT = 40  # fix-2 change 15: seven doctor flows deleted


def _count_cancel_registrations() -> int:
    count = 0
    for handler_dir in _HANDLER_DIRS:
        for py_file in handler_dir.rglob("*.py"):
            text = py_file.read_text(encoding="utf-8")
            count += len(_PATTERN.findall(text))
    return count


def test_cancel_registrations_match_expected_count() -> None:
    actual = _count_cancel_registrations()
    assert actual == EXPECTED_CANCEL_COUNT, (
        f"Drift detected: {actual} `FlowStepAction.CANCEL` filter registrations "
        f"in handler source, expected {EXPECTED_CANCEL_COUNT}. "
        f"New CANCEL handler? Bump EXPECTED_CANCEL_COUNT and add the case to "
        f"the cancel-navigation matrix. Removed one? Decrement and prune "
        f"the matrix. See PM-S8-8."
    )
