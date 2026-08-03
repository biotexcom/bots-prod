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
from pathlib import Path
from typing import Literal, get_args

import structlog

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
