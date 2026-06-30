"""PipelineEntryService — pairs event + marker on one connection."""

from __future__ import annotations

from unittest.mock import AsyncMock

import pytest
from structlog.testing import capture_logs

from apps.call_bot.services.pipeline_entry import PipelineEntryService


@pytest.fixture
def writer() -> AsyncMock:
    w = AsyncMock()
    w.add_to_pipeline_on_conn.return_value = 4242
    return w


@pytest.fixture
def marker() -> AsyncMock:
    return AsyncMock()


@pytest.fixture
def service(writer: AsyncMock, marker: AsyncMock) -> PipelineEntryService:
    return PipelineEntryService(pipeline_writer=writer, contacts=marker)


class TestRecordOnConn:
    async def test_writes_event_then_marker_and_returns_event_id(
        self, service: PipelineEntryService, writer: AsyncMock, marker: AsyncMock
    ) -> None:
        conn = AsyncMock()
        event_id = await service.record_on_conn(
            conn,
            contact_id=7,
            disposition="wants_program",
            telegram_id=100,
            source="disposition",
        )

        assert event_id == 4242
        writer.add_to_pipeline_on_conn.assert_awaited_once_with(
            conn, contact_id=7, disposition="wants_program", created_by=100
        )
        marker.set_pipeline_added_at_on_conn.assert_awaited_once_with(conn, 7)

    async def test_emits_started_and_added_events_with_source(
        self, service: PipelineEntryService
    ) -> None:
        conn = AsyncMock()
        with capture_logs() as logs:
            await service.record_on_conn(
                conn,
                contact_id=7,
                disposition="manually_added",
                telegram_id=100,
                source="webapp",
            )
        by_name = {e["event"]: e for e in logs}
        assert "pipeline_entry_started" in by_name
        assert "pipeline_entry_added" in by_name
        # `source` distinguishes the two entry points in analytics (design §7).
        assert by_name["pipeline_entry_started"]["source"] == "webapp"
        assert by_name["pipeline_entry_added"]["source"] == "webapp"
