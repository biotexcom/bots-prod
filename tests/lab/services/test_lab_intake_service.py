"""LabIntakeService orchestration — record write-path + intake_file flow."""

from collections.abc import AsyncIterator, Callable
from unittest.mock import AsyncMock, MagicMock

import asyncpg
import pytest
import pytest_asyncio
from aiogram import Bot
from fakeredis import FakeServer
from fakeredis.aioredis import FakeRedis

from lab.models.enums import FileVerdict, LabProgram
from lab.repositories.lab_repo import LabRepository
from lab.services.lab_intake_service import LabIntakeService
from lab.services.slotting import SlotDecision, SlottingInput
from libs.common.timezone import now_tashkent
from libs.services.claude_process_manager import ClaudeProcessManager, StreamEvent

pytestmark = [
    pytest.mark.xdist_group("call_bot_db"),
    pytest.mark.asyncio(loop_scope="session"),
]


async def _aiter(events: list[StreamEvent]) -> AsyncIterator[StreamEvent]:
    for e in events:
        yield e


@pytest_asyncio.fixture(loop_scope="session")
async def make_intake_service(
    db_pool: asyncpg.Pool, cleanup_lab: None
) -> Callable[[LabProgram], object]:
    async def _make(program: LabProgram) -> tuple[LabIntakeService, LabRepository, int]:
        repo = LabRepository(db_pool)
        send_id = await repo.create_send(
            lab_id=1, program=program, passport_file_id="p"
        )
        from lab.models.snapshot import build_initial_snapshot

        await repo.set_snapshot(send_id, build_initial_snapshot(program, "X"))
        bot = AsyncMock(spec=Bot)
        bot.send_message.return_value = MagicMock(message_id=555)
        svc = LabIntakeService(
            repo=repo,
            operator=AsyncMock(spec=ClaudeProcessManager),
            bot=bot,
            redis=FakeRedis(server=FakeServer(), decode_responses=True),
            container=AsyncMock(),
        )
        return svc, repo, send_id

    return _make


async def test_record_writes_snapshot_and_returns_counts(
    make_intake_service: Callable[..., object],
) -> None:
    svc, repo, sid = await make_intake_service(LabProgram.DONOR)
    item = (await repo.read_snapshot(sid)).slots[0].panel_item
    out = await svc.record(
        send_id=sid,
        inp=SlottingInput(
            file_id="f1",
            name_match=True,
            is_form=True,
            in_panel=True,
            form_date=None,
            decisions=[
                SlotDecision(panel_item=item, analysis_name="AMH", parameters=[])
            ],
            seen_description="AMH",
        ),
        operator_id=9,
    )
    assert out["verdict"] == FileVerdict.ACCEPTED.value
    assert out["filled"] == 1


async def test_intake_file_queues_on_claude_error(
    make_intake_service: Callable[..., object],
) -> None:
    svc, repo, sid = await make_intake_service(LabProgram.DONOR)
    svc._operator.send = lambda *a, **k: _aiter(
        [StreamEvent(kind="error", text="credit_limit reached")]
    )
    await svc.intake_file(
        send_id=sid,
        file_id="f1",
        file_kind="photo",
        group_id=-100,
        thread_id=5,
        operator_id=9,
    )
    rows = await repo.claim_due(now=now_tashkent())
    assert any(r.file_id == "f1" for r in rows)  # enqueued, not crashed


async def test_intake_file_success_edits_reply_and_header(
    make_intake_service: Callable[..., object],
) -> None:
    svc, repo, sid = await make_intake_service(LabProgram.DONOR)
    item = (await repo.read_snapshot(sid)).slots[0].panel_item

    async def _op(*_a: object, **_k: object) -> AsyncIterator[StreamEvent]:
        await svc.record(
            send_id=sid,
            inp=SlottingInput(
                file_id="f1",
                name_match=True,
                is_form=True,
                in_panel=True,
                form_date=None,
                decisions=[
                    SlotDecision(panel_item=item, analysis_name="AMH", parameters=[])
                ],
                seen_description="AMH ko'rdim",
            ),
            operator_id=9,
        )
        yield StreamEvent(kind="end", text="done")

    svc._operator.send = lambda *a, **k: _op()
    await svc.intake_file(
        send_id=sid,
        file_id="f1",
        file_kind="photo",
        group_id=-100,
        thread_id=5,
        operator_id=9,
    )
    snap = await repo.read_snapshot(sid)
    assert any(s.filled and s.file_id == "f1" for s in snap.slots)
    assert svc._bot.edit_message_text.await_count >= 1  # reply edited
