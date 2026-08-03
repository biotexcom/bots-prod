"""DeliveredRefsRepo against a real worker DB (migration conduit/010) plus the
module's pure helper (`reply_ref_suffix`) and the degrading writer wrapper.

delivered_refs rows persist across tests (the observer_proposals precedent —
no TRUNCATE), so every test uses its own unique chat_id from the module
counter and never collides."""

from __future__ import annotations

import itertools
from unittest.mock import AsyncMock

import asyncpg
import pytest
import structlog.testing
from hypothesis import given, settings
from hypothesis import strategies as st

from libs.flows.delivered_refs import (
    DeliveredKind,
    DeliveredRef,
    DeliveredRefsRepo,
    record_delivered_ref,
    reply_line_suffix,
    reply_ref_suffix,
)

_db_test = pytest.mark.asyncio(loop_scope="session")

# Unique per test — rows persist across tests in the worker's session DB.
_chat_ids = itertools.count(-1_010_000_001, -1)


@_db_test
async def test_record_and_get_many_roundtrip(test_pool: asyncpg.Pool) -> None:
    repo = DeliveredRefsRepo(test_pool)
    chat = next(_chat_ids)
    await repo.record(
        chat_id=chat,
        message_id=100,
        thread_id=7,
        kind=DeliveredKind.FILE,
        ref={"file_no": 1, "file_id": "f-1", "case_id": 5, "label": "analysis_form"},
    )
    await repo.record(
        chat_id=chat,
        message_id=101,
        thread_id=None,  # the General thread stores NULL (C4)
        kind=DeliveredKind.MANAGER_MSG,
        ref={"sender_id": 4001, "event_id": None},
    )
    found = await repo.get_many(chat, [100, 101])
    assert set(found) == {100, 101}
    assert found[100].kind is DeliveredKind.FILE
    assert found[100].ref["file_no"] == 1
    assert found[100].thread_id == 7
    assert found[101].kind is DeliveredKind.MANAGER_MSG
    assert found[101].thread_id is None


@_db_test
async def test_record_upsert_overwrites(test_pool: asyncpg.Pool) -> None:
    repo = DeliveredRefsRepo(test_pool)
    chat = next(_chat_ids)
    await repo.record(
        chat_id=chat,
        message_id=200,
        thread_id=7,
        kind=DeliveredKind.FILE,
        ref={"file_no": 1, "file_id": "f-old"},
    )
    # A rebuild re-writes the same (chat, message) — last write wins.
    await repo.record(
        chat_id=chat,
        message_id=200,
        thread_id=7,
        kind=DeliveredKind.FILE,
        ref={"file_no": 2, "file_id": "f-new"},
    )
    found = await repo.get_many(chat, [200])
    assert found[200].ref == {"file_no": 2, "file_id": "f-new"}


@_db_test
async def test_get_many_missing_ids_absent(test_pool: asyncpg.Pool) -> None:
    repo = DeliveredRefsRepo(test_pool)
    chat = next(_chat_ids)
    await repo.record(
        chat_id=chat,
        message_id=300,
        thread_id=None,
        kind=DeliveredKind.FILE,
        ref={},
    )
    found = await repo.get_many(chat, [300, 999])
    assert set(found) == {300}
    assert await repo.get_many(chat, []) == {}


@_db_test
async def test_recent_manager_senders_newest_first_distinct(
    test_pool: asyncpg.Pool,
) -> None:
    repo = DeliveredRefsRepo(test_pool)
    chat = next(_chat_ids)
    for mid, sender in ((400, 4001), (401, 4002), (402, 4001)):
        await repo.record(
            chat_id=chat,
            message_id=mid,
            thread_id=None,
            kind=DeliveredKind.MANAGER_MSG,
            ref={"sender_id": sender, "event_id": None},
        )
    # A FILE row never counts as a sender.
    await repo.record(
        chat_id=chat,
        message_id=403,
        thread_id=None,
        kind=DeliveredKind.FILE,
        ref={"file_id": "f-x"},
    )
    senders = await repo.recent_manager_senders(chat, None)
    assert senders == [4001, 4002]  # newest first, deduped


