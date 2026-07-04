"""LabSend — one row of call_bot.lab_sends. `model_validate(dict(row))` converts
an asyncpg Record (mirror of Contact, database.md)."""

from __future__ import annotations

from datetime import date, datetime
from typing import Any

from pydantic import BaseModel, ConfigDict

from apps.lab.models.enums import LabProgram, LabSendStatus


class LabSend(BaseModel):
    model_config = ConfigDict(frozen=True)

    id: int
    lab_id: int
    program: LabProgram
    passport_file_id: str
    status: LabSendStatus
    board_message_id: int | None
    topic_thread_id: int | None
    snapshot: dict[str, Any]
    # 1c §4.10 (mig lab/003): the producer's dispatch links the send to its
    # contact and carries the appointment date + the manager's lab note.
    contact_id: int | None = None
    appointment_date: date | None = None
    note_uz: str | None = None
    created_at: datetime
    last_activity_at: datetime
