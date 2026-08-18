"""Run lock, doors read, owner-claim interlock (M5, Clarify 9)."""

from __future__ import annotations

import subprocess
from datetime import UTC, datetime, timedelta
from pathlib import Path

import asyncpg
import pytest

from libs.core.timezone import KYIV
from tooling.selfheal.db.migrate import run_selfheal_migrations
from tooling.selfheal.engine.interlocks import (
    DEFAULT_DOORS,
    DOOR_KEYS,
    RETRY_HOUR_KYIV,
    RunLockHeldError,
    door_key_for,
    doors_open,
    load_door_map,
    may_schedule_retry,
    next_retry_at,
    owner_claim_state,
    run_lock,
    schedule_retry,
)
from tooling.selfheal.store import SelfhealStore

_CLAIM_STATES = {"none", "mine", "foreign-live", "stale", "unknown"}
#: Patched as a STRING: the module's `subprocess` import is not part of
#: its public surface, and mypy rightly refuses to read it as one.
_SUBPROCESS_RUN = "tooling.selfheal.engine.interlocks.subprocess.run"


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


@pytest.mark.parametrize(
    ("hour", "minute", "expected_day"),
    [
        (1, 0, 12),  # 01:00 -> today 03:00 is exactly two hours ahead
        (2, 30, 13),  # 02:30 -> today 03:00 is too close; go to tomorrow
        (20, 0, 13),  # evening -> tomorrow 03:00
    ],
)
def test_next_retry_at_is_the_next_kyiv_three_am_two_hours_ahead(
    hour: int, minute: int, expected_day: int
) -> None:
    now = datetime(2026, 8, 12, hour, minute, tzinfo=KYIV)

    when = next_retry_at(now)

    assert (when.hour, when.minute) == (3, 0)
    assert when.day == expected_day
    assert when.tzinfo is KYIV


@pytest.mark.parametrize(
    ("age_hours", "may"),
    [(None, True), (47, False), (49, True)],
)
def test_may_schedule_retry_caps_one_per_48h(age_hours: int | None, may: bool) -> None:
    now = datetime(2026, 8, 12, 12, tzinfo=UTC)
    last = None if age_hours is None else (now - timedelta(hours=age_hours)).isoformat()

    assert may_schedule_retry(last, now) is may


def test_a_junk_retry_stamp_never_disarms_the_retry_forever() -> None:
    # Fail-OPEN on purpose: the weekly timer is the backstop, but a junk key
    # that read as "already armed" would silently kill every future retry.
    assert may_schedule_retry("not-a-timestamp", datetime(2026, 8, 12, tzinfo=UTC))


def test_schedule_retry_builds_the_zone_qualified_calendar_argument(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    recorded: list[list[str]] = []

    def _record(argv: list[str], **_kwargs: object) -> subprocess.CompletedProcess[str]:
        recorded.append(argv)
        return subprocess.CompletedProcess(argv, 0, "", "")

    monkeypatch.setattr(_SUBPROCESS_RUN, _record)

    armed = schedule_retry(42, datetime(2026, 8, 12, 3, tzinfo=KYIV))

    assert armed is True
    argv = recorded[0]
    # A NAIVE stamp resolves to the SYSTEM zone (proven live at Plan: 03:00
    # UTC, three hours late) — the zone must ride in the argument itself.
    assert "--on-calendar=2026-08-12 03:00:00 Europe/Kyiv" in argv
    assert "--unit=selfheal-retry-r42" in argv
    assert argv[-3:] == ["systemctl", "start", "selfheal-saturday.service"]


def test_a_refused_systemd_run_reports_false(monkeypatch: pytest.MonkeyPatch) -> None:
    def _refuse(argv: list[str], **_kwargs: object) -> subprocess.CompletedProcess[str]:
        return subprocess.CompletedProcess(argv, 1, "", "unit already exists")

    monkeypatch.setattr(_SUBPROCESS_RUN, _refuse)

    assert schedule_retry(42, datetime(2026, 8, 12, 3, tzinfo=KYIV)) is False


def test_a_missing_systemd_run_never_kills_the_run(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def _missing(
        _argv: list[str], **_kwargs: object
    ) -> subprocess.CompletedProcess[str]:
        raise FileNotFoundError("systemd-run")

    monkeypatch.setattr(_SUBPROCESS_RUN, _missing)

    assert schedule_retry(42, datetime(2026, 8, 12, 3, tzinfo=KYIV)) is False


def test_a_busy_checkout_retries_in_minutes_not_at_the_next_deep_night() -> None:
    """A transient lock must not cost a day.

    Every deferral used to be sent to the same 03:00 Kyiv slot, which is right
    for the two that need it — a dead environment needs a person, and a rate
    limit needs its window to refresh. `owner_claim_live` is neither: another
    session is holding the checkout and lets go in minutes. On 2026-08-18 that
    sent a run to the following night, and only a watching human noticed.
    Retry timing follows the CAUSE, the way any retry policy that survives
    contact with production does.
    """
    now = datetime(2026, 8, 18, 14, 6, tzinfo=UTC)

    busy = next_retry_at(now, reason="owner_claim_live")
    dead = next_retry_at(now, reason="preflight_dead")
    limited = next_retry_at(now, reason="preflight_rate_limited")

    assert timedelta(minutes=10) <= busy - now <= timedelta(minutes=30)
    for deep_night in (dead, limited):
        assert deep_night.astimezone(KYIV).hour == RETRY_HOUR_KYIV
        assert deep_night - now > timedelta(hours=2)
