"""Shared selfheal test infra: a throwaway DB and a stub `claude` binary.

Throwaway DB — mirror of tests/libs/test_migrate_fresh_db.py:31-63: a
separate DATABASE is the only clean isolation (never bots_test; never the
native PG — D19).

The `claude_shim` fixture lives HERE rather than in engine/ because both the
engine tests and the package mechanism (ф4 T4) invoke the binary.
"""

from __future__ import annotations

import json
import os
import stat
import subprocess
from collections.abc import AsyncIterator
from pathlib import Path

import asyncpg
import pytest
import pytest_asyncio

_FRESH_DB = f"selfheal_test_{os.environ.get('PYTEST_XDIST_WORKER', 'main')}"


async def _init_conn(conn: asyncpg.Connection) -> None:
    # 3-line twin of libs/providers/infra.py::_init_connection — private
    # symbol there; below the dry extraction floor here.
    await conn.set_type_codec(
        "jsonb", encoder=json.dumps, decoder=json.loads, schema="pg_catalog"
    )


@pytest_asyncio.fixture
async def selfheal_pool() -> AsyncIterator[asyncpg.Pool]:
    dsn = os.environ.get("DATABASE_TEST_ADMIN_URL")
    if not dsn:
        pytest.skip("DATABASE_TEST_ADMIN_URL not set")
    admin = await asyncpg.connect(dsn=dsn)
    try:
        await admin.execute(f'DROP DATABASE IF EXISTS "{_FRESH_DB}" WITH (FORCE)')
        await admin.execute(f'CREATE DATABASE "{_FRESH_DB}"')
    finally:
        await admin.close()
    pool = await asyncpg.create_pool(
        dsn=dsn,
        database=_FRESH_DB,
        min_size=1,
        max_size=2,
        command_timeout=30,
        init=_init_conn,
    )
    assert pool is not None
    try:
        yield pool
    finally:
        await pool.close()
        admin = await asyncpg.connect(dsn=dsn)
        try:
            await admin.execute(f'DROP DATABASE IF EXISTS "{_FRESH_DB}" WITH (FORCE)')
        finally:
            await admin.close()


def run_git(repo: Path, *args: str) -> str:
    """Run one git command in `repo` and return its stdout, stripped."""
    return subprocess.run(
        ["git", "-C", str(repo), *args], check=True, capture_output=True, text=True
    ).stdout.strip()


@pytest.fixture
def git_sandbox(tmp_path: Path) -> Path:
    """A throwaway git repo with one commit on `master`.

    The shared home for what six test modules each spell out privately; new
    tests take it from here instead of growing a seventh copy.
    """
    repo = tmp_path / "repo"
    repo.mkdir()
    run_git(tmp_path, "init", "-q", "-b", "master", str(repo))
    run_git(repo, "config", "user.email", "engine@test")
    run_git(repo, "config", "user.name", "engine")
    (repo / ".gitignore").write_text("others/\n", encoding="utf-8")
    run_git(repo, "add", "-A")
    run_git(repo, "commit", "-qm", "seed")
    return repo


