#!/usr/bin/env bash
# Owner-approved config manifest (design D29-C1) — bash twin of the pytest lock in
# tests/test_selfheal_guards.py::_config_sha. TWO implementations, ONE contract:
#   sha256 over the concatenation of, for each governed file sorted by repo-relative
#   POSIX path with LC_ALL=C: <relpath> + NUL + <file bytes>.
# Governed set: .claude/settings.json, .claude/settings.local.json, .claude/hooks/**/*.sh
# (all tracked). Prints the hex digest on stdout.
# Regenerate the approved manifest after an OWNER-APPROVED change:
#   bash .claude/hooks/lib-config-sha.sh > .claude/approved-config.sha256
set -euo pipefail

ROOT=$(git -C "${CLAUDE_PROJECT_DIR:-$(pwd)}" rev-parse --show-toplevel 2>/dev/null) \
  || ROOT="${CLAUDE_PROJECT_DIR:-$(pwd)}"
cd "$ROOT"

{
  printf '%s\n' ".claude/settings.json" ".claude/settings.local.json"
  find .claude/hooks -type f -name '*.sh' 2>/dev/null | sed 's|^\./||'
} | LC_ALL=C sort -u | while IFS= read -r rel; do
  [ -f "$rel" ] || continue
  printf '%s\0' "$rel"
  cat -- "$rel"
done | sha256sum | cut -d' ' -f1
