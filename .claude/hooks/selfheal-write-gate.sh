#!/bin/bash
# selfheal write gate (f2, D29-C1(2)): inside a machine fixer session — marked
# by SELFHEAL_REPAIR_ID in the environment (set by the f3 launcher) — Edit/
# Write may touch ONLY the artifact path declared in the repair's DB row
# (repairs.artifact_id -> artifacts.path; exact file or directory prefix),
# plus tests/** (the guard the rules-gate demands) and others/** scratch.
# Sessions without the env var pass untouched (this hook is inert until f3).
# Fail-closed (repair-31 law): inside a fixer session, jq/psql/git failure or
# a missing declared path blocks ALL gated writes.
# Known limit (same as require-harden-marker.sh): gates the Edit/Write TOOLS;
# a bash redirect bypasses it - the fixer's deny rules (f3) close that side.
[ -z "${SELFHEAL_REPAIR_ID:-}" ] && exit 0
command -v jq >/dev/null 2>&1 \
  || { echo "BLOCKED - write-gate: jq unavailable (fail-closed)" >&2; exit 2; }
command -v psql >/dev/null 2>&1 \
  || { echo "BLOCKED - write-gate: psql unavailable (fail-closed)" >&2; exit 2; }
INPUT=$(cat)
FILE=$(printf '%s' "$INPUT" | jq -r '.tool_input.file_path // empty') \
  || { echo "BLOCKED - write-gate: cannot parse hook input (fail-closed)" >&2; exit 2; }
[ -z "$FILE" ] && exit 0
CWD=$(printf '%s' "$INPUT" | jq -r '.cwd // "."')
ROOT=$(git -C "$CWD" rev-parse --show-toplevel 2>/dev/null) \
  || { echo "BLOCKED - write-gate: not a git repo (fail-closed)" >&2; exit 2; }
ID=${SELFHEAL_REPAIR_ID//[^0-9]/}
[ -n "$ID" ] \
  || { echo "BLOCKED - write-gate: malformed SELFHEAL_REPAIR_ID" >&2; exit 2; }
DECLARED=$(psql -d selfheal -tA -c \
  "SELECT a.path FROM repairs r JOIN artifacts a ON a.id = r.artifact_id
   WHERE r.id = $ID AND r.status = 'open'" 2>/dev/null)
[ -n "$DECLARED" ] || {
  # repair 52: a closed/waiting repair id grants NO lease - a stale
  # SELFHEAL_REPAIR_ID lingering after an owner-close locks the session out
  # instead of silently keeping the old lease alive.
  echo "BLOCKED - write-gate: repair $ID is not open or has no declared artifact path" >&2
  exit 2
}
REL=${FILE#"$ROOT"/}
case "$REL" in
  "$DECLARED" | "$DECLARED"/* | tests/* | others/*) exit 0 ;;
esac
{ echo "BLOCKED - write-gate: repair $ID is declared for '$DECLARED'"
  echo "(+ tests/**, others/**); writing '$REL' is outside the lease."
  echo "A wider fix belongs in a NEW repair row with its own declared path."; } >&2
exit 2
