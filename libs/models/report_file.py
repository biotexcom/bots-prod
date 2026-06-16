"""A built report file, ready to send as a Telegram document. Generic across
report tools (Потенциальные now, Обзвон in MCP2) so it lives in libs/ — a
consumer (e.g. the qa assistant surface) never imports a feature project to
receive one (monorepo boundary)."""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict


class ReportFile(BaseModel):
    """A built .xlsx ready to send as a Telegram document."""

    model_config = ConfigDict(frozen=True)

    filename: str
    data: bytes
