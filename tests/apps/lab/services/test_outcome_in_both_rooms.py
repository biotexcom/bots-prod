"""T38, the lab side: an outcome reply reaches every room of the lab.

The intake service composes the line; `RoomMirror.post_both` decides where it
goes. What is proven here is the WIRING and the two guards around it — a service
with no mirror still posts its one copy, and a SILENT verdict stays silent
everywhere (the `SILENT_VERDICTS` contract must not be re-opened by a fan-out).
"""

from __future__ import annotations

from datetime import UTC, datetime
from unittest.mock import AsyncMock, MagicMock

import pytest
from aiogram import Bot

from apps.lab.config import LabConfig
from apps.lab.models.enums import FileVerdict, LabProgram
from apps.lab.models.snapshot import FileTrail, build_initial_snapshot
from apps.lab.repositories.lab_repo import LabRepository
from apps.lab.services.lab_intake_service import LabIntakeService, _FileCtx
from libs.rooms.mirror import RoomMirror
from libs.telegram.group_sender import GroupSender
from tests.apps.lab.conftest import two_rooms
from tests.apps.lab.services.conftest import _instant

pytestmark = [pytest.mark.asyncio]

LAB_ID = 7
UZ_GROUP, RU_GROUP = -1_001_000_000_001, -1_001_000_000_002
SEND_ID = 5


def _registry() -> dict[int, LabConfig]:
    return {
        LAB_ID: LabConfig(
            lab_id=LAB_ID, name="Lab", rooms=two_rooms(UZ_GROUP, RU_GROUP)
        )
    }


def _service(
    bot: AsyncMock, *, mirror: RoomMirror | None
) -> tuple[LabIntakeService, GroupSender, AsyncMock]:
    repo = AsyncMock(spec=LabRepository)
    repo.get.return_value = MagicMock(id=SEND_ID, lab_id=LAB_ID, contact_id=42)
    repo.read_snapshot.return_value = build_initial_snapshot(LabProgram.DONOR, "X")
    sender = GroupSender(bot, sleeper=_instant)
    service = LabIntakeService(
        repo=repo,
        bot=bot,
        redis=AsyncMock(),
        container=AsyncMock(),
        storage=AsyncMock(),
        capture=AsyncMock(),
        sender=sender,
        files=AsyncMock(),
        operator_pool=AsyncMock(),
        registry=_registry(),
        mirror=mirror,
    )
    return service, sender, repo


def _ctx() -> _FileCtx:
    return _FileCtx(
        send_id=SEND_ID,
        file_id="f1",
        file_kind="photo",
        group_id=UZ_GROUP,
        thread_id=55,
        operator_id=1,
        source_message_id=900,
        queue_id=None,
        queue_row_id=None,
    )


def _trail(verdict: FileVerdict) -> FileTrail:
    return FileTrail(
        file_id="f1",
        verdict=verdict,
        form_date=None,
        seen_description="",
        processed_at=datetime(2026, 8, 6, tzinfo=UTC),
    )


async def test_a_refusal_forks_to_the_brain_and_posts_in_no_room() -> None:
    # Owner 2026-08-09: a refusal has no template line — the BRAIN words it,
    # and the rooms mirror carries the brain's reply like any dialog line.
    # The seam itself must post nothing anywhere.
    bot = AsyncMock(spec=Bot)
    mirror = AsyncMock(spec=RoomMirror)
    service, sender, _repo = _service(bot, mirror=mirror)
    service._conductor = AsyncMock()

    try:
        await service._post_trail_outcome(_trail(FileVerdict.NOT_A_FORM), ctx=_ctx())
    finally:
        await sender.stop()

    mirror.post_both.assert_not_awaited()
    bot.send_message.assert_not_awaited()
    _key, line = service._conductor.submit.await_args.args
    assert "[refused: reason=not_a_form]" in line.text


async def test_a_notice_reply_reaches_every_room() -> None:
    # T38 wiring, proven on the SURVIVING template path (the poller dead-letter
    # / file-too-large notices) — refusal replies fork to the brain now.
    from apps.lab.features.board.templates import BoardTemplates

    bot = AsyncMock(spec=Bot)
    bot.send_message.return_value = MagicMock(message_id=700)
    mirror = AsyncMock(spec=RoomMirror)
    mirror.post_both.return_value = 700
    service, sender, _repo = _service(bot, mirror=mirror)

    try:
        await service._post_outcome_reply(
            UZ_GROUP,
            55,
            BoardTemplates.dead_letter_line,
            source_message_id=900,
            send_id=SEND_ID,
        )
    finally:
        await sender.stop()

    kwargs = mirror.post_both.await_args.kwargs
    assert kwargs["origin"].group_id == UZ_GROUP
    # Post-work review: the pair WITH its languages — a room/language swap at
    # this call site must fail here, not only in the engine tests.
    assert {(r.group_id, r.language) for r in kwargs["rooms"]} == {
        (UZ_GROUP, "uz"),
        (RU_GROUP, "ru"),
    }
    text = kwargs["text"]
    assert (text.place, text.send_id, text.contact_id) == ("girl_topic", SEND_ID, 42)
    assert text.reply_to_message_id == 900
    bot.send_message.assert_not_awaited()  # the mirror owns every post now


async def test_a_service_with_no_mirror_still_posts_its_one_notice_copy() -> None:
    """Every unit test written before the two-rooms concept builds the service
    this way, and the operator's own room must not go quiet for them."""
    from apps.lab.features.board.templates import BoardTemplates

    bot = AsyncMock(spec=Bot)
    bot.send_message.return_value = MagicMock(message_id=700)
    service, sender, _repo = _service(bot, mirror=None)

    try:
        await service._post_outcome_reply(
            UZ_GROUP,
            55,
            BoardTemplates.dead_letter_line,
            source_message_id=900,
            send_id=SEND_ID,
        )
    finally:
        await sender.stop()

    assert bot.send_message.await_args.kwargs["chat_id"] == UZ_GROUP


async def test_a_silent_verdict_stays_silent_in_both_rooms() -> None:
    """lab-one §4.15: a file that lands correctly says NOTHING — the slot card is
    the whole confirmation. A fan-out must not re-open that."""
    bot = AsyncMock(spec=Bot)
    mirror = AsyncMock(spec=RoomMirror)
    service, sender, _repo = _service(bot, mirror=mirror)

    try:
        posted = await service._post_trail_outcome(
            _trail(FileVerdict.ACCEPTED), ctx=_ctx()
        )
    finally:
        await sender.stop()

    assert posted is None
    mirror.post_both.assert_not_awaited()
    bot.send_message.assert_not_awaited()
