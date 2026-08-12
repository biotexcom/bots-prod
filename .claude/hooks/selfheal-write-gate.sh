#!/bin/bash
# selfheal write gate (f2, D29-C1(2)): inside a machine fixer session — marked
# by SELFHEAL_REPAIR_ID in the environment (set by the f3 launcher) — Edit/
# Write may touch ONLY the artifact path declared in the repair's DB row
# (repairs.artifact_id -> artifacts.path; exact file or directory prefix),
# plus tests/** (the guard the rules-gate demands) and others/** scratch.
# Sessions without the env var pass untouched (this hook is inert until f3).
# Fail-closed (repair-31 law): inside a fixer session, jq/psql/git failure, an
# empty/malformed repair id or a missing declared path blocks ALL gated writes.
# Known limit (same as require-harden-marker.sh): gates the Edit/Write TOOLS;
# a bash redirect bypasses it - the fixer's deny rules (f3) close that side.
# repair 380: UNSET and SET-BUT-EMPTY are two different animals; the old
# `-z "${VAR:-}"` conflated them and let an empty id sail through fail-OPEN.
#   - truly unset = not a fixer session at all -> inert, exit 0. Blocking here
#     would freeze EVERY ordinary session in the repo (this hook is wired on
#     Edit|Write for all of them); pinned by battery-c scenario 9.
#   - set but empty = the f3 launcher exported a lease and it was lost or
#     mangled -> the session claims to be a fixer yet holds NO licence, so it
#     is blocked like a malformed id (fail-closed, repair-31 law). Recorded
#     RED: battery-c 2026-07-28 — an empty id made the want-0 scenarios pass
#     VACUOUSLY while unlicensed writes went through ungated.
# hook-shadow dispatch (selfheal-hook-shadow; drift-locked — do not edit)
_hook_shadow_name=${0##*/}; _hook_shadow_name=${_hook_shadow_name%.sh}
if [ -z "${HOOK_SHADOW_INNER:-}${HOOK_SHADOW_SKIP:-}" ] \
   && [ -d "${0%/*}/shadows/$_hook_shadow_name" ]; then
  . "${0%/*}/lib-hook-shadow.sh" 2>/dev/null && hook_shadow_dispatch "$0" || true
fi
[ -z "${SELFHEAL_REPAIR_ID+set}" ] && exit 0
[ -n "$SELFHEAL_REPAIR_ID" ] \
  || { echo "BLOCKED - write-gate: SELFHEAL_REPAIR_ID is set but EMPTY - no lease (fail-closed)" >&2; exit 2; }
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
# hook-shadow lane (selfheal-hook-shadow §4.6): a kind='hook' repair writes its
# candidate BUNDLE and the battery that judges it — never the live hook, which
# the LANDING check refuses mechanically. Both paths are DERIVED from $DECLARED,
# the DB's own value: an env-supplied lease would let a caller widen its own.
case "$DECLARED" in
  .claude/hooks/*.sh)
    HOOK=$(basename "$DECLARED" .sh)
    BATT=$(jq -r --arg h "$DECLARED" '.batteries[$h].battery // empty' \
      "$ROOT/tooling/selfheal/batteries/manifest.json" 2>/dev/null) || BATT=""
    case "$REL" in
      ".claude/hooks/shadows/$HOOK/"*) exit 0 ;;
    esac
    [ -n "$BATT" ] && [ "$REL" = "tooling/selfheal/batteries/$BATT" ] && exit 0
    ;;
esac
{ echo "BLOCKED - write-gate: repair $ID is declared for '$DECLARED'"
  echo "(+ tests/**, others/**); writing '$REL' is outside the lease."
  echo "A wider fix belongs in a NEW repair row with its own declared path."; } >&2
exit 2
