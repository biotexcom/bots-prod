"""SendServiceLabDispatcher — the apps.lab adapter behind libs.lab_link
(1c §4.10). Structural conformance + literal→LabProgram coercion at the edge."""

from __future__ import annotations

from datetime import date
from unittest.mock import AsyncMock

from apps.lab.adapters.lab_link import SendServiceLabDispatcher
from apps.lab.models.enums import LabProgram
from apps.lab.services.send_service import SendService
from libs.lab_link import LabDispatcher


async def test_adapter_satisfies_port_and_forwards() -> None:
    svc = AsyncMock(spec=SendService)
    svc.create_send.return_value = 9
    dispatcher: LabDispatcher = SendServiceLabDispatcher(svc)  # structural check
    send_id = await dispatcher.create_send(
        contact_id=101,
        lab_id=7,
        program="surrogate_donor",
        passport_file_id="pX",
        passport_name="KARIMOVA AZIZA",
        appointment_date=date(2026, 7, 10),
        note_uz="och qoringa keling",
    )
    assert send_id == 9
    svc.create_send.assert_awaited_once_with(
        lab_id=7,
        program=LabProgram.SURROGATE_DONOR,  # coerced at the edge
        passport_file_id="pX",
        passport_name="KARIMOVA AZIZA",
        contact_id=101,
        appointment_date=date(2026, 7, 10),
        note_uz="och qoringa keling",
    )


async def test_adapter_default_note() -> None:
    svc = AsyncMock(spec=SendService)
    svc.create_send.return_value = 1
    dispatcher = SendServiceLabDispatcher(svc)
    await dispatcher.create_send(
        contact_id=1,
        lab_id=7,
        program="donor",
        passport_file_id="p",
        passport_name="X Y",
        appointment_date=date(2026, 7, 9),
    )
    assert svc.create_send.await_args.kwargs["note_uz"] == ""
    assert svc.create_send.await_args.kwargs["program"] is LabProgram.DONOR
