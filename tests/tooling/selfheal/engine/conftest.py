"""A stub `claude` binary for engine tests — zero tokens, zero network.

Same shape as battery-c §23's stub-psql pattern. The shim dispatches on its
own argv: `--json-schema` present means the conductor launched a VERIFIER,
anything else is a FIXER. Tests pass its path through the runner's
`claude_bin` parameter rather than mutating PATH (a `VAR=val command` line
resolves COMMAND via the overridden PATH — a carried gotcha).

Shim env knobs: CLAUDE_SHIM_MODE (ok|error|hang|garbage|crash) ·
CLAUDE_SHIM_COMMIT=1 (make one real commit in $PWD) · CLAUDE_SHIM_VERDICT
(green|red for the verifier branch) · CLAUDE_SHIM_COST · CLAUDE_SHIM_RESULT ·
CLAUDE_SHIM_SENTINEL (append each invocation's argv to that file).
"""

from __future__ import annotations

import stat
from pathlib import Path

import pytest

_SHIM = r"""#!/usr/bin/env bash
# Stub Claude Code CLI for selfheal engine tests. Never calls the network.
set -u

if [ -n "${CLAUDE_SHIM_SENTINEL:-}" ]; then
  printf '%s\n' "$*" >> "$CLAUDE_SHIM_SENTINEL"
fi

for arg in "$@"; do
  if [ "$arg" = "--json-schema" ]; then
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

case "${CLAUDE_SHIM_MODE:-ok}" in
  ok)
    if [ "${CLAUDE_SHIM_COMMIT:-0}" = "1" ]; then
      touch marker-added-by-shim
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
  error)
    cat <<JSON
{"type":"result","subtype":"error_during_execution","is_error":true,
 "num_turns":1,"result":"stub failure","session_id":"stub",
 "total_cost_usd":0.01,"modelUsage":{},"permission_denials":[],
 "terminal_reason":"error"}
JSON
    ;;
  # 3671 is a distinctive duration so a test can pgrep for orphans of THIS
  # shim. bash forks it (it is not the final command), which is the point:
  # the grandchild inherits the pipes and outlives a parent-only kill.
  hang) sleep "${CLAUDE_SHIM_HANG_S:-3671}"; exit 0 ;;
  garbage) printf 'not json at all\n' ;;
  crash) printf 'segfault-ish stderr\n' >&2; exit 3 ;;
esac
exit 0
"""


@pytest.fixture(scope="session")
def claude_shim(tmp_path_factory: pytest.TempPathFactory) -> Path:
    """Path to the stub `claude` executable (pass as `claude_bin`)."""
    shim_dir = tmp_path_factory.mktemp("claude-shim")
    shim = shim_dir / "claude"
    shim.write_text(_SHIM, encoding="utf-8")
    shim.chmod(shim.stat().st_mode | stat.S_IEXEC | stat.S_IXGRP | stat.S_IXOTH)
    return shim
