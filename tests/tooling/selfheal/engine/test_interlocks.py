"""Run lock, doors read, owner-claim interlock (M5, Clarify 9)."""

from __future__ import annotations

import subprocess
from pathlib import Path

import asyncpg
import pytest

from tooling.selfheal.db.migrate import run_selfheal_migrations
from tooling.selfheal.engine.interlocks import (
    DEFAULT_DOORS,
    DOOR_KEYS,
    RunLockHeldError,
    door_key_for,
    doors_open,
    load_door_map,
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


@pytest.mark.parametrize(
    ("kind", "world", "expected"),
    [
        ("brain", "prod", "door_brain"),
        ("rule", "prod", "door_brain"),  # prod bundle, NOT door_rule
        ("skill", "prod", "door_brain"),
        ("brain", "dev", "door_claude_md"),  # the dev brain IS root CLAUDE.md
        ("rule", "dev", "door_rule"),
        ("skill", "dev", "door_skill"),
        ("command", "dev", "door_command"),
        ("hook", "dev", "door_hook"),
        ("package", "dev", "door_package"),
        ("memory", "dev", "door_memory"),
        ("tool", "dev", "door_tool"),
        ("tool", "prod", "door_brain"),  # prod bundle wins for every kind
    ],
)
def test_door_key_for_maps_kind_and_world(kind: str, world: str, expected: str) -> None:
    assert door_key_for(kind, world) == expected


def test_every_door_key_the_mapper_can_emit_is_declared() -> None:
    """DOOR_KEYS is the closed set the doors table mirrors (T20 locks it)."""
    emitted = {
        door_key_for(kind, world)
        for kind in (
            "brain",
            "rule",
            "skill",
            "command",
            "hook",
            "package",
            "memory",
            "tool",
        )
        for world in ("dev", "prod")
    }
    assert emitted <= set(DOOR_KEYS)
    assert set(DEFAULT_DOORS) == set(DOOR_KEYS)


def test_an_unknown_kind_has_no_door() -> None:
    """No door key => fail-closed at the queue, never a silent pass."""
    assert door_key_for(None, "dev") is None
    assert door_key_for("settings", "dev") is None


async def test_load_door_map_falls_back_to_the_defaults(
    selfheal_pool: asyncpg.Pool,
) -> None:
    await run_selfheal_migrations(selfheal_pool)
    store = SelfhealStore(selfheal_pool)
    await store.set_state("door_hook", "closed", reason="t", changed_by="t")

    doors = await load_door_map(store)

    assert doors["door_hook"] == "closed"
    # prod brains are closed by default and no row was written for them
    assert doors["door_brain"] == "closed"
    assert doors["door_rule"] == "open"
