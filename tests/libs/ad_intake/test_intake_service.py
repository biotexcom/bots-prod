"""Unit tests for IntakeService (mocked repo + conn)."""

from __future__ import annotations

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from unittest.mock import ANY, AsyncMock, MagicMock

import pytest

from libs.ad_intake import AdDedupMatch, Channel, IntakeService, ManagerSeat

_TG = Channel(
    source="telegram_ad", pool_flag_column="receives_ad_leads", icon_emoji_id="i"
)


def _make_repo(
    *,
    dedup: AdDedupMatch | None,
    pool_a: list[ManagerSeat],
    pool_b: list[ManagerSeat] | None = None,
    trashed_id: int | None = None,
) -> AsyncMock:
    repo = AsyncMock()
    conn = AsyncMock()

    @asynccontextmanager
    async def _acquire() -> AsyncIterator[AsyncMock]:
        yield conn

    # conn.transaction() is an async context manager
    tx = MagicMock()
    tx.__aenter__ = AsyncMock(return_value=None)
    tx.__aexit__ = AsyncMock(return_value=False)
    conn.transaction = MagicMock(return_value=tx)
    repo.acquire = MagicMock(side_effect=_acquire)
    repo.find_live_contact_by_phone_on_conn.return_value = dedup
    repo.find_trashed_contact_by_phone_on_conn.return_value = trashed_id
    repo.get_ad_receiver_seats_on_conn.return_value = pool_a
    repo.get_active_seats_on_conn.return_value = pool_b or []
    repo.create_ad_contact_on_conn.return_value = 555
    return repo


def _seat(tg: int, count: int = 0) -> ManagerSeat:
    return ManagerSeat(
        telegram_id=tg, pseudonym=f"P{tg}", last_assigned_at=None, assigned_count=count
    )


async def test_new_contact_created_and_named() -> None:
    repo = _make_repo(dedup=None, pool_a=[_seat(8001)])
    svc = IntakeService(repo)
    out = await svc.submit(
        channel=_TG,
        telegram_id=1,
        name="Гулнора",
        age=27,
        phone_e164="+998901112233",
        has_ad=True,
    )
    assert out.kind == "created"
    assert out.contact_id == 555
    assert out.manager_pseudonym == "P8001"
    repo.create_ad_contact_on_conn.assert_awaited_once()
    repo.replace_primary_phone_on_conn.assert_awaited_once()
    # phone stored as digits without '+'
    _, kwargs = repo.replace_primary_phone_on_conn.await_args
    assert kwargs["phone"] == "998901112233"


async def test_empty_pool_a_falls_back_to_pool_b() -> None:
    repo = _make_repo(dedup=None, pool_a=[], pool_b=[_seat(9002)])
    svc = IntakeService(repo)
    out = await svc.submit(
        channel=_TG,
        telegram_id=1,
        name="A",
        age=20,
        phone_e164="+998901112233",
        has_ad=True,
    )
    assert out.manager_pseudonym == "P9002"


async def test_zero_managers_creates_unassigned_generic() -> None:
    repo = _make_repo(dedup=None, pool_a=[], pool_b=[])
    svc = IntakeService(repo)
    out = await svc.submit(
        channel=_TG,
        telegram_id=1,
        name="A",
        age=20,
        phone_e164="+998901112233",
        has_ad=True,
    )
    assert out.kind == "created"
    assert out.manager_pseudonym is None
    _, kwargs = repo.create_ad_contact_on_conn.await_args
    assert kwargs["assigned_to"] is None


