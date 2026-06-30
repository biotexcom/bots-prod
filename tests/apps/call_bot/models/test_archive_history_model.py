"""ArchiveHistory carries optional candidate_events fields with safe defaults."""

from datetime import UTC, datetime

from apps.call_bot.models.archive_history import ArchiveHistory


def test_defaults_when_only_trash_fields_given() -> None:
    h = ArchiveHistory(
        reason="rejected",
        archived_at=datetime(2026, 5, 28, tzinfo=UTC),
        count=1,
    )
    assert h.reason_code is None
    assert h.full_ru == ""
    assert h.full_uz == ""


def test_event_fields_are_carried() -> None:
    h = ArchiveHistory(
        reason="archived_by_manager",
        archived_at=datetime(2026, 5, 28, tzinfo=UTC),
        count=2,
        reason_code="manager_custom",
        full_ru="камни в почках",
        full_uz="buyrak toshlari",
    )
    assert h.reason_code == "manager_custom"
    assert h.full_ru == "камни в почках"
    assert h.full_uz == "buyrak toshlari"
