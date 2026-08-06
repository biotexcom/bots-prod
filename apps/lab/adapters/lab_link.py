"""Adapter: libs.lab_link.LabDispatcher over apps.lab SendService (1c §4.10).

The ONLY potential→lab crossing is the `libs/lab_link` port; this adapter is
its lab-side implementation, provided AS `LabDispatcher` by `LabProvider`.
Coerces the port's Literal program → LabProgram at the edge (1b discipline)."""

from __future__ import annotations

from datetime import date

from apps.lab.models.enums import LabProgram
from apps.lab.services.board_service import BoardService
from apps.lab.services.send_service import SendService
from libs.core.i18n import lang_preserved
from libs.lab_link import LabCancelReason, LabLinkProgram, RelayOrigin
from libs.models.enums import FileKind


class SendServiceLabDispatcher:
    __slots__ = ("_board_service", "_send_service")

    def __init__(
        self,
        send_service: SendService,
        *,
        board_service: BoardService | None = None,
    ) -> None:
        self._send_service = send_service
        # 1d №6b: `deliver` posts through the board machinery; optional so
        # 1c call sites/tests that never deliver stay valid.
        self._board_service = board_service

    async def create_send(
        self,
        *,
        contact_id: int,
        lab_id: int,
        program: LabLinkProgram,
        passport_file_id: str,
        passport_name: str,
        appointment_date: date,
        carry_from_send_id: int | None = None,
        reschedule_of: int | None = None,
    ) -> int:
        # Every method wraps in lang_preserved(): the lab side renders its
        # board in its ROOM's language, and this port is the ONE potential→lab
        # crossing —
        # the caller's surface must get its own language back (2026-08-01).
        async with lang_preserved():
            return await self._send_service.create_send(
                lab_id=lab_id,
                program=LabProgram(program),
                passport_file_id=passport_file_id,
                passport_name=passport_name,
                contact_id=contact_id,
                appointment_date=appointment_date,
                carry_from_send_id=carry_from_send_id,
                reschedule_of=reschedule_of,
            )

    async def cancel_send(self, send_id: int, *, reason: LabCancelReason) -> None:
        async with lang_preserved():
            await self._send_service.cancel_send(send_id, reason=reason)

    async def repaint_identity(self, send_id: int) -> None:
        """Repaint the board card + topic title after a transfer / name fix."""
        async with lang_preserved():
            await self._send_service.repaint_identity(send_id)

    async def rebuild_send_program(self, send_id: int, program: LabLinkProgram) -> None:
        """Re-cut a still-empty send's panel for her new program
        (primary-and-transition §4.4 — ANNOUNCED or ARRIVED, never a panel
        that already holds a fill)."""
        async with lang_preserved():
            await self._send_service.rebuild_send_program(send_id, LabProgram(program))

    async def deliver(
        self,
        *,
        lab_id: int | None = None,
        send_id: int,
        text_uz: str,
        files: list[tuple[str, FileKind]],
        reply_to_message_id: int | None = None,
        sender_id: int | None = None,
        origin: RelayOrigin | None = None,
    ) -> int:
        assert self._board_service is not None, "deliver needs board_service"
        async with lang_preserved():
            return await self._board_service.deliver_message(
                lab_id=lab_id,
                send_id=send_id,
                text_uz=text_uz,
                files=files,
                reply_to_message_id=reply_to_message_id,
                sender_id=sender_id,
                origin=origin,
            )
