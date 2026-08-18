"""The three things that must be true before the repair loop may run.

1. RUN LOCK — one conductor at a time (`fcntl.flock`, the same mechanism the
   retro script already uses via `flock -n 9`).
2. DOORS — the circuit breaker. Closed means journal-only: zero fixers
   (D27.1/D27.2). Reopening is the owner's alone.
3. OWNER CLAIM — the owner's own session owns the checkout (M5). Only
   `foreign-live` blocks; `unknown` is degraded visibility, never a stop
   (Clarify 9).
"""

from __future__ import annotations

import fcntl
import subprocess
from collections.abc import Iterator
from contextlib import contextmanager
from datetime import UTC, datetime, time, timedelta
from pathlib import Path
from typing import Literal, get_args

import structlog

from libs.core.timezone import KYIV
from tooling.selfheal.store import SelfhealStore

logger = structlog.get_logger(__name__)

DEFAULT_LOCK_PATH = Path("/tmp/selfheal-conductor.lock")
_CLAIM_LIB = ".claude/hooks/lib-checkout-claim.sh"
_CLAIM_SESSION_ID = "selfheal-conductor"

# The four states lib-checkout-claim.sh::claim_state echoes, plus our own
# `unknown` for "could not ask" — only `foreign-live` blocks the repair loop.
ClaimState = Literal["none", "mine", "foreign-live", "stale", "unknown"]


class RunLockHeldError(RuntimeError):
    """Another conductor already holds the run lock."""