_SHIM = r"""#!/usr/bin/env bash
# Stub Claude Code CLI for selfheal tests. Never calls the network.
set -u

if [ -n "${CLAUDE_SHIM_SENTINEL:-}" ]; then
  printf '%s\n' "$*" >> "$CLAUDE_SHIM_SENTINEL"
fi

# `claude --version` — the package registry reads the CLI's own row.
if [ "${1:-}" = "--version" ]; then
  [ "${CLAUDE_SHIM_MODE:-ok}" = "error" ] && exit 1
  printf '2.1.217 (Claude Code)\n'
  exit 0
fi

# `claude plugin <update|validate|disable> …` — the D23 package lane.
if [ "${1:-}" = "plugin" ]; then
  [ "${CLAUDE_SHIM_MODE:-ok}" = "error" ] && exit 1
  exit 0
fi

# A PASSPORT AUDIT is ALSO a --json-schema launch, so it must be recognised
# BEFORE the verdict branch below — otherwise every audit answers green/red.
# CLAUDE_SHIM_AUDIT_RESULT carries PLAIN json; the shim escapes it for the
# `result` string field, so tests never write backslashes.
for arg in "$@"; do
  case "$arg" in
    *"PASSPORT AUDIT"*)
      # `crash` is a PROCESS death — it kills any launch kind, audits and
      # verifiers included, which is what makes it the env-death fixture.
      if [ "${CLAUDE_SHIM_MODE:-ok}" = "crash" ]; then
        printf 'segfault-ish stderr\n' >&2
        exit 3
      fi
      audit="${CLAUDE_SHIM_AUDIT_RESULT:-}"
      if [ -z "$audit" ]; then
        audit='{"verdict":"clean","verified_version":"stub 1.0",'
        audit="$audit"'"truth_sources":[],"findings":[]}'
      fi
      escaped=$(printf '%s' "$audit" | sed 's/\\/\\\\/g; s/"/\\"/g')
      cat <<JSON
{"type":"result","subtype":"success","is_error":false,"num_turns":1,
 "result":"$escaped",
 "session_id":"00000000-0000-0000-0000-000000000003",
 "total_cost_usd":${CLAUDE_SHIM_COST:-0.05},
 "modelUsage":{"claude-sonnet-5":{"inputTokens":10,"outputTokens":5,
 "costUSD":0.05}},
 "permission_denials":[],"terminal_reason":"completed"}
JSON
      exit 0
      ;;
  esac
done

# A PREFLIGHT probe is its OWN launch, so it has its own knob: the mode
# switch below describes what a FIXER/VERIFIER session does, and an
# environment where the CLI answers but a fixer session fails is the normal
# case every repair-loop test models. CLAUDE_SHIM_PREFLIGHT=crash is the
# dead-environment fixture.
for arg in "$@"; do
  case "$arg" in
    *"Health probe"*)
      if [ "${CLAUDE_SHIM_PREFLIGHT:-ok}" = "crash" ]; then
        printf 'preflight died\n' >&2
        exit 3
      fi
      cat <<JSON
{"type":"result","subtype":"success","is_error":false,"num_turns":1,
 "result":"OK","session_id":"00000000-0000-0000-0000-000000000004",
 "total_cost_usd":${CLAUDE_SHIM_COST:-0.05},
 "modelUsage":{"claude-sonnet-5":{"inputTokens":10,"outputTokens":5,
 "costUSD":0.05}},
 "permission_denials":[],"terminal_reason":"completed"}
JSON
      exit 0
      ;;
  esac
done

for arg in "$@"; do
  if [ "$arg" = "--json-schema" ]; then
    if [ "${CLAUDE_SHIM_MODE:-ok}" = "crash" ]; then
      printf 'segfault-ish stderr\n' >&2
      exit 3
    fi
    verdict="${CLAUDE_SHIM_VERDICT:-green}"
    cat <<JSON
{"type":"result","subtype":"success","is_error":false,"num_turns":1,
 "result":"{\"verdict\":\"$verdict\",\"reason\":\"stub\"}",
 "session_id":"00000000-0000-0000-0000-000000000002",
 "total_cost_usd":${CLAUDE_SHIM_COST:-0.05},
 "modelUsage":{"claude-sonnet-5":{"inputTokens":10,"outputTokens":5,
 "costUSD":0.05}},
 "permission_denials":[],"terminal_reason":"completed"}
JSON
    exit 0
  fi
done

# A HOME fixer writes OUTSIDE the repo and never commits — the twin of the
# commit knob below. Point it at a path inside the leased skill for an honest
# fix, or outside it to model a lease escape. Hoisted ABOVE the mode switch:
# a fixer whose session then DIES (mode=error/crash) has still edited the
# tree, and that partial-edit-then-failure shape is exactly what the
# restore-on-session-failure tests need to model.
if [ -n "${CLAUDE_SHIM_HOME_WRITE:-}" ]; then
  printf 'edited by the shim\n' >> "$CLAUDE_SHIM_HOME_WRITE"
fi

case "${CLAUDE_SHIM_MODE:-ok}" in
  ok)
    if [ "${CLAUDE_SHIM_COMMIT:-0}" != "0" ]; then
      # A real fixer writes inside its LEASE: the declared artifact, or a
      # guard test under tests/**. Anything else is refused at the landing
      # choke point by validate_diff_scope (f5a T13), so a root-level marker
      # would model behaviour no real fixer is allowed to have.
      mkdir -p tests
      # `perid` gives each fixer its OWN marker file, so two repairs landing
      # in one run do not cherry-pick the same add twice.
      if [ "$CLAUDE_SHIM_COMMIT" = "perid" ]; then
        touch "tests/marker-${SELFHEAL_REPAIR_ID:-0}"
      else
        touch tests/marker-added-by-shim
      fi
      git add -A >/dev/null 2>&1
      git commit -qm "fix(selfheal repair stub)" >/dev/null 2>&1
    fi
    cat <<JSON
{"type":"result","subtype":"success","is_error":false,"num_turns":1,
 "result":"${CLAUDE_SHIM_RESULT:-done}",
 "session_id":"00000000-0000-0000-0000-000000000001",
 "total_cost_usd":${CLAUDE_SHIM_COST:-0.05},
 "modelUsage":{"claude-sonnet-5":{"inputTokens":10,"outputTokens":5,
 "costUSD":0.05}},
 "permission_denials":[],"terminal_reason":"completed"}
JSON
    ;;
  # `error` models a session that DID work and then failed — it carries real
  # token usage, so it is a REAL attempt, not an environment death. `crash`
  # (exit 3, no JSON, no tokens) is the env-death fixture.
  error)
    cat <<JSON
{"type":"result","subtype":"error_during_execution","is_error":true,
 "num_turns":1,"result":"stub failure","session_id":"stub",
 "total_cost_usd":0.01,
 "modelUsage":{"claude-sonnet-5":{"inputTokens":10,"outputTokens":5,
 "costUSD":0.01}},
 "permission_denials":[],"terminal_reason":"error"}
JSON
    ;;
  # 3671 is a distinctive duration so a test can pgrep for orphans of THIS
  # shim. bash forks it (it is not the final command), which is the point:
  # the grandchild inherits the pipes and outlives a parent-only kill.
  hang) sleep "${CLAUDE_SHIM_HANG_S:-3671}"; exit 0 ;;
  garbage) printf 'not json at all\n' ;;
  crash) printf 'segfault-ish stderr\n' >&2; exit 3 ;;
  # The CLI's own budget-cap shape (run 77): nonzero exit, is_error envelope on
  # stdout, REAL cost and turns, and the token counters left at zero.
  budget) printf '%s\n' '{"is_error":true,"subtype":"error_max_budget_usd",' \
    '"num_turns":16,"total_cost_usd":1.77,' \
    '"usage":{"input_tokens":0,"output_tokens":0}}' | tr -d '\n'; printf '\n'; exit 1 ;;
esac
exit 0
"""


