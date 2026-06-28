"""Disk-hygiene safety net for the local Bot API server's downloads. The local
server downloads EVERY file (photo / PDF / video) to its work dir and NEVER
auto-deletes; the per-file `finally` in LabIntakeService removes each processed
copy, and this periodic sweep prunes orphans a crash mid-flight or a dead-lettered
queue row leaves behind, so a capped volume never fills. Filesystem only — no
Telegram/DB. Safe to delete anything: the durable handle is `file_id` in the DB,
re-fetched on demand via getFile."""

from __future__ import annotations

import asyncio
from pathlib import Path

import structlog

logger = structlog.get_logger(__name__)

ORPHAN_AGE_S = 3600


def prune_orphan_files(
    root: Path, *, now_ts: float, max_age_s: int = ORPHAN_AGE_S
) -> int:
    """Delete EVERY file under `root` older than `max_age_s` (all types — the local
    server stores photo/PDF/video alike). Per-file OSError is isolated (one failure
    never aborts the sweep). The age threshold protects in-flight files the server
    just wrote but we have not processed yet. Returns the count deleted."""
    if not root.exists():
        return 0
    deleted = 0
    failed = 0
    for path in root.rglob("*"):
        if not path.is_file():
            continue
        try:
            stale = now_ts - path.stat().st_mtime > max_age_s
        except OSError:
            continue  # vanished between rglob and stat — genuinely ignorable
        if not stale:
            continue
        try:
            path.unlink(missing_ok=True)
            deleted += 1
        except OSError as exc:
            # Not FileNotFound (missing_ok absorbs that): a real problem such as a
            # bot-api-uid ≠ app-uid permission error would otherwise leave the
            # capped volume filling with no trace. Per-file detail at WARNING.
            failed += 1
            logger.warning(
                "lab_orphan_sweep_unlink_failed", path=str(path), error=str(exc)
            )
    if failed:
        # One ERROR per run (not per file — a uid mismatch fails EVERY orphan and
        # would flood the topic) so a persistent permission/mount misconfig reaches
        # the error topic (ERROR+) before the capped volume fills (error-handling §3).
        logger.error("lab_orphan_sweep_unlink_failures", failed=failed)
    return deleted


async def run_orphan_sweep_once(*, root: Path) -> None:
    from libs.common.timezone import now_tashkent

    logger.info("lab_orphan_sweep_started")
    now_ts = now_tashkent().timestamp()
    # Offload the (potentially large) directory walk off the event loop — this runs
    # from a periodic ScheduledJob; a sync rglob/unlink must not stall other tasks.
    deleted = await asyncio.to_thread(prune_orphan_files, root, now_ts=now_ts)
    logger.info("lab_orphan_sweep_completed", deleted=deleted)
