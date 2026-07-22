"""Mine one Claude Code session record (JSONL) into a metrics row set.

Adapted from the proven ф1 retro miner (git log) --stats pass: tokens are
summed over assistant records, and the STAGE is attributed from the dev-* skill
the session invoked via the Skill tool. Malformed lines are skipped (a record
file is an append log — a torn last line is normal); an unreadable file, or
one whose records carry no assistant `output_tokens`, yields None.
"""

from __future__ import annotations

import json
import re
from collections import Counter
from collections.abc import Iterator, Sequence
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Literal, TextIO

import asyncpg
import structlog

from tooling.selfheal.store import SelfhealStore

logger = structlog.get_logger(__name__)

Stage = Literal["Design", "Plan", "Execute", "Post-work", "other"]

STAGE_SKILLS: dict[str, Stage] = {
    "dev-design": "Design",
    "dev-plan": "Plan",
    "dev-execute": "Execute",
    "dev-post-work": "Post-work",
}
_OTHER_STAGE: Stage = "other"

#: Record dirs the machine must never mine — its own fixer sessions (D20-9).
_OWN_DIRS = ("selfheal-fixer",)

#: Live official docs are RE-FETCHED by design (ruler principle 10 excludes
#: them), so a repeat lookup against these hosts is not a knowledge hole.
_OFFICIAL_DOC_HOSTS = (
    "code.claude.com",
    "docs.anthropic.com",
    "context7",
    "platform.openai.com",
)

#: A lookup repeated in this many DISTINCT sessions is a knowledge hole (D19).
REPEATED_LOOKUP_SESSIONS = 3

_WHITESPACE = re.compile(r"\s+")


@dataclass(frozen=True, slots=True)
class SessionStats:
    """What one session record yields: work produced, context weight, skills."""

    session_id: str
    stage: Stage
    output_tokens: int
    fresh_input_tokens: int
    started_at: datetime | None
    ended_at: datetime | None
    skill_runs: tuple[tuple[str, int], ...]
    lookups: tuple[str, ...] = ()

    @property
    def wall_seconds(self) -> float | None:
        """Session span in seconds; None when no record carried a timestamp."""
        if self.started_at is None or self.ended_at is None:
            return None
        return (self.ended_at - self.started_at).total_seconds()


def _parse_timestamp(raw: object) -> datetime | None:
    if not isinstance(raw, str):
        return None
    try:
        return datetime.fromisoformat(raw.replace("Z", "+00:00"))
    except ValueError:
        return None


def _usage_tokens(record: dict[str, object]) -> tuple[int, int]:
    """(output, fresh-input) tokens of one record; zeros for non-assistants."""
    if record.get("type") != "assistant":
        return 0, 0
    message = record.get("message")
    usage = message.get("usage") if isinstance(message, dict) else None
    if not isinstance(usage, dict):
        usage = {}
    fresh = (usage.get("input_tokens", 0) or 0) + (
        usage.get("cache_creation_input_tokens", 0) or 0
    )
    return usage.get("output_tokens", 0) or 0, fresh


def _skill_names(record: dict[str, object]) -> Iterator[str]:
    """Every skill invoked by the Skill tool inside one record."""
    message = record.get("message")
    content = message.get("content") if isinstance(message, dict) else None
    if not isinstance(content, list):
        return
    for block in content:
        if (
            isinstance(block, dict)
            and block.get("type") == "tool_use"
            and block.get("name") == "Skill"
        ):
            skill_input = block.get("input")
            yield (
                skill_input.get("skill", "?") if isinstance(skill_input, dict) else "?"
            )


def _tool_uses(record: dict[str, object], name: str) -> Iterator[dict[str, object]]:
    """Every `tool_use` block of one tool inside a record."""
    message = record.get("message")
    content = message.get("content") if isinstance(message, dict) else None
    if not isinstance(content, list):
        return
    for block in content:
        if (
            isinstance(block, dict)
            and block.get("type") == "tool_use"
            and block.get("name") == name
        ):
            tool_input = block.get("input")
            if isinstance(tool_input, dict):
                yield tool_input


def lookup_queries(record: dict[str, object]) -> Iterator[str]:
    """Normalized WebSearch/WebFetch lookups, official-doc hosts excluded."""
    for tool, key in (("WebSearch", "query"), ("WebFetch", "url")):
        for tool_input in _tool_uses(record, tool):
            raw = tool_input.get(key)
            if not isinstance(raw, str):
                continue
            value = _WHITESPACE.sub(" ", raw).strip().lower()
            if not value or any(host in value for host in _OFFICIAL_DOC_HOSTS):
                continue
            yield value


