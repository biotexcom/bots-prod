"""Run lock, doors read, owner-claim interlock (M5, Clarify 9)."""

from __future__ import annotations

import subprocess
from pathlib import Path

import asyncpg
import pytest

from tooling.selfheal.db.migrate import run_selfheal_migrations
from tooling.selfheal.engine.interlocks import (
    RunLockHeldError,
    doors_open,
    owner_claim_state,
    run_lock,
)
from tooling.selfheal.store import SelfhealStore

_CLAIM_STATES = {"none", "mine", "foreign-live", "stale", "unknown"}


def test_run_lock_is_exclusive_and_releases(tmp_path: Path) -> None:
    lock_path = tmp_path / "conductor.lock"
    with run_lock(lock_path), pytest.raises(RunLockHeldError), run_lock(lock_path):
        pass  # pragma: no cover — the second acquire must not enter
    # released on exit — a later run acquires it again
    with run_lock(lock_path):
        pass


async def test_doors_open_reads_machine_state(selfheal_pool: asyncpg.Pool) -> None:
    await run_selfheal_migrations(selfheal_pool)
    store = SelfhealStore(selfheal_pool)
    assert await doors_open(store) is False  # unset key is never "open"

    await store.set_state("doors", "closed", reason="test", changed_by="test")
    assert await doors_open(store) is False

    await store.set_state("doors", "open", reason="test", changed_by="test")
    assert await doors_open(store) is True


def test_owner_claim_state_is_unknown_without_the_lib(tmp_path: Path) -> None:
    subprocess.run(
        ["git", "init", "-q", "-b", "master", str(tmp_path)],
        check=True,
        capture_output=True,
    )
    assert owner_claim_state(tmp_path) == "unknown"


def test_owner_claim_state_against_the_real_checkout_never_raises() -> None:
    state = owner_claim_state(Path(__file__).resolve().parents[4])
    assert state in _CLAIM_STATES
