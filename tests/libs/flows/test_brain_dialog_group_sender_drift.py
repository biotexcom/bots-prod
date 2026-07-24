"""fix-1 F2-21 residue drift-lock: both GROUP runners hand their GroupSender
to the engine; a runner built without it silently reopens the raw-send hole
(testing.md §27 — source-grep, survives aiogram refactors)."""

from pathlib import Path

_GROUP_RUNNER_FILES = (
    "apps/doctor/features/dialog/runner.py",
    "apps/lab/features/dialog/runner.py",
)


def test_group_runners_pass_group_sender() -> None:
    for rel in _GROUP_RUNNER_FILES:
        src = Path(rel).read_text(encoding="utf-8")
        assert "group_sender=" in src, (
            f"{rel} builds BrainTurnDeps without group_sender= — the engine "
            "would raw-send into the group (F2-21)"
        )