# Obzvon-stage statuses refresh the same row (no duplicate INSERT). 'assigned'
# is the regression guard: it is the status a freshly-created/refreshed ad
# contact carries, and it previously fell through to a duplicate create.
@pytest.mark.parametrize("status", ["new", "assigned", "called", "blocked"])
async def test_obzvon_stage_match_refreshes_same_row(status: str) -> None:
    repo = _make_repo(
        dedup=AdDedupMatch(contact_id=42, status=status, assigned_pseudonym=None),
        pool_a=[_seat(8001)],
    )
    svc = IntakeService(repo)
    out = await svc.submit(
        channel=_TG,
        telegram_id=1,
        name="A",
        age=20,
        phone_e164="+998901112233",
        has_ad=True,
    )
    assert out.kind == "refreshed"
    assert out.contact_id == 42
    assert out.manager_pseudonym == "P8001"
    # The picked seat's telegram_id AND the channel source must reach the write
    # (a mutation passing assigned_to=None or a wrong source would survive an
    # outcome-only assertion).
    repo.refresh_ad_contact_on_conn.assert_awaited_once_with(
        ANY, 42, source="telegram_ad", assigned_to=8001
    )
    repo.create_ad_contact_on_conn.assert_not_awaited()


async def test_obzvon_refresh_falls_back_to_pool_b() -> None:
    # The obzvon-refresh path also picks a seat via _pick_seat; when pool A
    # (ad-receivers) is empty it must fall back to pool B (all active), exactly
    # like the create path. Asserts the pool-B seat reaches the refresh write.
    repo = _make_repo(
        dedup=AdDedupMatch(contact_id=42, status="called", assigned_pseudonym=None),
        pool_a=[],
        pool_b=[_seat(9003)],
    )
    svc = IntakeService(repo)
    out = await svc.submit(
        channel=_TG,
        telegram_id=1,
        name="A",
        age=20,
        phone_e164="+998901112233",
        has_ad=True,
    )
    assert out.kind == "refreshed"
    assert out.manager_pseudonym == "P9003"
    repo.refresh_ad_contact_on_conn.assert_awaited_once_with(
        ANY, 42, source="telegram_ad", assigned_to=9003
    )


async def test_archived_match_creates_new_per_spec() -> None:
    # Business spec §6: a re-applying archived lead gets a brand-new заявка;
    # the closed archived row is left untouched (NOT refreshed).
    repo = _make_repo(
        dedup=AdDedupMatch(contact_id=42, status="archived", assigned_pseudonym=None),
        pool_a=[_seat(8001)],
    )
    svc = IntakeService(repo)
    out = await svc.submit(
        channel=_TG,
        telegram_id=1,
        name="A",
        age=20,
        phone_e164="+998901112233",
        has_ad=True,
    )
    assert out.kind == "created"
    assert out.contact_id == 555
    repo.create_ad_contact_on_conn.assert_awaited_once()
    repo.refresh_ad_contact_on_conn.assert_not_awaited()


@pytest.mark.parametrize("status", ["hot", "warm", "in_program"])
async def test_in_work_sets_source_only(status: str) -> None:
    repo = _make_repo(
        dedup=AdDedupMatch(contact_id=42, status=status, assigned_pseudonym="Дилноза"),
        pool_a=[_seat(8001)],
    )
    svc = IntakeService(repo)
    out = await svc.submit(
        channel=_TG,
        telegram_id=1,
        name="A",
        age=20,
        phone_e164="+998901112233",
        has_ad=True,
    )
    assert out.kind == "already_assigned"
    assert out.manager_pseudonym == "Дилноза"
    # The channel source must reach the write (kills a wrong-source mutant that
    # an outcome-only assertion would miss).
    repo.set_source_on_conn.assert_awaited_once_with(ANY, 42, source="telegram_ad")
    repo.refresh_ad_contact_on_conn.assert_not_awaited()
    repo.create_ad_contact_on_conn.assert_not_awaited()


# --- has_ad raise-signal matrix (umbrella §2.6 / §15 E4) ---------------------
async def test_obzvon_match_no_ad_is_skipped() -> None:
    repo = _make_repo(
        dedup=AdDedupMatch(contact_id=42, status="called", assigned_pseudonym=None),
        pool_a=[_seat(8001)],
    )
    svc = IntakeService(repo)
    out = await svc.submit(
        channel=_TG,
        telegram_id=1,
        name="A",
        age=20,
        phone_e164="+998901112233",
        has_ad=False,
    )
    assert out.kind == "skipped"
    assert out.contact_id == 42
    repo.refresh_ad_contact_on_conn.assert_not_awaited()
    repo.create_ad_contact_on_conn.assert_not_awaited()


