"""BrainDialogsRepo against a real worker DB (migration 006 auto-applied by the
per-worker template). Each test uses a uuid4 flow_run_id so rows never collide
across tests/workers (brain_dialogs is NOT in the cleanup TRUNCATE list)."""

from __future__ import annotations

from uuid import uuid4

import asyncpg
import pytest

from libs.llm.capture.model import DialogMeta
from libs.llm.capture.repo import BrainDialogsRepo
from libs.models.enums import Surface

pytestmark = [pytest.mark.asyncio(loop_scope="session")]


def _meta(**over: object) -> DialogMeta:
    base: dict[str, object] = {
        "surface": Surface.QA,
        "party": "manager",
        "flow_run_id": f"f-{uuid4()}",
        "initiator_id": 1,
        "context": {"opened": "yes"},
    }
    base.update(over)
    return DialogMeta(**base)  # type: ignore[arg-type]


async def test_find_or_create_idempotent(test_pool: asyncpg.Pool) -> None:
    repo = BrainDialogsRepo(test_pool)
    meta = _meta()
    id1, seq1 = await repo.find_or_create(meta)
    id2, seq2 = await repo.find_or_create(meta)
    assert id1 == id2
    assert seq2 == 0


async def test_find_or_create_continues_seq(test_pool: asyncpg.Pool) -> None:
    repo = BrainDialogsRepo(test_pool)
    meta = _meta()
    dialog_id, _ = await repo.find_or_create(meta)
    for seq in (1, 2, 3):
        await repo.insert_turn(
            dialog_id, seq, actor="manager", actor_id=1, kind="message",
            payload={"n": seq},
        )
    _, max_seq = await repo.find_or_create(meta)
    assert max_seq == 3


async def test_insert_turn_seq_unique(test_pool: asyncpg.Pool) -> None:
    repo = BrainDialogsRepo(test_pool)
    dialog_id, _ = await repo.find_or_create(_meta())
    await repo.insert_turn(
        dialog_id, 1, actor="brain", actor_id=None, kind="brain_reply",
        payload={},
    )
    with pytest.raises(asyncpg.UniqueViolationError):
        await repo.insert_turn(
            dialog_id, 1, actor="brain", actor_id=None, kind="brain_reply",
            payload={},
        )


async def test_close_first_outcome_wins(test_pool: asyncpg.Pool) -> None:
    repo = BrainDialogsRepo(test_pool)
    dialog_id, _ = await repo.find_or_create(_meta())
    await repo.close(dialog_id, "confirmed")
    await repo.close(dialog_id, "cancelled")
    row = await test_pool.fetchrow(
        "SELECT outcome, ended_at FROM call_bot.brain_dialogs WHERE id = $1",
        dialog_id,
    )
    assert row is not None
    assert row["outcome"] == "confirmed"
    assert row["ended_at"] is not None


async def test_merge_context_and_amend(test_pool: asyncpg.Pool) -> None:
    repo = BrainDialogsRepo(test_pool)
    dialog_id, _ = await repo.find_or_create(_meta())
    await repo.merge_context(dialog_id, {"brain_version": "abc"})
    await repo.insert_turn(
        dialog_id, 1, actor="brain", actor_id=None, kind="brain_reply",
        payload={"text": "salom"},
    )
    await repo.amend_turn_payload(dialog_id, 1, {"shown": "salom"})
    dialog = await test_pool.fetchrow(
        "SELECT context FROM call_bot.brain_dialogs WHERE id = $1", dialog_id
    )
    turn = await test_pool.fetchrow(
        "SELECT payload FROM call_bot.brain_dialog_turns"
        " WHERE dialog_id = $1 AND seq = 1",
        dialog_id,
    )
    assert dialog is not None and turn is not None
    assert dialog["context"]["brain_version"] == "abc"
    assert dialog["context"]["opened"] == "yes"  # open-time key survives merge
    assert turn["payload"]["text"] == "salom"
    assert turn["payload"]["shown"] == "salom"
