"""Meta drift-lock: recursive tree walks in tests go through `iter_repo_files()`.

A raw `rglob` / `os.walk` / `glob.glob` rooted at the REPO ROOT also scans
gitignored junk — a leftover reviewer worktree under `.claude/worktrees/` is a
full second checkout of the repo, and every repo-walking drift-lock
phantom-REDs on it (retro 2026-07-18 proposal 1; proven live: a Post-work
`pytest tests/` went 3-failed on healthy code).

`tests/boundary_helpers.iter_repo_files()` is the sanctioned walk — it yields
git-visible files only (tracked + new-not-yet-committed, minus everything
gitignored), so no exclusion list can rot. Existing NARROW-rooted walks (a
package dir — they cannot reach `.claude/worktrees/`) are grandfathered below.
The list is SHRINK-ONLY: a new test uses the helper (with `under=` for narrow
scopes), and an entry whose file no longer walks raw MUST be removed.
"""

from __future__ import annotations

import re
from pathlib import Path

from tests.boundary_helpers import iter_repo_files

_REPO_ROOT = Path(__file__).resolve().parent.parent
_SELF = Path(__file__).resolve()

_RAW_WALK = re.compile(r"\.rglob\(|os\.walk\(|glob\.glob\(")

# Verified narrow-rooted (each walk starts inside a package dir, never the
# repo root) at grandfathering time, 2026-07-18. Shrink-only.
_GRANDFATHERED_NARROW_WALKS = frozenset(
    {
        "tests/apps/ad_telegram/test_boundaries_drift.py",
        "tests/apps/call_bot/features/trainee/test_done_definition_drift.py",
        "tests/apps/call_bot/repositories/test_phone_write_path_drift.py",
        "tests/apps/doctor/test_brain_contract.py",
        "tests/apps/doctor/test_topic_post_seam_drift.py",
        "tests/apps/lab/test_no_direct_group_io.py",
        "tests/apps/lab/test_no_stale_writer.py",
        "tests/apps/potential/features/potential_pipeline/handlers/test_cancel_handlers_have_state_filter.py",
        "tests/apps/potential/features/potential_pipeline/handlers/track_b/test_treatment_opus_injection_driftlock.py",
        "tests/apps/potential/features/potential_pipeline/templates/test_blockquote_3_line_layout.py",
        "tests/apps/potential/features/potential_pipeline/templates/test_no_relative_date_phrasing.py",
        "tests/apps/potential/features/potential_pipeline/test_cancel_label_drift.py",
        "tests/apps/potential/features/potential_pipeline/test_drift_locks_s12.py",
        "tests/apps/potential/features/potential_pipeline/test_no_context_drift.py",
        "tests/apps/potential/features/potential_pipeline/test_show_stage2_calendar_track_context_drift.py",
        "tests/apps/potential/features/potential_pipeline/test_webapp_url_drift.py",
        "tests/apps/potential/flows/test_advisor_wiring_drift.py",
        "tests/apps/potential/scenarios/test_cancel_paths_match_handlers.py",
        "tests/apps/potential/services/test_obzvon_gate_logging.py",
        "tests/apps/potential/test_drift_locks_s14.py",
        "tests/apps/qa/test_no_potential_import.py",
        "tests/libs/ad_intake/test_no_cross_project_imports.py",
        "tests/libs/core/test_clock_freeze_drift.py",
        "tests/libs/docs/test_docs_system_structure.py",
        "tests/libs/doctor_link/test_port_boundary.py",
        "tests/libs/flows/test_brain_dialog_keyboard_drift.py",
        "tests/libs/lab_link/test_port_boundary.py",
        "tests/libs/llm/engine/test_brain_corpus_integrity.py",
        "tests/libs/llm/mcp/test_registry_guard.py",
        "tests/libs/logging/test_behaviour_capture.py",
        "tests/libs/middleware/test_content_filter_drift.py",
        "tests/libs/middleware/test_content_rule_error_msg_callable.py",
        "tests/mock_server/tests/test_api_parity_drift.py",
        "tests/test_no_egg_emoji.py",
        "tests/tooling/dry/test_language_policy.py",
        "tests/tooling/dry/test_registry_drift.py",
    }
)


def _rel(path: Path) -> str:
    return path.relative_to(_REPO_ROOT).as_posix()


def test_no_raw_tree_walk_outside_helper_or_grandfather() -> None:
    offenders = [
        _rel(p)
        for p in iter_repo_files(suffix=".py", under="tests")
        if p.resolve() != _SELF
        and _rel(p) not in _GRANDFATHERED_NARROW_WALKS
        and _RAW_WALK.search(p.read_text(encoding="utf-8"))
    ]
    assert offenders == [], (
        "raw tree walk in tests — use tests.boundary_helpers.iter_repo_files() "
        "(a raw walk scans leftover worktree copies and phantom-REDs):\n"
        + "\n".join(offenders)
    )


def test_grandfather_list_is_shrink_only() -> None:
    stale = [
        rel
        for rel in sorted(_GRANDFATHERED_NARROW_WALKS)
        if not (_REPO_ROOT / rel).is_file()
        or not _RAW_WALK.search((_REPO_ROOT / rel).read_text(encoding="utf-8"))
    ]
    assert stale == [], (
        "grandfathered file no longer walks raw — remove it from the list "
        "(shrink-only):\n" + "\n".join(stale)
    )
