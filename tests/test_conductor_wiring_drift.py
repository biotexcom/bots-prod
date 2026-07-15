"""ф5а post-work drift-locks (reviewer coverage gaps 1+2): the two conductor
wiring points that NO unit/E2E test exercises — every unit test registers its
own runner by hand and every E2E manually wires the conductor, so deleting the
real registration or the startup flush stays green. These source-greps make the
deletion RED (testing.md §27 — a source-grep survives aiogram/FastAPI refactors).
"""

from __future__ import annotations

import re
from pathlib import Path

_ROOT = Path(__file__).resolve().parent.parent


def test_each_dialog_setup_registers_its_conductor_runner() -> None:
    """Each group-dialog `setup()` MUST register its surface's batch runner, or
    every message for that surface falls into `topic_runner_missing` and queues
    forever with no test failure."""
    cases = {
        "apps/doctor/features/dialog/__init__.py": (
            "build_doctor_batch_runner",
            "Surface.DOCTOR_OPERATOR",
        ),
        "apps/lab/features/dialog/__init__.py": (
            "build_lab_batch_runner",
            "Surface.LAB_OPERATOR",
        ),
    }
    for rel, (builder, surface) in cases.items():
        src = (_ROOT / rel).read_text(encoding="utf-8")
        assert "conductor.register_runner(" in src, f"{rel}: no register_runner call"
        assert builder in src, f"{rel}: does not build its batch runner"
        assert surface in src, f"{rel}: does not register under {surface}"


def test_lifespan_flushes_the_pending_topic_queue_on_startup() -> None:
    """D2's restart-recovery promise: `main.py`'s lifespan MUST call
    `flush_pending_on_startup()`, or a crash mid-turn strands every buffered
    line until an unrelated new message re-arms the topic."""
    src = (_ROOT / "main.py").read_text(encoding="utf-8")
    assert re.search(r"\.flush_pending_on_startup\(\)", src), (
        "main.py lifespan no longer flushes the pending topic queue on startup"
    )
