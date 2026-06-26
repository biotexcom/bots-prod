"""Drift-locks for the lab flows: every flow emits both *_started AND *_completed
(logging.md §13). Business events live in SendService; the sweep in scheduled_jobs.
"""

from __future__ import annotations

from pathlib import Path

_SEND_SERVICE = Path("lab/services/send_service.py")
_BOARD_SERVICE = Path("lab/services/board_service.py")
_SCHEDULED = Path("scheduled_jobs.py")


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
