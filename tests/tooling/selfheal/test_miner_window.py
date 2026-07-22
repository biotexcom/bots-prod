from __future__ import annotations

import json
import os
from datetime import UTC, datetime, timedelta
from pathlib import Path

import asyncpg
import pytest_asyncio

from tooling.selfheal.db.migrate import run_selfheal_migrations
from tooling.selfheal.miner import (
    iter_window_records,
    lookup_queries,
    mine_window,
)
from tooling.selfheal.model import Kind, World
from tooling.selfheal.store import ArtifactSeed, SelfhealStore

NOW = datetime(2026, 7, 22, tzinfo=UTC)
SINCE = NOW - timedelta(days=8)


@pytest_asyncio.fixture
async def store(selfheal_pool: asyncpg.Pool) -> SelfhealStore:
    await run_selfheal_migrations(selfheal_pool)
    return SelfhealStore(selfheal_pool)


def _assistant(output: int = 40, *, skill: str | None = None) -> dict[str, object]:
    content: list[dict[str, object]] = []
    if skill is not None:
        content.append({"type": "tool_use", "name": "Skill", "input": {"skill": skill}})
    return {
        "type": "assistant",
        "timestamp": "2026-07-20T10:00:00.000Z",
        "message": {
            "usage": {"output_tokens": output, "input_tokens": 10},
            "content": content,
        },
    }


def _lookup(tool: str, payload: dict[str, object]) -> dict[str, object]:
    return {
        "type": "assistant",
        "timestamp": "2026-07-20T10:00:00.000Z",
        "message": {
            "usage": {"output_tokens": 5, "input_tokens": 1},
            "content": [{"type": "tool_use", "name": tool, "input": payload}],
        },
    }


def _record(
    project_dir: Path,
    session_id: str,
    records: list[dict[str, object]],
    *,
    mtime: datetime = NOW,
) -> Path:
    project_dir.mkdir(parents=True, exist_ok=True)
    path = project_dir / f"{session_id}.jsonl"
    path.write_text("\n".join(json.dumps(r) for r in records), encoding="utf-8")
    stamp = mtime.timestamp()
    os.utime(path, (stamp, stamp))
    return path


def test_iter_window_records_honours_since(tmp_path: Path) -> None:
    project = tmp_path / "-root-clinic-bot"
    fresh = _record(project, "fresh", [_assistant()], mtime=NOW)
    _record(project, "stale", [_assistant()], mtime=NOW - timedelta(days=30))

    found = list(iter_window_records([project], since=SINCE))

    assert found == [fresh]


def test_iter_window_records_excludes_the_machines_own_dirs(tmp_path: Path) -> None:
    normal = tmp_path / "-root-clinic-bot"
    fixer = tmp_path / "-root-clinic-bot-selfheal-fixer-1"
    mine = _record(normal, "a", [_assistant()])
    _record(fixer, "b", [_assistant()])

    found = list(iter_window_records([normal, fixer], since=SINCE))

    assert found == [mine]


def test_lookup_queries_reads_websearch_and_webfetch() -> None:
    search = _lookup("WebSearch", {"query": "  asyncpg   POOL  sizing "})
    fetch = _lookup("WebFetch", {"url": "https://example.com/a"})

    assert list(lookup_queries(search)) == ["asyncpg pool sizing"]
    assert list(lookup_queries(fetch)) == ["https://example.com/a"]


def test_lookup_queries_skips_official_doc_hosts() -> None:
    for url in (
        "https://code.claude.com/docs/en/commands",
        "https://docs.anthropic.com/x",
        "https://context7.com/y",
        "https://platform.openai.com/z",
    ):
        assert list(lookup_queries(_lookup("WebFetch", {"url": url}))) == []


def test_lookup_queries_ignores_other_tools() -> None:
    assert list(lookup_queries(_assistant(skill="dry"))) == []


async def test_mine_window_writes_metrics_and_skips_own_sessions(
    store: SelfhealStore, selfheal_pool: asyncpg.Pool, tmp_path: Path
) -> None:
    project = tmp_path / "-root-clinic-bot"
    _record(project, "normal-session", [_assistant()])
    _record(project, "own-session", [_assistant()])
    await selfheal_pool.execute(
        "INSERT INTO runs (run_type, triggered_by, session_id) "
        "VALUES ('saturday', 'timer', 'own-session')"
    )
    run_id = await store.insert_run(run_type="manual", triggered_by="test")

    summary = await mine_window(
        selfheal_pool, store, project_dirs=[project], since=SINCE, run_id=run_id
    )

    assert summary.sessions == 1
    assert summary.skipped_own == 1
    mined = await selfheal_pool.fetch(
        "SELECT DISTINCT meta ->> 'session_id' AS sid FROM metrics "
        "WHERE meta ->> 'source' = 'miner'"
    )
    assert [r["sid"] for r in mined] == ["normal-session"]