def _iter_records(handle: TextIO) -> Iterator[dict[str, object]]:
    """Yield every well-formed record; torn/foreign lines are skipped."""
    for line in handle:
        try:
            record = json.loads(line)
        except json.JSONDecodeError:
            continue
        if isinstance(record, dict):
            yield record


def mine_session(path: Path) -> SessionStats | None:
    """Read one session record; None when unreadable or it produced nothing."""
    output_tokens = 0
    fresh_input_tokens = 0
    stage = _OTHER_STAGE
    skill_runs: Counter[str] = Counter()
    stamps: list[datetime] = []
    lookups: list[str] = []
    # Only the OPEN is guarded: an unreadable/absent record file is a normal
    # skip. An OSError raised mid-read is a real disk fault and must surface.
    try:
        handle = path.open(encoding="utf-8", errors="replace")
    except OSError:
        return None
    with handle:
        for record in _iter_records(handle):
            stamp = _parse_timestamp(record.get("timestamp"))
            if stamp is not None:
                stamps.append(stamp)
            produced, consumed = _usage_tokens(record)
            output_tokens += produced
            fresh_input_tokens += consumed
            for name in _skill_names(record):
                skill_runs[name] += 1
                stage = STAGE_SKILLS.get(name, stage)
            lookups.extend(lookup_queries(record))
    if not output_tokens:
        return None
    return SessionStats(
        session_id=path.stem,
        stage=stage,
        output_tokens=output_tokens,
        fresh_input_tokens=fresh_input_tokens,
        started_at=min(stamps) if stamps else None,
        ended_at=max(stamps) if stamps else None,
        skill_runs=tuple(sorted(skill_runs.items())),
        lookups=tuple(sorted(set(lookups))),
    )


@dataclass(frozen=True, slots=True)
class MinerSummary:
    """What one living-miner pass saw, including what it refused to mine."""

    sessions: int
    rows: int
    skipped_own: int
    repeated_lookups: int


# Every session id the MACHINE itself produced — mining them would feed the
# machine its own reflection (D20-9 self-recursion filter).
_OWN_SESSION_IDS = """\
SELECT session_id AS sid FROM runs WHERE session_id IS NOT NULL
UNION
SELECT jsonb_each_text.value AS sid
FROM runs, jsonb_each_text(runs.meta)
WHERE jsonb_typeof(runs.meta) = 'object'
  AND jsonb_each_text.key LIKE '%session_id'
UNION
SELECT jsonb_each_text.value AS sid
FROM repairs, jsonb_each_text(repairs.meta)
WHERE jsonb_typeof(repairs.meta) = 'object'
  AND jsonb_each_text.key IN ('fixer_session_id', 'verifier_session_id')
"""

_ALREADY_MINED = """\
SELECT DISTINCT meta ->> 'session_id' AS sid FROM metrics
WHERE meta ->> 'source' IN ('backfill', 'miner')
"""


async def write_session_metrics(
    store: SelfhealStore, stats: SessionStats, project_dir: Path, source: str
) -> int:
    """Write one session's metric rows; the single writer for both sources.

    Reused verbatim by the f1 backfill and the f4 living miner — one writer,
    two sources, so a schema change cannot drift between them.
    """
    recorded_at = stats.ended_at or datetime.now(UTC)
    meta: dict[str, object] = {
        "stage": stats.stage,
        "session_id": stats.session_id,
        "source": source,
        "project_dir": project_dir.name,
    }
    points: list[tuple[str, float | None]] = [
        ("stage_output_tokens", stats.output_tokens),
        ("stage_fresh_input_tokens", stats.fresh_input_tokens),
        ("stage_wall_seconds", stats.wall_seconds),
    ]
    for name, value in points:
        await store.insert_metric(
            scope="session",
            name=name,
            value=value,
            recorded_at=recorded_at,
            meta=meta,
        )
    for skill, count in stats.skill_runs:
        await store.insert_metric(
            scope="session",
            name="skill_run",
            value=count,
            recorded_at=recorded_at,
            meta=meta | {"skill": skill},
        )
    return len(points) + len(stats.skill_runs)


def iter_window_records(
    project_dirs: Sequence[Path],
    *,
    since: datetime,
    exclude_dirs: tuple[str, ...] = _OWN_DIRS,
) -> Iterator[Path]:
    """Every record file touched since `since`, skipping the machine's own dirs."""
    cutoff = since.timestamp()
    for project_dir in project_dirs:
        if any(marker in project_dir.name for marker in exclude_dirs):
            continue
        try:
            candidates = sorted(project_dir.glob("*.jsonl"))
        except OSError as exc:
            logger.warning(
                "record_dir_unreadable", dir=str(project_dir), error=str(exc)
            )
            continue
        for record in candidates:
            try:
                if record.stat().st_mtime >= cutoff:
                    yield record
            except OSError:
                continue