def test_reply_ref_suffix_file_with_and_without_no() -> None:
    with_no = DeliveredRef(
        chat_id=-1,
        message_id=1,
        thread_id=7,
        kind=DeliveredKind.FILE,
        ref={"file_no": 3, "label": "analysis_form"},
    )
    assert reply_ref_suffix(with_no) == "(reply to: file 3 — analysis_form)"
    without_no = DeliveredRef(
        chat_id=-1,
        message_id=2,
        thread_id=None,
        kind=DeliveredKind.FILE,
        ref={"file_no": None, "label": "ultrasound_video"},
    )
    assert reply_ref_suffix(without_no) == "(reply to: file — ultrasound_video)"
    no_label = DeliveredRef(
        chat_id=-1,
        message_id=3,
        thread_id=None,
        kind=DeliveredKind.FILE,
        ref={"file_no": 4},
    )
    assert reply_ref_suffix(no_label) == "(reply to: file 4 — file)"
    manager_msg = DeliveredRef(
        chat_id=-1,
        message_id=4,
        thread_id=None,
        kind=DeliveredKind.MANAGER_MSG,
        ref={"sender_id": 1},
    )
    assert reply_ref_suffix(manager_msg) is None


async def test_record_delivered_ref_degrades_on_db_error() -> None:
    # C15: a lost ref row only costs the reply-resolution fallback — the
    # delivery itself must never break on a DB failure.
    repo = AsyncMock(spec=DeliveredRefsRepo)
    repo.record.side_effect = asyncpg.PostgresError("boom")
    with structlog.testing.capture_logs() as logs:
        await record_delivered_ref(
            repo,
            chat_id=-1,
            message_id=5,
            thread_id=None,
            kind=DeliveredKind.FILE,
            ref={},
            case_id=9,
        )
    assert any(e["event"] == "delivered_ref_record_failed" for e in logs)


# --- f8b post-work test-quality: reply-suffix rule for ANY reply shape ------

_any_refs = st.builds(
    DeliveredRef,
    chat_id=st.just(-100),
    message_id=st.integers(min_value=1, max_value=50),
    thread_id=st.none() | st.integers(min_value=1, max_value=9),
    kind=st.sampled_from(DeliveredKind),
    ref=st.dictionaries(
        keys=st.sampled_from(["file_no", "label", "sender_id", "junk"]),
        values=st.one_of(
            st.none(), st.integers(min_value=0, max_value=99), st.text(max_size=8)
        ),
        max_size=3,
    ),
)


@settings(max_examples=100)
@given(
    reply_to=st.none() | st.integers(min_value=1, max_value=60),
    quote=st.none() | st.text(max_size=30),
    refs=st.lists(_any_refs, max_size=4),
)
def test_reply_line_suffix_total_and_rule(
    reply_to: int | None, quote: str | None, refs: list[DeliveredRef]
) -> None:
    resolved = {r.message_id: r for r in refs}
    suffix = reply_line_suffix(
        reply_to_message_id=reply_to, reply_quote=quote, resolved=resolved
    )
    ref = resolved.get(reply_to) if reply_to is not None else None
    if ref is not None and ref.kind is DeliveredKind.FILE:
        # A reply onto a bot-delivered FILE always resolves to the file form.
        assert suffix is not None and suffix.startswith("(reply to: file")
    elif quote:
        assert suffix == f"(reply to: «{quote}»)"
    else:
        assert suffix is None


@_db_test
async def test_latest_with_origin_picks_newest_origin_ref(
    test_pool: asyncpg.Pool,
) -> None:
    # f8c R4: latest_with_origin returns the newest manager_msg ref carrying an
    # `origin` (a doctor question delivered here), ignoring plain manager_msg refs.
    repo = DeliveredRefsRepo(test_pool)
    chat = next(_chat_ids)
    await repo.record(
        chat_id=chat,
        message_id=1,
        thread_id=None,
        kind=DeliveredKind.MANAGER_MSG,
        ref={"sender_id": 5, "event_id": None},  # plain — no origin
    )
    await repo.record(
        chat_id=chat,
        message_id=2,
        thread_id=None,
        kind=DeliveredKind.MANAGER_MSG,
        ref={
            "sender_id": 6,
            "event_id": None,
            "origin": {
                "pid": 7,
                "contact_id": 99,
                "case_id": 3,
                "duty": "donor_verdict",
                "doctor_group_id": -555,
            },
        },
    )
    found = await repo.latest_with_origin(chat, None)
    assert found is not None
    assert found.message_id == 2  # the origin-carrying one, not the plain latest
    assert found.ref["origin"]["pid"] == 7
    # a thread with no origin-carrying ref → None
    assert await repo.latest_with_origin(chat, 999) is None


