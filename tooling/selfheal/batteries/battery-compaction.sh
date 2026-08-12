#!/usr/bin/env bash
# Scenario battery for the compaction hook pair (house standard: fake stdin,
# tmp sandbox, one PASS/FAIL line per scenario, exit 1 on any FAIL).
# Runs against the INSTALLED hooks in .claude/hooks/ (the f1 staging dir is gone;
# git log is the archive). Run: bash tooling/selfheal/batteries/battery-compaction.sh
set -uo pipefail
# a battery is SYNTHETIC traffic whoever starts it — never a real-traffic shadow event
export HOOK_SHADOW_SKIP=1

here="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
root="$(git -C "$here" rev-parse --show-toplevel)"
HOOKS_DIR="${HOOKS_DIR:-$root/.claude/hooks}"
SNAP_HOOK="$HOOKS_DIR/pre_compact_snapshot.sh"
RESTORE_HOOK="$HOOKS_DIR/session_start_compact_restore.sh"
fails=0

check() { # check <name> <condition-result>
  if [ "$2" = "0" ]; then echo "PASS  $1"; else echo "FAIL  $1"; fails=$((fails + 1)); fi
}

sandbox=$(mktemp -d)
trap 'rm -rf "$sandbox"' EXIT
export CLAUDE_PROJECT_DIR="$sandbox"
dir="$sandbox/docs/compact-snapshots"

# --- 1. PreCompact with a real transcript -> snapshot + pointer ---------------
transcript="$sandbox/live.jsonl"
printf '{"type":"assistant"}\n' > "$transcript"
printf '{"session_id":"sessA","transcript_path":"%s","trigger":"manual"}' \
  "$transcript" | bash "$SNAP_HOOK" >/dev/null 2>&1
snap_count=$(ls -1 "$dir"/sessA-*.jsonl 2>/dev/null | wc -l)
pointer="$dir/latest-sessA.path"
[ "$snap_count" = "1" ] && [ -f "$pointer" ] && [ -f "$(cat "$pointer")" ]
check "1 snapshot written and pointer resolves" $?

# --- 2. PreCompact with a missing transcript -> exit 0, no files --------------
before=$(ls -1 "$dir" 2>/dev/null | wc -l)
printf '{"session_id":"sessMissing","transcript_path":"/nope/x.jsonl"}' \
  | bash "$SNAP_HOOK" >/dev/null 2>&1
rc=$?
after=$(ls -1 "$dir" 2>/dev/null | wc -l)
[ "$rc" = "0" ] && [ "$before" = "$after" ]
check "2 missing transcript: exit 0, nothing written" $?

# --- 3. Retention is PER SESSION: A keeps 3 newest, B untouched --------------
for n in 1 2 3 4; do
  touch -d "2020-01-0${n} 00:00:00" "$dir/sessA-2020010${n}-000000-auto.jsonl"
done
touch -d "2020-01-01 00:00:00" "$dir/sessB-20200101-000000-auto.jsonl"
printf '{"session_id":"sessA","transcript_path":"%s","trigger":"auto"}' \
  "$transcript" | bash "$SNAP_HOOK" >/dev/null 2>&1
a_left=$(ls -1 "$dir"/sessA-*.jsonl 2>/dev/null | wc -l)
b_left=$(ls -1 "$dir"/sessB-*.jsonl 2>/dev/null | wc -l)
[ "$a_left" = "3" ] && [ "$b_left" = "1" ]
check "3 per-session retention: A=3 (got $a_left), B untouched (got $b_left)" $?

# --- 4. Restore on source=compact -> pointer JSON on stdout ------------------
out=$(printf '{"session_id":"sessA","source":"compact"}' | bash "$RESTORE_HOOK" 2>/dev/null)
grep -q '"hookEventName": "SessionStart"' <<<"$out" \
  && grep -q "$dir/sessA-" <<<"$out"
check "4 restore emits SessionStart context naming the snapshot" $?

# --- 5. Restore on source=startup -> silent -------------------------------
out=$(printf '{"session_id":"sessA","source":"startup"}' | bash "$RESTORE_HOOK" 2>/dev/null)
rc=$?
[ "$rc" = "0" ] && [ -z "$out" ]
check "5 non-compact start: exit 0, empty stdout" $?

echo "---"
if [ "$fails" = "0" ]; then echo "battery-compaction: 5/5 PASS"; exit 0; fi
echo "battery-compaction: $fails FAIL"; exit 1
