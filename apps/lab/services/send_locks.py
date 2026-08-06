"""Per-send serialization locks — shared by EVERY path that runs `intake_file`.

Moved out of `intake_batch` at lab-dob Post-work (reviewer finding): the queue
poller's retry used to call `intake_file` with NO lock, so a retry could
interleave with a live burst flush of the same send — and the once-per-pack
mix-up dedup is a plain read-then-write over the FSM stash, so two interleaved
writers could ask one send its question TWICE, or drop a freshly-stashed entry.
One registry, three callers: the burst flush, the disarmed resubmit, the
poller's full-intake retry. Process-local on purpose — the app runs one worker
(`main.md` §Single process), so an asyncio lock IS the serialization.
"""

from __future__ import annotations

import asyncio

_MAX_TRACKED_SENDS = 1024
_SEND_LOCKS: dict[int, asyncio.Lock] = {}


def send_lock(send_id: int) -> asyncio.Lock:
    """The send's lock, created on first use and bounded by idle eviction."""
    lock = _SEND_LOCKS.get(send_id)
    if lock is None:
        _evict_oldest_idle()
        lock = _SEND_LOCKS[send_id] = asyncio.Lock()
    return lock


def _evict_oldest_idle() -> None:
    """Bound the tracking dict: drop the oldest UNLOCKED lock when at the cap.
    Only idle entries are evicted, so an in-flight lock is never split."""
    while len(_SEND_LOCKS) >= _MAX_TRACKED_SENDS:
        for sid, held in _SEND_LOCKS.items():
            if not held.locked():
                del _SEND_LOCKS[sid]
                break
        else:
            return  # everything is locked (pathological) — do not force-evict
