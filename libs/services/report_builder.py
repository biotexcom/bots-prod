"""The report-builder boundary: a libs Protocol so a consumer (the qa assistant
surface) injects a report builder WITHOUT importing the feature project that
implements it (monorepo boundary). The concrete `PipelineReportService` lives in
`potential/` and is exposed as `AnyOf[PipelineReportService, ReportFileBuilder]`
by its provider; the qa handler injects only this narrow slice.

`@runtime_checkable` so tests can `AsyncMock(spec=ReportFileBuilder)`."""

from __future__ import annotations

from datetime import date
from typing import Protocol, runtime_checkable

from libs.models.report_file import ReportFile


@runtime_checkable
class ReportFileBuilder(Protocol):
    async def build_file(
        self, start: date, end: date, *, kind: str
    ) -> ReportFile | None: ...
