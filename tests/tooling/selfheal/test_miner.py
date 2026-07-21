from __future__ import annotations

import json
from pathlib import Path

import asyncpg
import pytest

from tooling.selfheal.backfill_metrics import backfill, default_project_dirs
from tooling.selfheal.db.migrate import run_selfheal_migrations
from tooling.selfheal.miner import mine_session

_T1 = "2026-07-21T08:00:00.000Z"
_T2 = "2026-07-21T08:30:00.000Z"


def _assistant(timestamp: str, usage: dict[str, int], skill: str | None) -> str:
    content: list[dict[str, object]] = []
    if skill is not None:
        content.append({"type": "tool_use", "name": "Skill", "input": {"skill": skill}})
    return json.dumps(
        {
            "type": "assistant",
            "timestamp": timestamp,
            "message": {"usage": usage, "content": content},
        }
    )


def _session_file(directory: Path, name: str = "s1.jsonl") -> Path:
    directory.mkdir(parents=True, exist_ok=True)
    path = directory / name
    path.write_text(
        "\n".join(
            [
                json.dumps({"mode": "cli", "sessionId": "s1"}),
                "{not json",
                _assistant(
                    _T1,
                    {
                        "output_tokens": 100,
                        "input_tokens": 50,
                        "cache_creation_input_tokens": 200,
                    },
                    "dev-plan",
                ),
                _assistant(
                    _T2,
                    {
                        "output_tokens": 20,
                        "input_tokens": 0,
                        "cache_creation_input_tokens": 0,
                    },
                    None,
                ),
            ]
        )
        + "\n",
        encoding="utf-8",
    )
    return path


def test_mine_session_stats(tmp_path: Path) -> None:
    path = _session_file(tmp_path / "proj")

    stats = mine_session(path)

    assert stats is not None
    assert stats.session_id == "s1"
    assert stats.stage == "Plan"
    assert stats.output_tokens == 120
    assert stats.fresh_input_tokens == 250
    assert stats.wall_seconds == 1800
    assert stats.skill_runs == (("dev-plan", 1),)


def test_mine_session_none_when_no_output(tmp_path: Path) -> None:
    path = tmp_path / "empty.jsonl"
    path.write_text(json.dumps({"mode": "cli", "sessionId": "x"}) + "\n")

    assert mine_session(path) is None


def test_mine_session_none_on_unreadable_file(tmp_path: Path) -> None:
    assert mine_session(tmp_path / "does-not-exist.jsonl") is None


def test_mine_session_last_stage_skill_wins(tmp_path: Path) -> None:
    path = tmp_path / "two-stages.jsonl"
    path.write_text(
        _assistant(_T1, {"output_tokens": 10}, "dev-plan")
        + "\n"
        + _assistant(_T2, {"output_tokens": 10}, "dev-execute")
        + "\n",
        encoding="utf-8",
    )

    stats = mine_session(path)

    assert stats is not None
    assert stats.stage == "Execute"  # the LATER dev-* skill wins


def test_mine_session_tolerates_non_dict_shapes(tmp_path: Path) -> None:
    # Schema anomalies must not abort a mine: non-dict usage/input degrade
    # to zero tokens / "?" skill instead of raising.
    path = tmp_path / "weird.jsonl"
    path.write_text(
        "\n".join(
            [
                json.dumps(
                    {
                        "type": "assistant",
                        "timestamp": _T1,
                        "message": {
                            "usage": "corrupt",
                            "content": [
                                {"type": "tool_use", "name": "Skill", "input": "?"}
                            ],
                        },
                    }
                ),
                _assistant(_T2, {"output_tokens": 7}, None),
            ]
        )
        + "\n",
        encoding="utf-8",
    )

    stats = mine_session(path)

    assert stats is not None
    assert stats.output_tokens == 7
    assert stats.skill_runs == (("?", 1),)


def test_default_project_dirs_globs(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    # The backfill window is one-shot (records age out in 30 days) — a wrong
    # glob would silently produce an empty baseline forever.
    projects = tmp_path / "projects"
    for name in (
        "-root-clinic-bot",
        "-root-clinic-bot--claude-worktrees-selfheal",
        "-root-other-repo",
        "ai-surfaces-normalizer",
    ):
        (projects / name).mkdir(parents=True)
    (projects / "-root-clinic-bot--claude-worktrees-file").write_text("not a dir")
    monkeypatch.setattr("tooling.selfheal.backfill_metrics._PROJECTS_DIR", projects)

    dirs = default_project_dirs()

    assert [d.name for d in dirs] == [
        "-root-clinic-bot",
        "-root-clinic-bot--claude-worktrees-selfheal",
    ]


async def test_backfill_idempotent(tmp_path: Path, selfheal_pool: asyncpg.Pool) -> None:
    directory = tmp_path / "proj"
    _session_file(directory)
    await run_selfheal_migrations(selfheal_pool)

    first = await backfill(selfheal_pool, [directory])
    second = await backfill(selfheal_pool, [directory])

    assert first == second == 4  # 3 stage metrics + 1 skill_run row
    assert await selfheal_pool.fetchval("SELECT count(*) FROM metrics") == 4
    sources = await selfheal_pool.fetch("SELECT meta ->> 'source' AS s FROM metrics")
    assert {row["s"] for row in sources} == {"backfill"}
    names = await selfheal_pool.fetch("SELECT DISTINCT name FROM metrics")
    assert {row["name"] for row in names} == {
        "stage_output_tokens",
        "stage_fresh_input_tokens",
        "stage_wall_seconds",
        "skill_run",
    }