@_db_test
async def test_latest_with_origin_none_when_only_plain_refs(
    test_pool: asyncpg.Pool,
) -> None:
    repo = DeliveredRefsRepo(test_pool)
    chat = next(_chat_ids)
    await repo.record(
        chat_id=chat,
        message_id=1,
        thread_id=None,
        kind=DeliveredKind.MANAGER_MSG,
        ref={"sender_id": 5, "event_id": None},
    )
    assert await repo.latest_with_origin(chat, None) is None


@_db_test
async def test_latest_manager_msg_at_returns_the_newest_of_the_thread(
    test_pool: asyncpg.Pool,
) -> None:
    """lab-one §4.1: half of the unanswered-exchange predicate — «the manager
    is waiting on the lab» is a MANAGER_MSG newer than the last confirmed
    relay."""
    repo = DeliveredRefsRepo(test_pool)
    chat = next(_chat_ids)
    for message_id in (10, 11):
        await repo.record(
            chat_id=chat,
            message_id=message_id,
            thread_id=7,
            kind=DeliveredKind.MANAGER_MSG,
            ref={"sender_id": 42, "send_id": 1},
        )
    # A FILE ref and another thread must not win.
    await repo.record(
        chat_id=chat,
        message_id=12,
        thread_id=7,
        kind=DeliveredKind.FILE,
        ref={"file_id": "f-1"},
    )
    await repo.record(
        chat_id=chat,
        message_id=13,
        thread_id=8,
        kind=DeliveredKind.MANAGER_MSG,
        ref={"sender_id": 42},
    )
    newest = await repo.latest_manager_msg_at(chat, 7)
    assert newest is not None
    rec = await test_pool.fetchrow(
        "SELECT created_at FROM call_bot.delivered_refs "
        "WHERE chat_id=$1 AND message_id=11",
        chat,
    )
    assert rec is not None
    assert newest == rec["created_at"]


@_db_test
async def test_latest_manager_msg_at_is_none_for_a_silent_thread(
    test_pool: asyncpg.Pool,
) -> None:
    repo = DeliveredRefsRepo(test_pool)
    assert await repo.latest_manager_msg_at(next(_chat_ids), 7) is None


@_db_test
async def test_manager_msg_ids_since_returns_only_the_unanswered_ones(
    test_pool: asyncpg.Pool,
) -> None:
    """lab-one §4.6: «which manager questions are still open» — the ids newer
    than the lab's last confirmed relay back."""
    repo = DeliveredRefsRepo(test_pool)
    chat = next(_chat_ids)
    await repo.record(
        chat_id=chat,
        message_id=10,
        thread_id=7,
        kind=DeliveredKind.MANAGER_MSG,
        ref={"sender_id": 1},
    )
    cut = await repo.latest_manager_msg_at(chat, 7)
    assert cut is not None
    await repo.record(
        chat_id=chat,
        message_id=11,
        thread_id=7,
        kind=DeliveredKind.MANAGER_MSG,
        ref={"sender_id": 1},
    )
    assert await repo.manager_msg_ids_since(chat, 7, cut) == [11]
    # None = nothing has been answered yet, so every question is still open.
    assert sorted(await repo.manager_msg_ids_since(chat, 7, None)) == [10, 11]


@_db_test
async def test_manager_msg_ids_since_ignores_other_kinds_and_threads(
    test_pool: asyncpg.Pool,
) -> None:
    repo = DeliveredRefsRepo(test_pool)
    chat = next(_chat_ids)
    await repo.record(
        chat_id=chat,
        message_id=20,
        thread_id=7,
        kind=DeliveredKind.FILE,
        ref={"file_id": "f"},
    )
    await repo.record(
        chat_id=chat,
        message_id=21,
        thread_id=8,
        kind=DeliveredKind.MANAGER_MSG,
        ref={"sender_id": 1},
    )
    assert await repo.manager_msg_ids_since(chat, 7, None) == []