def _skill_artifact_path(skill: str, repo_root: Path, home_skills: Path) -> str | None:
    """Where a mined skill name lives as an artifact row, if anywhere."""
    repo_skill = repo_root / ".claude" / "skills" / skill
    if repo_skill.is_dir():
        return f".claude/skills/{skill}"
    home_skill = home_skills / skill
    if home_skill.is_dir():
        return str(home_skill)
    return None


async def _record_repeated_lookups(
    store: SelfhealStore, lookup_sessions: dict[str, set[str]], run_id: int
) -> int:
    """One metric per lookup that enough DISTINCT sessions had to repeat."""
    now = datetime.now(UTC)
    repeated = 0
    for query, seen_in in sorted(lookup_sessions.items()):
        if len(seen_in) < REPEATED_LOOKUP_SESSIONS:
            continue
        await store.insert_metric(
            scope="estate",
            name="repeated_lookup",
            value=len(seen_in),
            recorded_at=now,
            meta={"source": "miner", "query": query, "run_id": run_id},
        )
        repeated += 1
        logger.info("repeated_lookup_recorded", query=query, sessions=len(seen_in))
    return repeated


@dataclass(frozen=True, slots=True)
class _WindowScan:
    """One pass over the window's record files, before any DB write."""

    sessions: int
    rows: int
    skipped_own: int
    usage: Counter[str]
    last_used: dict[str, datetime]
    lookup_sessions: dict[str, set[str]]


async def _scan_window(
    store: SelfhealStore,
    project_dirs: Sequence[Path],
    since: datetime,
    *,
    own: set[str],
    mined: set[str],
    root: Path,
    home_skills: Path,
) -> _WindowScan:
    """Mine every unseen record file, writing metrics as it goes."""
    sessions = 0
    rows = 0
    skipped_own = 0
    usage: Counter[str] = Counter()
    last_used: dict[str, datetime] = {}
    lookup_sessions: dict[str, set[str]] = {}

    for record in iter_window_records(project_dirs, since=since):
        if record.stem in own:
            skipped_own += 1
            continue
        if record.stem in mined:
            continue
        stats = mine_session(record)
        if stats is None:
            continue
        sessions += 1
        rows += await write_session_metrics(store, stats, record.parent, "miner")

        stamp = stats.ended_at or datetime.now(UTC)
        for skill, count in stats.skill_runs:
            path = _skill_artifact_path(skill, root, home_skills)
            if path is None:
                continue
            usage[path] += count
            last_used[path] = max(last_used.get(path, stamp), stamp)
        for query in stats.lookups:
            lookup_sessions.setdefault(query, set()).add(stats.session_id)

    return _WindowScan(
        sessions=sessions,
        rows=rows,
        skipped_own=skipped_own,
        usage=usage,
        last_used=last_used,
        lookup_sessions=lookup_sessions,
    )


async def mine_window(
    pool: asyncpg.Pool,
    store: SelfhealStore,
    *,
    project_dirs: Sequence[Path],
    since: datetime,
    run_id: int,
    repo_root: Path | None = None,
) -> MinerSummary:
    """Mine the trailing window into metrics, usage counters and lookup holes."""
    logger.info("miner_started", run_id=run_id, since=since.isoformat())
    own = {r["sid"] for r in await pool.fetch(_OWN_SESSION_IDS) if r["sid"]}
    mined = {r["sid"] for r in await pool.fetch(_ALREADY_MINED) if r["sid"]}

    scan = await _scan_window(
        store,
        project_dirs,
        since,
        own=own,
        mined=mined,
        root=repo_root or Path.cwd(),
        home_skills=Path.home() / ".claude" / "skills",
    )

    for path, count in scan.usage.items():
        await store.touch_artifact_usage(
            path, invocations_add=count, last_used_at=scan.last_used[path]
        )
    repeated = await _record_repeated_lookups(store, scan.lookup_sessions, run_id)

    logger.info(
        "miner_completed",
        run_id=run_id,
        sessions=scan.sessions,
        rows=scan.rows,
        skipped_own=scan.skipped_own,
        repeated_lookups=repeated,
    )
    return MinerSummary(
        sessions=scan.sessions,
        rows=scan.rows,
        skipped_own=scan.skipped_own,
        repeated_lookups=repeated,
    )