async def test_mine_window_excludes_fixer_and_verifier_session_ids(
    store: SelfhealStore, selfheal_pool: asyncpg.Pool, tmp_path: Path
) -> None:
    project = tmp_path / "-root-clinic-bot"
    _record(project, "fixer-session", [_assistant()])
    _record(project, "verifier-session", [_assistant()])
    _record(project, "work-session", [_assistant()])
    await selfheal_pool.execute(
        "INSERT INTO repairs (found_by, repair_class, red_evidence, status, meta) "
        "VALUES ('checker', 'x', 'y', 'fixed', "
        '\'{"fixer_session_id": "fixer-session", '
        '"verifier_session_id": "verifier-session"}\'::jsonb)'
    )
    await selfheal_pool.execute(
        "INSERT INTO runs (run_type, triggered_by, meta) "
        "VALUES ('saturday', 'timer', $1)",
        {"retro_session_id": "work-session"},
    )
    run_id = await store.insert_run(run_type="manual", triggered_by="test")

    summary = await mine_window(
        selfheal_pool, store, project_dirs=[project], since=SINCE, run_id=run_id
    )

    assert summary.sessions == 0
    assert summary.skipped_own == 3


async def test_mine_window_is_idempotent(
    store: SelfhealStore, selfheal_pool: asyncpg.Pool, tmp_path: Path
) -> None:
    project = tmp_path / "-root-clinic-bot"
    _record(project, "s1", [_assistant()])
    run_id = await store.insert_run(run_type="manual", triggered_by="test")
    kwargs = {"project_dirs": [project], "since": SINCE, "run_id": run_id}

    first = await mine_window(selfheal_pool, store, **kwargs)  # type: ignore[arg-type]
    rows_after_first = await selfheal_pool.fetchval("SELECT count(*) FROM metrics")
    second = await mine_window(selfheal_pool, store, **kwargs)  # type: ignore[arg-type]

    assert first.sessions == 1
    assert second.sessions == 0
    assert await selfheal_pool.fetchval("SELECT count(*) FROM metrics") == (
        rows_after_first
    )


async def test_mine_window_bumps_artifact_usage_counters(
    store: SelfhealStore, selfheal_pool: asyncpg.Pool, tmp_path: Path
) -> None:
    project = tmp_path / "-root-clinic-bot"
    _record(project, "s1", [_assistant(skill="dry"), _assistant(skill="dry")])
    await store.upsert_artifact(
        ArtifactSeed(path=".claude/skills/dry", world=World.DEV, kind=Kind.SKILL)
    )
    run_id = await store.insert_run(run_type="manual", triggered_by="test")

    await mine_window(
        selfheal_pool,
        store,
        project_dirs=[project],
        since=SINCE,
        run_id=run_id,
        repo_root=Path.cwd(),
    )

    invocations = await selfheal_pool.fetchval(
        "SELECT invocations FROM artifacts WHERE path = '.claude/skills/dry'"
    )
    assert invocations == 2


async def test_repeated_lookup_metric_needs_three_distinct_sessions(
    store: SelfhealStore, selfheal_pool: asyncpg.Pool, tmp_path: Path
) -> None:
    project = tmp_path / "-root-clinic-bot"
    twice = _lookup("WebSearch", {"query": "asyncpg pool sizing"})
    thrice = _lookup("WebSearch", {"query": "structlog processors"})
    _record(project, "s1", [_assistant(), twice, thrice])
    _record(project, "s2", [_assistant(), twice, thrice])
    _record(project, "s3", [_assistant(), thrice])
    run_id = await store.insert_run(run_type="manual", triggered_by="test")

    summary = await mine_window(
        selfheal_pool, store, project_dirs=[project], since=SINCE, run_id=run_id
    )

    assert summary.repeated_lookups == 1
    rows = await selfheal_pool.fetch(
        "SELECT value, meta FROM metrics WHERE name = 'repeated_lookup'"
    )
    assert len(rows) == 1
    assert rows[0]["meta"]["query"] == "structlog processors"
    assert rows[0]["value"] == 3


async def test_mine_window_tolerates_a_torn_record(
    store: SelfhealStore, selfheal_pool: asyncpg.Pool, tmp_path: Path
) -> None:
    project = tmp_path / "-root-clinic-bot"
    project.mkdir(parents=True)
    path = project / "torn.jsonl"
    path.write_text(json.dumps(_assistant()) + "\n{not json", encoding="utf-8")
    os.utime(path, (NOW.timestamp(), NOW.timestamp()))
    run_id = await store.insert_run(run_type="manual", triggered_by="test")

    summary = await mine_window(
        selfheal_pool, store, project_dirs=[project], since=SINCE, run_id=run_id
    )

    assert summary.sessions == 1
