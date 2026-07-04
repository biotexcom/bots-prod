"""Adapter: libs.lab_link.LabDispatcher over apps.lab SendService (1c §4.10).

The ONLY potential→lab crossing is the `libs/lab_link` port; this adapter is
its lab-side implementation, provided AS `LabDispatcher` by `LabProvider`.
Coerces the port's Literal program → LabProgram at the edge (1b discipline)."""

from __future__ import annotations

from datetime import date

from apps.lab.models.enums import LabProgram
from apps.lab.services.send_service import SendService
from libs.lab_link import LabLinkProgram


class SendServiceLabDispatcher:
    __slots__ = ("_send_service",)

    def __init__(self, send_service: SendService) -> None:
        self._send_service = send_service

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
    ) -> int:
        return await self._send_service.create_send(
            lab_id=lab_id,
            program=LabProgram(program),
            passport_file_id=passport_file_id,
            passport_name=passport_name,
            contact_id=contact_id,
            appointment_date=appointment_date,
            note_uz=note_uz,
        )
