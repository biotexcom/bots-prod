#!/bin/bash
# Generic Stop-gate (bundled, parameterized — copy verbatim, never hand-edit).
# Blocks finishing until $LEDGER_FILE exists with no '- [ ]' left. Counter loop-guard
# caps consecutive blocks at 2 (does not depend on the undocumented stop_hook_active).
# Config via env, set in the frontmatter hook registration: LEDGER_FILE (abs, or relative to cwd).
INPUT=$(cat)
ROOT=$(printf '%s' "$INPUT" | jq -r '.cwd // empty'); [ -z "$ROOT" ] && ROOT="${CLAUDE_PROJECT_DIR:-.}"
LEDGER="${LEDGER_FILE:?LEDGER_FILE unset}"; case "$LEDGER" in /*) ;; *) LEDGER="$ROOT/$LEDGER";; esac
CNT="$(dirname "$LEDGER")/.stopcount"
[ "$(printf '%s' "$INPUT" | jq -r '.stop_hook_active // false')" = "true" ] && { rm -f "$CNT"; exit 0; }
incomplete(){ [ ! -f "$LEDGER" ] || grep -qE '^[[:space:]]*- \[ \]' "$LEDGER"; }
if incomplete; then
  n=$(cat "$CNT" 2>/dev/null || echo 0)
  [ "$n" -ge 2 ] && { rm -f "$CNT"; exit 0; }
  echo $((n+1)) > "$CNT"
  jq -nc --arg f "$LEDGER" '{decision:"block", reason:("Step ledger \($f) missing/incomplete — one line per step (DONE+evidence or SKIP+reason), then finish.")}'
  exit 0
fi
rm -f "$CNT"; exit 0
