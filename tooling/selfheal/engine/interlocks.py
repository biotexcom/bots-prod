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


async def doors_open(store: SelfhealStore) -> bool:
    """True only when `state.doors` is explicitly 'open' (fail-closed)."""
    return await store.get_state("doors") == "open"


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
    script = (
        f'source "{lib}" && '
        f'claim_state "$(git -C "{repo_root}" rev-parse --absolute-git-dir)" '
        f"{_CLAIM_SESSION_ID}"
    )
    result = subprocess.run(
        ["bash", "-c", script], capture_output=True, text=True, check=False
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