async def test_archived_match_no_ad_is_skipped() -> None:
    repo = _make_repo(
        dedup=AdDedupMatch(contact_id=42, status="archived", assigned_pseudonym=None),
        pool_a=[_seat(8001)],
    )
    svc = IntakeService(repo)
    out = await svc.submit(
        channel=_TG,
        telegram_id=1,
        name="A",
        age=20,
        phone_e164="+998901112233",
        has_ad=False,
    )
    assert out.kind == "skipped"
    repo.create_ad_contact_on_conn.assert_not_awaited()


async def test_archived_match_with_ad_creates_new() -> None:
    repo = _make_repo(
        dedup=AdDedupMatch(contact_id=42, status="archived", assigned_pseudonym=None),
        pool_a=[_seat(8001)],
    )
    svc = IntakeService(repo)
    out = await svc.submit(
        channel=_TG,
        telegram_id=1,
        name="A",
        age=20,
        phone_e164="+998901112233",
        has_ad=True,
    )
    assert out.kind == "created"
    repo.create_ad_contact_on_conn.assert_awaited_once()


async def test_trash_match_with_ad_creates_new() -> None:
    repo = _make_repo(dedup=None, pool_a=[_seat(8001)], trashed_id=99)
    svc = IntakeService(repo)
    out = await svc.submit(
        channel=_TG,
        telegram_id=1,
        name="A",
        age=20,
        phone_e164="+998901112233",
        has_ad=True,
    )
    assert out.kind == "created"
    repo.create_ad_contact_on_conn.assert_awaited_once()


async def test_trash_match_no_ad_is_skipped() -> None:
    repo = _make_repo(dedup=None, pool_a=[_seat(8001)], trashed_id=99)
    svc = IntakeService(repo)
    out = await svc.submit(
        channel=_TG,
        telegram_id=1,
        name="A",
        age=20,
        phone_e164="+998901112233",
        has_ad=False,
    )
    assert out.kind == "skipped"
    assert out.contact_id == 99
    repo.create_ad_contact_on_conn.assert_not_awaited()


async def test_no_match_creates_regardless_of_has_ad() -> None:
    repo = _make_repo(dedup=None, pool_a=[_seat(8001)], trashed_id=None)
    svc = IntakeService(repo)
    out = await svc.submit(
        channel=_TG,
        telegram_id=1,
        name="A",
        age=20,
        phone_e164="+998901112233",
        has_ad=False,
    )
    assert out.kind == "created"  # brand-new phone always enters


async def test_submit_takes_advisory_lock_before_reading_state() -> None:
    # The cap is only safe under concurrency if count→assign is serialized: the
    # advisory xact-lock MUST be taken as the first repo call inside the
    # transaction, before find_live / seat reads. A refactor that drops or
    # reorders the lock would leave this deterministic guard red (the real-DB
    # concurrency test alone is timing-sensitive and could pass by luck).
    repo = _make_repo(dedup=None, pool_a=[_seat(8001)])
    svc = IntakeService(repo)
    await svc.submit(
        channel=_TG,
        telegram_id=1,
        name=None,
        age=None,
        phone_e164="+998901112233",
        has_ad=True,
    )
    repo.lock_ad_assignment_on_conn.assert_awaited_once()
    names = [c[0] for c in repo.mock_calls]
    lock_i = names.index("lock_ad_assignment_on_conn")
    find_i = names.index("find_live_contact_by_phone_on_conn")
    seats_i = names.index("get_ad_receiver_seats_on_conn")
    assert lock_i < find_i < seats_i, f"lock must come first, got {names}"


async def test_create_accepts_null_name_and_age() -> None:
    repo = _make_repo(dedup=None, pool_a=[_seat(8001)])
    svc = IntakeService(repo)
    out = await svc.submit(
        channel=_TG,
        telegram_id=None,
        name=None,
        age=None,
        phone_e164="+998901112233",
        has_ad=True,
    )
    assert out.kind == "created"
    _, kwargs = repo.create_ad_contact_on_conn.await_args
    assert kwargs["name"] is None
    assert kwargs["age"] is None