@pytest.fixture(scope="session")
def claude_shim(tmp_path_factory: pytest.TempPathFactory) -> Path:
    """Path to the stub `claude` executable (pass as `claude_bin`).

    The shim dispatches on its own argv: `--version` and `plugin` are the
    package lane, a prompt containing `PASSPORT AUDIT` is an AUDIT, any other
    `--json-schema` launch is a VERIFIER, anything else a FIXER.
    Tests pass its path through `claude_bin` rather than mutating PATH (a
    `VAR=val command` line resolves COMMAND via the overridden PATH — a
    carried gotcha).

    Env knobs: CLAUDE_SHIM_MODE (ok|error|hang|garbage|crash) ·
    CLAUDE_SHIM_PREFLIGHT (ok|crash — the health probe answers on its own
    knob, so a failing FIXER mode never reads as a dead environment) ·
    CLAUDE_SHIM_COMMIT=1 (make one real commit in $PWD; `perid` names the
    marker after SELFHEAL_REPAIR_ID so two fixers never add one file twice) ·
    CLAUDE_SHIM_HOME_WRITE=<path> (append to that file — the home lane's
    twin of the commit knob; aim it outside the lease to model an escape) ·
    CLAUDE_SHIM_VERDICT (green|red) · CLAUDE_SHIM_COST · CLAUDE_SHIM_RESULT ·
    CLAUDE_SHIM_AUDIT_RESULT (PLAIN json for an audit answer — the shim
    escapes it) · CLAUDE_SHIM_SENTINEL (append each invocation's argv there).
    """
    shim_dir = tmp_path_factory.mktemp("claude-shim")
    shim = shim_dir / "claude"
    shim.write_text(_SHIM, encoding="utf-8")
    shim.chmod(shim.stat().st_mode | stat.S_IEXEC | stat.S_IXGRP | stat.S_IXOTH)
    return shim
