"""Keep the evidence alive: session records + a weekly DB dump (design §H).

The CLI deletes session files past `cleanupPeriodDays` (30 by default), so a
repair that is still OPEN when its transcript ages out loses the evidence it
was raised from. This module copies those transcripts into `backups/records/`
BEFORE that happens, and takes a gzipped `pg_dump` of the selfheal DB with a
small retention window.

Everything here is FAIL-SOFT: the close-out runs after `finish_run`, so a
failed copy or dump must never corrupt an already-closed run row.
"""

from __future__ import annotations

import gzip
import shutil
import subprocess
from datetime import datetime
from pathlib import Path
from urllib.parse import urlsplit, urlunsplit

import asyncpg
import structlog

from tooling.selfheal.store import SelfhealStore

logger = structlog.get_logger(__name__)

#: How many weekly dumps to keep (engineering default — Owner report 🟡).
DEFAULT_KEEP_DUMPS = 8

_DUMP_TIMEOUT_S = 300

# Only UNFINISHED repairs need their evidence preserved: a fixed row has
# already been judged, and its transcript may age out freely. `shadowing` is
# unfinished BY DEFINITION — the candidate rides for ~2 weeks before the
# enforce swap, and a disagreement sends a diagnosing fixer back to the
# transcript (selfheal-hook-shadow §4.9).
_UNFINISHED_WITH_TRANSCRIPT = """\
SELECT id, source_session ->> 'transcript_path' AS transcript_path,
       source_session ->> 'session_id' AS session_id,
       meta ->> 'archived_path' AS archived_path
FROM repairs
WHERE status IN ('open', 'waiting', 'proposal', 'shadowing')
  AND source_session ->> 'transcript_path' IS NOT NULL
ORDER BY id
"""


async def archive_open_repair_records(
    pool: asyncpg.Pool,
    store: SelfhealStore,
    *,
    projects_dir: Path,
    backups_dir: Path,
) -> int:
    """Copy every unfinished repair's transcript into the archive; count copies."""
    rows = await pool.fetch(_UNFINISHED_WITH_TRANSCRIPT)
    if not rows:
        return 0
    records_dir = backups_dir / "records"
    try:
        records_dir.mkdir(parents=True, exist_ok=True)
    except OSError as exc:
        logger.warning("archive_dir_unwritable", path=str(records_dir), error=str(exc))
        return 0

    copied = 0
    for row in rows:
        if row["archived_path"]:
            continue
        source = Path(row["transcript_path"])
        if not source.is_absolute():
            source = projects_dir / source
        name = row["session_id"] or source.stem
        target = records_dir / f"{name}.jsonl"
        if target.exists():
            continue
        try:
            shutil.copy2(source, target)
        except OSError as exc:
            # A vanished transcript is the very race this guards against —
            # it is a warning, never a failure.
            logger.warning(
                "archive_source_missing",
                repair_id=row["id"],
                source=str(source),
                error=str(exc),
            )
            continue
        await store.merge_repair_meta(row["id"], {"archived_path": str(target)})
        copied += 1
        logger.info("record_archived", repair_id=row["id"], target=str(target))

    logger.info("records_archived", copied=copied, candidates=len(rows))
    return copied


def _target_dsn(dsn: str | None, database: str) -> str:
    """Point a connection string at `database`; bare name when there is none."""
    if dsn is None:
        return database
    parsed = urlsplit(dsn)
    return urlunsplit(parsed._replace(path=f"/{database}"))


def dump_selfheal_db(
    *,
    backups_dir: Path,
    database: str = "selfheal",
    now: datetime,
    dsn: str | None = None,
    pg_dump_bin: str = "pg_dump",
) -> Path | None:
    """Write `backups/selfheal-<date>.sql.gz`; None (plus a warning) on failure."""
    target = backups_dir / f"selfheal-{now.date().isoformat()}.sql.gz"
    try:
        backups_dir.mkdir(parents=True, exist_ok=True)
    except OSError as exc:
        logger.warning("db_dump_dir_unwritable", path=str(backups_dir), error=str(exc))
        return None
    try:
        proc = subprocess.run(
            [pg_dump_bin, "-d", _target_dsn(dsn, database)],
            capture_output=True,
            timeout=_DUMP_TIMEOUT_S,
            check=False,
        )
    except (OSError, subprocess.SubprocessError) as exc:
        logger.warning("db_dump_failed", database=database, error=str(exc))
        return None
    if proc.returncode != 0:
        logger.warning(
            "db_dump_failed",
            database=database,
            returncode=proc.returncode,
            stderr=proc.stderr.decode("utf-8", errors="replace")[:500],
        )
        return None
    try:
        with gzip.open(target, "wb") as handle:
            handle.write(proc.stdout)
    except OSError as exc:
        logger.warning("db_dump_unwritable", path=str(target), error=str(exc))
        return None
    logger.info("db_dumped", path=str(target), bytes=len(proc.stdout))
    return target


def prune_dumps(backups_dir: Path, *, keep: int = DEFAULT_KEEP_DUMPS) -> int:
    """Keep the newest `keep` dumps by name (dates sort); return how many died."""
    try:
        dumps = sorted(backups_dir.glob("selfheal-*.sql.gz"))
    except OSError as exc:
        logger.warning("dump_prune_failed", path=str(backups_dir), error=str(exc))
        return 0
    removed = 0
    for stale in dumps[: max(0, len(dumps) - keep)]:
        try:
            stale.unlink()
        except OSError as exc:
            logger.warning("dump_unlink_failed", path=str(stale), error=str(exc))
            continue
        removed += 1
    if removed:
        logger.info("dumps_pruned", removed=removed, kept=min(len(dumps), keep))
    return removed
