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
    )
    assert send_id == 9
    svc.create_send.assert_awaited_once_with(
        lab_id=7,
        program=LabProgram.SURROGATE_DONOR,  # coerced at the edge
        passport_file_id="pX",
        passport_name="KARIMOVA AZIZA",
        contact_id=101,
        appointment_date=date(2026, 7, 10),
        carry_from_send_id=None,
        reschedule_of=None,
    )


async def test_the_reschedule_pointer_reaches_the_send_service() -> None:
    # queue §9a iii: the replacement adopts her surfaces, so the port has to
    # carry WHICH round it replaces — the lab side cannot guess it.
    svc = AsyncMock(spec=SendService)
    svc.create_send.return_value = 9
    dispatcher: LabDispatcher = SendServiceLabDispatcher(svc)

    await dispatcher.create_send(
        contact_id=101,
        lab_id=7,
        program="donor",
        passport_file_id="pX",
        passport_name="KARIMOVA AZIZA",
        appointment_date=date(2026, 7, 10),
        reschedule_of=4,
    )

    assert svc.create_send.await_args.kwargs["reschedule_of"] == 4


async def test_the_carry_pointer_reaches_the_send_service() -> None:
    # primary-and-transition §4.6: the port's new keyword travels the seam
    # unchanged — the lab side follows the pointer, the cycle logic stays
    # potential-side.
    svc = AsyncMock(spec=SendService)
    svc.create_send.return_value = 9
    dispatcher: LabDispatcher = SendServiceLabDispatcher(svc)

    await dispatcher.create_send(
        contact_id=101,
        lab_id=7,
        program="surrogate_donor",
        passport_file_id="pX",
        passport_name="KARIMOVA AZIZA",
        appointment_date=date(2026, 7, 10),
        carry_from_send_id=5,
    )

    assert svc.create_send.await_args.kwargs["carry_from_send_id"] == 5


async def test_adapter_coerces_the_program_at_the_edge() -> None:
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
    assert svc.create_send.await_args.kwargs["program"] is LabProgram.DONOR


# ---- 1d Task 10: cancel_send + deliver conformance ---------------------------


async def test_adapter_cancel_send_forwards() -> None:
    svc = AsyncMock(spec=SendService)
    dispatcher: LabDispatcher = SendServiceLabDispatcher(svc)
    await dispatcher.cancel_send(5, reason="rescheduled")
    svc.cancel_send.assert_awaited_once_with(5, reason="rescheduled")


async def test_adapter_deliver_forwards_to_board() -> None:
    from apps.lab.services.board_service import BoardService

    svc = AsyncMock(spec=SendService)
    board = AsyncMock(spec=BoardService)
    board.deliver_message.return_value = 901
    dispatcher = SendServiceLabDispatcher(svc, board_service=board)
    msg_id = await dispatcher.deliver(
        lab_id=7, send_id=5, text_uz="Savol?", files=[("f", "photo")]
    )
    assert msg_id == 901
    board.deliver_message.assert_awaited_once_with(
        lab_id=7,
        send_id=5,
        text_uz="Savol?",
        files=[("f", "photo")],
        reply_to_message_id=None,
        sender_id=None,
        origin=None,
    )


async def test_the_lab_side_language_flip_never_leaks_from_create_send() -> None:
    # Live 2026-08-01: a reschedule press came back Uzbek — SendService's board
    # renders force_lang("uz") and nothing restored the manager's language. The port
    # adapter is the ONE potential→lab crossing, so it restores the caller's
    # language around every call.
    from libs.core.i18n import _lang_var

    svc = AsyncMock(spec=SendService)

    async def _uz_flip(**_: object) -> int:
        _lang_var.set("uz")
        return 1

    svc.create_send.side_effect = _uz_flip
    dispatcher = SendServiceLabDispatcher(svc)
    token = _lang_var.set("ru")
    try:
        await dispatcher.create_send(
            contact_id=1,
            lab_id=7,
            program="surrogate",
            passport_file_id="pX",
            passport_name="X",
            appointment_date=date(2026, 8, 5),
        )
        assert _lang_var.get() == "ru"
    finally:
        _lang_var.reset(token)


async def test_the_lab_side_language_flip_never_leaks_from_cancel_send() -> None:
    from libs.core.i18n import _lang_var

    svc = AsyncMock(spec=SendService)

    async def _uz_flip(*_: object, **__: object) -> None:
        _lang_var.set("uz")

    svc.cancel_send.side_effect = _uz_flip
    dispatcher = SendServiceLabDispatcher(svc)
    token = _lang_var.set("ru")
    try:
        await dispatcher.cancel_send(3, reason="rescheduled")
        assert _lang_var.get() == "ru"
    finally:
        _lang_var.reset(token)
