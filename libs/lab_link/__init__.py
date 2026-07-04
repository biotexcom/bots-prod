"""libs/lab_link — the ONLY potential→lab seam (foundation §17). Imports
stdlib/typing ONLY (drift-locked)."""

from __future__ import annotations

from datetime import date
from typing import Literal, Protocol

type LabLinkProgram = Literal["surrogate", "surrogate_donor", "donor"]


class LabNotLoadedError(LookupError):
    """The lab id passed the LIVE-table seatbelt but is missing from the lab
    side's boot-time registry snapshot (row inserted / re-activated without a
    restart). Raised BEFORE any row is written — safe to refuse cleanly."""


class LabDispatcher(Protocol):
    async def create_send(
        self,
        *,
        contact_id: int,
        lab_id: int,
        program: LabLinkProgram,
        passport_file_id: str,
        passport_name: str,
        appointment_date: date,
        note_uz: str = "",
    ) -> int: ...
