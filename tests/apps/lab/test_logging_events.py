"""Drift-locks for the lab flows: every flow emits both *_started AND *_completed
(logging.md §13). Business events live in SendService; the sweep in scheduled_jobs.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from apps.lab.models.enums import LabEventType

_SEND_SERVICE = Path("apps/lab/services/send_service.py")
_BOARD_SERVICE = Path("apps/lab/services/board_service.py")
_SCHEDULED = Path("scheduled_jobs.py")
_INTAKE_SERVICE = Path("apps/lab/services/lab_intake_service.py")
_INTAKE_POLLER = Path("apps/lab/services/intake_queue_poller.py")
_ORPHAN_SWEEP = Path("apps/lab/services/lab_orphan_sweep.py")
_LOGGING_EVENTS = Path("docs/system/apps/lab/logging-events.md")

# LAB2 lab_events DB types — each MUST be documented in logging-events.md.
_LAB2_EVENTS = (
    LabEventType.ANALYSIS_SLOTTED,
    LabEventType.ANALYSIS_REJECTED,
    LabEventType.FILE_QUEUED,
    LabEventType.COLLECTED,
)


def test_send_service_flows_have_start_and_complete() -> None:
    src = _SEND_SERVICE.read_text(encoding="utf-8")
    for flow in ("lab_send_created", "lab_came", "lab_no_show"):
        assert f"{flow}_started" in src, f"missing {flow}_started"
        assert f"{flow}_completed" in src, f"missing {flow}_completed"


def test_board_service_topic_flow_has_start_and_complete() -> None:
    src = _BOARD_SERVICE.read_text(encoding="utf-8")
    assert "lab_topic_opened_started" in src
    assert "lab_topic_opened_completed" in src


def test_sweep_flow_has_start_and_complete() -> None:
    src = _SCHEDULED.read_text(encoding="utf-8")
    assert "lab_topic_sweep_started" in src
    assert "lab_topic_sweep_completed" in src


def test_intake_flow_has_start_and_complete() -> None:
    src = _INTAKE_SERVICE.read_text(encoding="utf-8")
    assert "lab_intake_started" in src
    assert "lab_intake_completed" in src


def test_intake_poller_flow_has_start_and_complete() -> None:
    src = _INTAKE_POLLER.read_text(encoding="utf-8")
    assert "lab_intake_poller_started" in src
    assert "lab_intake_poller_completed" in src


def test_video_extract_flow_has_start_and_complete() -> None:
    src = _INTAKE_SERVICE.read_text(encoding="utf-8")
    assert "lab_video_extract_started" in src
    assert "lab_video_extract_completed" in src


def test_orphan_sweep_flow_has_start_and_complete() -> None:
    src = _ORPHAN_SWEEP.read_text(encoding="utf-8")
    assert "lab_orphan_sweep_started" in src
    assert "lab_orphan_sweep_completed" in src


def test_video_extract_and_orphan_sweep_events_documented() -> None:
    doc = _LOGGING_EVENTS.read_text(encoding="utf-8")
    for event in (
        "lab_video_extract_started",
        "lab_video_extract_completed",
        "lab_orphan_sweep_started",
        "lab_orphan_sweep_completed",
    ):
        assert event in doc, f"{event} missing from logging-events.md"


@pytest.mark.parametrize("event", _LAB2_EVENTS)
def test_new_lab_events_documented(event: LabEventType) -> None:
    doc = _LOGGING_EVENTS.read_text(encoding="utf-8")
    assert event.value in doc, f"{event.value} missing from logging-events.md"