@contextmanager
def run_lock(lock_path: Path = DEFAULT_LOCK_PATH) -> Iterator[None]:
    """Hold the exclusive run lock, or refuse to start."""
    handle = lock_path.open("a")
    try:
        try:
            fcntl.flock(handle.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError as exc:
            raise RunLockHeldError(f"run lock held: {lock_path}") from exc
        logger.info("run_lock_acquired", lock_path=str(lock_path))
        try:
            yield
        finally:
            fcntl.flock(handle.fileno(), fcntl.LOCK_UN)
            logger.info("run_lock_released", lock_path=str(lock_path))
    finally:
        handle.close()


#: `state` key holding how many runs still land on a trial branch, and its
#: seed value — the owner spends it by saying ok (D27.2).
TRIAL_RUNS_LEFT_KEY = "trial_runs_left"
TRIAL_RUNS = 2

#: Seeded once when a key is absent; the owner edits values by hand
#: afterwards. Prod brains and memory stay shut (design §4.5). The GLOBAL
#: `doors` breaker is not one of these keys: it is the master switch that
#: short-circuits all of them, and reopening it stays the owner's alone.
DEFAULT_DOORS: dict[str, str] = {
    "door_brain": "closed",
    "door_memory": "closed",
    "door_claude_md": "open",
    "door_rule": "open",
    "door_skill": "open",
    "door_command": "open",
    "door_hook": "open",
    "door_package": "open",
    # Machine-auxiliary tooling (owner 2026-08-03); tooling/selfheal/** never
    # even enters the registry — the seeder excludes the machine's own body.
    "door_tool": "open",
}

#: One `state` key per artifact class — the closed set `door_key_for` may
#: emit. Mirrored from `DEFAULT_DOORS` (never a second hand-typed list) so
#: the two can never drift apart.
DOOR_KEYS: tuple[str, ...] = tuple(DEFAULT_DOORS)


async def doors_open(store: SelfhealStore) -> bool:
    """True only when `state.doors` is explicitly 'open' (fail-closed)."""
    return await store.get_state("doors") == "open"


def door_key_for(kind: str | None, world: str | None) -> str | None:
    """The state key gating one artifact class; None when there is no door.

    Keyed on (kind, world), never kind alone (plan C3): the estate seeds PROD
    rules and PROD skills under the DEV kinds, so a kind-only map would open
    the prod brain bundle through `door_rule`/`door_skill` — the exact thing
    the design forbids. No key => fail-closed at the queue.
    """
    if kind is None:
        return None
    if world == "prod":
        return "door_brain"  # the whole prod bundle — closed until D16 probe banks
    if kind == "brain":
        return "door_claude_md"  # the dev brain IS root CLAUDE.md
    key = f"door_{kind}"
    return key if key in DOOR_KEYS else None


async def load_door_map(store: SelfhealStore) -> dict[str, str]:
    """Read every per-kind door, defaulting an unset key to its seed value."""
    doors = dict(DEFAULT_DOORS)
    for key in DOOR_KEYS:
        value = await store.get_state(key)
        if value is not None:
            doors[key] = value
    return doors


#: `state` key holding WHEN a deferred run last armed a retry (ISO, UTC). Its
#: ABSENCE is the meaningful value: no retry is armed (any run that reaches the
#: repair loop clears it).
RETRY_SCHEDULED_AT_KEY = "retry_scheduled_at"
#: At most one armed retry per window — the weekly timer is the backstop, so a
#: defer→retry→defer chain must not be able to run away.
RETRY_WINDOW_HOURS = 48
#: Never schedule for "in a moment": the environment needs time to recover.
RETRY_MIN_LEAD_HOURS = 2
#: Deep night in Kyiv, the same hour the weekly timer fires (timezone.md).
RETRY_HOUR_KYIV = 3
#: Deferrals that clear on their own, in minutes. The checkout lock is held
#: by another live session and released when that session moves on; nothing
#: about it improves by waiting until morning.
_MINUTES_NOT_NIGHT = frozenset({"owner_claim_live"})

#: Long enough that a session finishing a commit is not raced, short enough
#: that the run still happens today.
_TRANSIENT_RETRY_MINUTES = 15

_RETRY_SERVICE = "selfheal-saturday.service"
_SYSTEMD_RUN_TIMEOUT_S = 30


def next_retry_at(now: datetime, *, reason: str = "") -> datetime:
    """When to try again — the delay follows the CAUSE, not one fixed hour.

    Two of the three deferral reasons genuinely want deep night: a dead
    environment needs a person, and a rate limit needs its window to refresh.
    The third does not. `owner_claim_live` means another session is holding
    the checkout and will let go in minutes; sending that to 03:00 costs a day
    for a lock measured in minutes (live, 2026-08-18 — only a watching human
    kept the work from sliding to the next night).
    """
    if reason in _MINUTES_NOT_NIGHT:
        return now + timedelta(minutes=_TRANSIENT_RETRY_MINUTES)
    local = now.astimezone(KYIV)
    lead = local + timedelta(hours=RETRY_MIN_LEAD_HOURS)
    day = local.date()
    candidate = datetime.combine(day, time(hour=RETRY_HOUR_KYIV), tzinfo=KYIV)
    while candidate < lead:
        day += timedelta(days=1)
        candidate = datetime.combine(day, time(hour=RETRY_HOUR_KYIV), tzinfo=KYIV)
    return candidate


def may_schedule_retry(last_iso: str | None, now: datetime) -> bool:
    """True when no retry was armed inside the trailing window.

    Fail-OPEN on an unreadable stamp: the weekly timer already bounds the
    damage of one extra retry, while a junk value read as "already armed"
    would disarm every future retry silently.
    """
    if not last_iso:
        return True
    try:
        last = datetime.fromisoformat(last_iso)
    except ValueError:
        logger.warning("retry_stamp_unreadable", value=last_iso[:50])
        return True
    if last.tzinfo is None:
        last = last.replace(tzinfo=UTC)
    return now - last >= timedelta(hours=RETRY_WINDOW_HOURS)


def schedule_retry(run_id: int, when: datetime) -> bool:
    """Arm a transient systemd timer for `when`; False when systemd refused.

    The calendar stamp carries its ZONE: a naive stamp resolves to the system
    zone (proven live 2026-08-11 — 03:00 UTC instead of 03:00 Kyiv, three
    hours late). The zone name comes from the one clock module, never typed
    twice (`.claude/rules/timezone.md` CRITICAL 4).
    """
    unit = f"selfheal-retry-r{run_id}"
    argv = [
        "systemd-run",
        f"--on-calendar={when:%Y-%m-%d %H:%M:%S} {KYIV.key}",
        f"--unit={unit}",
        "systemctl",
        "start",
        _RETRY_SERVICE,
    ]
    try:
        result = subprocess.run(
            argv,
            capture_output=True,
            text=True,
            check=False,
            timeout=_SYSTEMD_RUN_TIMEOUT_S,
        )
    except (OSError, subprocess.SubprocessError) as exc:
        # No systemd, no timer — the weekly one still fires. Never kill a run
        # over its own retry (the `revert_landed` precedent).
        logger.warning("retry_schedule_failed", unit=unit, detail=str(exc))
        return False
    if result.returncode != 0:
        logger.warning(
            "retry_schedule_failed",
            unit=unit,
            returncode=result.returncode,
            stderr=result.stderr[:300],
        )
        return False
    logger.info("retry_scheduled", unit=unit, at=when.isoformat())
    return True


def owner_claim_state(repo_root: Path) -> ClaimState:
    """Ask the installed claim lib who owns the checkout right now.

    Returns one of `none|mine|foreign-live|stale`, or `unknown` when the lib
    cannot be consulted OR answers something we do not recognise — degraded
    visibility is journaled, never a stop.
    """
    lib = repo_root / _CLAIM_LIB
    if not lib.is_file():
        logger.info("owner_claim_lib_missing", repo_root=str(repo_root))
        return "unknown"
    # Paths ride as POSITIONAL args ($1/$2/$3), never spliced into the script
    # text — the same argv discipline every other subprocess call here keeps.
    script = (
        'source "$1" && claim_state "$(git -C "$2" rev-parse --absolute-git-dir)" "$3"'
    )
    result = subprocess.run(
        [
            "bash",
            "-c",
            script,
            "claim-probe",
            str(lib),
            str(repo_root),
            _CLAIM_SESSION_ID,
        ],
        capture_output=True,
        text=True,
        check=False,
    )
    state = result.stdout.strip()
    if result.returncode != 0 or state not in get_args(ClaimState):
        logger.warning(
            "owner_claim_unreadable",
            returncode=result.returncode,
            answer=state[:100],
            stderr=result.stderr[:300],
        )
        return "unknown"
    logger.info("owner_claim_state", state=state)
    return state  # type: ignore[return-value]
