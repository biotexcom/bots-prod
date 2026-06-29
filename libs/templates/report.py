"""Shared report-surface strings. Lives in libs/ because both the qa button
path (report_handler) and the potential free-text tool path (mcp_tools) deliver
the SAME bilingual apology on a build failure — one source, no drift."""

from __future__ import annotations

from dataclasses import dataclass

from libs.core.i18n import _t


@dataclass(frozen=True, slots=True)
class ReportTemplates:
    @staticmethod
    def build_failed() -> str:
        return _t(
            ru="⚠️ Не получилось собрать отчёт, попробуйте позже.",
            uz="⚠️ Hisobotni yig'ib bo'lmadi, keyinroq urinib ko'ring.",
        )
