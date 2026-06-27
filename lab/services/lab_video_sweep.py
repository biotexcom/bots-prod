"""Disk-hygiene safety net for LAB2b video intake. The per-file `finally`
(LabIntakeService) deletes the shared-volume video on each run; this periodic
sweep prunes orphans left by a crash mid-flight or a dead-lettered queue row, so
a capped shared volume never fills. Filesystem only — no Telegram/DB."""

from __future__ import annotations

from pathlib import Path

import structlog

logger = structlog.get_logger(__name__)

VIDEO_ORPHAN_AGE_S = 3600
_VIDEO_SUFFIXES = {".mp4", ".mov", ".mkv", ".webm", ".bin"}


def prune_orphan_videos(
    root: Path, *, now_ts: float, max_age_s: int = VIDEO_ORPHAN_AGE_S
) -> int:
    """Delete video files under `root` older than `max_age_s`. Per-file OSError is
    isolated (one failure never aborts the sweep). Returns the count deleted."""
    if not root.exists():
        return 0
    deleted = 0
    for path in root.rglob("*"):
        if not path.is_file() or path.suffix.lower() not in _VIDEO_SUFFIXES:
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
            # capped volume filling with no trace. Surface it.
            logger.warning(
                "lab_video_sweep_unlink_failed", path=str(path), error=str(exc)
            )
    return deleted


async def run_video_sweep_once(*, root: Path) -> None:
    from libs.common.timezone import now_tashkent

    logger.info("lab_video_sweep_started")
    deleted = prune_orphan_videos(root, now_ts=now_tashkent().timestamp())
    logger.info("lab_video_sweep_completed", deleted=deleted)
