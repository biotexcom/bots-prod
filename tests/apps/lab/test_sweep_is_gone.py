"""T43 (queue §9a ii): topics accumulate — the lab sweep is gone.

The sweep deleted a girl's topic after 12 h of quiet, or 5 h once her round
closed. That made sense while the topic was a scratch surface nobody read twice.
It is the conversation now — two rooms exist to KEEP it — so deleting it on a
timer is deleting the thing the feature is for. A room somebody may still need
to read is not rubbish.

The DOCTOR's sweep is untouched, and so is the shared `TopicService.sweep` it
drives: this removes a CALLER, not a mechanism.
"""

from __future__ import annotations

from pathlib import Path
from unittest.mock import MagicMock

from tests.boundary_helpers import iter_repo_files

_MAIN = Path("main.py")
_JOBS = Path("scheduled_jobs.py")


def test_no_lab_sweep_job_is_registered() -> None:
    from scheduled_jobs import all_jobs

    ids = {job.id for job in all_jobs(MagicMock())}
    assert "lab-topic-sweep" not in ids
    # ...and the doctor's is still there, which is what makes this a removal of
    # one caller rather than of the machinery.
    assert "doctor-topic-sweep" in ids


def test_topic_service_sweep_still_serves_the_doctor() -> None:
    jobs = _JOBS.read_text(encoding="utf-8")
    assert "_run_doctor_topic_sweep_once" in jobs
    assert "DoctorOverdueTopicSource" in jobs
    assert "topics.sweep(" in jobs
    from libs.topics.topic_service import TopicService

    assert hasattr(TopicService, "sweep")


def test_every_lab_sweep_symbol_is_gone() -> None:
    """The plan's DoD grep, as a test: nothing left to re-wire by accident."""
    doomed = (
        "LabOverdueTopicSource",
        "_run_lab_topic_sweep_once",
        "_close_lab_channel",
        "CLOSED_QUIET_HOURS",
        "CLOSED_CEILING_HOURS",
        "send_id_from_key",
        "overdue_topics",
        "OverdueTopicRow",
    )
    hits = [
        f"{path}::{name}"
        for path in iter_repo_files(suffix=".py", under="apps/lab")
        for name in doomed
        if name in path.read_text(encoding="utf-8")
    ]
    hits += [
        f"{p}::{name}"
        for p in (_MAIN, _JOBS)
        for name in doomed
        if name in p.read_text(encoding="utf-8")
    ]
    assert hits == [], hits
    assert not Path("apps/lab/services/topic_sweep_source.py").exists()


def test_the_startup_catchup_no_longer_runs_a_lab_sweep() -> None:
    body = _MAIN.read_text(encoding="utf-8")
    assert "lab_topic_sweep_startup_failed" not in body
    # The doctor's catch-up pass is untouched.
    assert "doctor_dispatch_sweep_startup_failed" in body


def test_a_hand_deleted_topic_is_still_recoverable() -> None:
    """What the sweep was NOT the only cause of: somebody deleting her topic by
    hand. `mark_topic_swept` survives for exactly that, and F2-32's lazy rebuild
    still runs off it."""
    board = Path("apps/lab/services/board_service.py").read_text(encoding="utf-8")
    assert "mark_topic_swept" in board
    assert "lab_deliver_thread_gone" in board
