"""Drift-lock: the next_batch flow emits BOTH start + complete (logging.md §13)."""

from pathlib import Path


def test_next_batch_flow_has_start_and_complete_events() -> None:
    src = Path("apps/call_bot/features/trainee/handlers/batch.py").read_text()
    assert "next_batch_started" in src
    assert "next_batch_completed" in src
    # Part C: the blocked branch has its own dedicated event (design §13).
    assert "next_batch_blocked" in src
    assert 'branch="released_new" if is_release else "loaded"' in src
    assert 'branch="still_empty"' in src
