#!/usr/bin/env bash
# Scenario battery for the f1 hook batch B: numbers line, config watchman + sha
# cross-pin, worktree-exemption removal, hand-off self-review gate.
# Every scenario runs against the INSTALLED hooks in .claude/hooks/ (the f1
# staging dir is gone; git log is the archive). Nothing installed is touched —
# hooks are copied into a tmp sandbox or probed read-only. Run from the repo root:
#   bash tooling/selfheal/batteries/battery-b.sh
set -uo pipefail
# a battery is SYNTHETIC traffic whoever starts it — never a real-traffic shadow event
export HOOK_SHADOW_SKIP=1

here="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
root="$(git -C "$here" rev-parse --show-toplevel)"
HOOKS_DIR="${HOOKS_DIR:-$root/.claude/hooks}"
fails=0

check() { # check <name> <condition-result>
  if [ "$2" = "0" ]; then echo "PASS  $1"; else echo "FAIL  $1"; fails=$((fails + 1)); fi
}

sandbox=$(mktemp -d)
trap 'rm -rf "$sandbox"' EXIT

# --- 1. session-start without psql -> the date line only ---------------------
# A PATH holding `date` but NOT `psql` — the honest "no selfheal DB tooling" case.
mkdir -p "$sandbox/bin"
ln -sf "$(command -v date)" "$sandbox/bin/date"
out=$(PATH="$sandbox/bin" /bin/bash "$HOOKS_DIR/session-start.sh" 2>/dev/null)
[ "$(printf '%s\n' "$out" | wc -l)" = "1" ] && grep -q '^Today: ' <<<"$out"
check "1 no psql: date line only, no selfheal line" $?

# --- 2. session-start against the LIVE selfheal DB ---------------------------
if psql -d selfheal -tAc 'select 1' >/dev/null 2>&1; then
  out=$(bash "$HOOKS_DIR/session-start.sh" 2>/dev/null)
  grep -qE '^selfheal: doors=[a-z]+ open=[0-9]+ unreported-fixed=[0-9]+$' <<<"$out"
  check "2 live DB: numbers line printed [$(grep '^selfheal:' <<<"$out")]" $?
else
  echo "SKIP  2 live selfheal DB absent"
fi

# --- 3. watchman: matching stamp passes, tampered content blocks -------------
wt="$sandbox/wt"
mkdir -p "$wt/.claude/hooks"
git -C "$wt" init -q 2>/dev/null || git init -q "$wt"
printf '{"a":1}\n' > "$wt/.claude/settings.json"
printf '{"b":2}\n' > "$wt/.claude/settings.local.json"
printf '#!/bin/bash\nexit 0\n' > "$wt/.claude/hooks/some-hook.sh"
cp "$HOOKS_DIR/lib-config-sha.sh" "$wt/.claude/hooks/lib-config-sha.sh"
cp "$HOOKS_DIR/config-change-watchman.sh" "$wt/.claude/hooks/config-change-watchman.sh"
CLAUDE_PROJECT_DIR="$wt" bash "$wt/.claude/hooks/lib-config-sha.sh" \
  > "$wt/.claude/approved-config.sha256"
printf '{"source":"project_settings"}' \
  | CLAUDE_PROJECT_DIR="$wt" bash "$wt/.claude/hooks/config-change-watchman.sh" \
    >/dev/null 2>&1
ok_rc=$?
printf '{"a":2}\n' > "$wt/.claude/settings.json"
msg=$(printf '{"source":"project_settings"}' \
  | CLAUDE_PROJECT_DIR="$wt" bash "$wt/.claude/hooks/config-change-watchman.sh" 2>&1 >/dev/null)
bad_rc=$?
[ "$ok_rc" = "0" ] && [ "$bad_rc" = "2" ] && grep -q 'approved-config' <<<"$msg"
check "3 watchman: match exit 0, tampered exit 2 naming approved-config" $?

# --- 3b. cross-implementation pin on the REAL repo (read-only) ---------------
if [ -f "$root/.claude/approved-config.sha256" ]; then
  computed=$(CLAUDE_PROJECT_DIR="$root" bash "$HOOKS_DIR/lib-config-sha.sh" | tr -d '[:space:]')
  stamped=$(tr -d '[:space:]' < "$root/.claude/approved-config.sha256")
  [ "$computed" = "$stamped" ]
  check "3b bash sha == committed manifest (Python-generated)" $?
else
  echo "FAIL  3b manifest missing"; fails=$((fails + 1))
fi

# --- 4. harden-marker: worktree path no longer exempt ------------------------
hm="$HOOKS_DIR/require-harden-marker.sh"
repo="$sandbox/repo"; mkdir -p "$repo"; git init -q "$repo"
probe() { # probe <file_path> ; echoes exit code
  printf '{"tool_input":{"file_path":"%s"},"cwd":"%s"}' "$1" "$repo" \
    | bash "$hm" >/dev/null 2>&1
  echo $?
}
wt_path="$repo/.claude/worktrees/x/.claude/rules/y.md"
rc_new=$(probe "$wt_path")
# The PRE-patch baseline must not be read from the installed hook — after the install
# that file IS the patched one and the flip proof would silently compare a hook with
# itself. The staged .diff was deleted with the f1 batch dir, so reconstruct the old
# version from git history: the parent of the install commit (672250ba = f1 T14).
old_hook="$sandbox/require-harden-marker.sh.old"
git -C "$root" show '672250ba^:.claude/hooks/require-harden-marker.sh' > "$old_hook" 2>/dev/null \
  || cp "$HOOKS_DIR/require-harden-marker.sh" "$old_hook"
grep -q '\.claude/worktrees/' "$old_hook" \
  || { echo "FAIL  4 baseline reconstruction lost the worktree exemption"; fails=$((fails + 1)); }
rc_old=$(printf '{"tool_input":{"file_path":"%s"},"cwd":"%s"}' "$wt_path" "$repo" \
  | bash "$old_hook" >/dev/null 2>&1; echo $?)
mkdir -p "$repo/others/harden"
# `form:` became MANDATORY on 2026-08-03 (the hook's own completeness check);
# this scenario kept writing the pre-2026-08-03 marker, so it asserted that a
# marker the hook must reject would be accepted — the battery was wrong, not
# the hook. Runs 75-79 read the resulting red as `battery_infra_red` and
# parked repair 791 three times over a scenario nobody could ever satisfy.
printf 'target: x\ndate: today\ndocs-fetch: https://code.claude.com/docs/en/hooks\nform: test — battery fixture\n' \
  > "$repo/others/harden/marker.md"
rc_marked=$(probe "$wt_path")
rm -rf "$repo/others"
rc_dry=$(probe "$repo/.claude/skills/dry/SKILL.md")
rc_surface=$(probe "$repo/ai/surfaces/qa-assistant/x.md")
[ "$rc_old" = "0" ] && [ "$rc_new" = "2" ] && [ "$rc_marked" = "0" ] \
  && [ "$rc_dry" = "0" ] && [ "$rc_surface" = "0" ]
check "4 worktree edit: 0 today -> 2 patched; marker/dry/ai-surfaces still 0" $?

# --- 5. ledger gate: hand-off needs a NON-EMPTY '## Self-review' -------------
gate_dir="$sandbox/gate"; mkdir -p "$gate_dir"
cp "$HOOKS_DIR/dev-ledger-gate.sh" "$gate_dir/dev-ledger-gate.sh"
cp "$HOOKS_DIR/commit-ledger-gate.sh" "$gate_dir/commit-ledger-gate.sh"
cp "$HOOKS_DIR/lib-git-classify.sh" "$gate_dir/lib-git-classify.sh"
chmod +x "$gate_dir"/*.sh
hrepo="$sandbox/hrepo"; mkdir -p "$hrepo/docs/development/handoff"; git init -q "$hrepo"
printf '## Step ledger\n- [x] Step 1: DONE — evidence\n  look-back: re-checked everything\n' \
  > "$hrepo/docs/development/ledger.md"
stage_handoff() { # stage_handoff <body>
  printf '%s' "$1" > "$hrepo/docs/development/handoff/p.md"
  git -C "$hrepo" add -A >/dev/null 2>&1
}
gate_rc() {
  printf '{"tool_input":{"command":"git commit -m x"},"cwd":"%s"}' "$hrepo" \
    | bash "$gate_dir/dev-ledger-gate.sh" >/dev/null 2>&1
  echo $?
}
stage_handoff '## NOT DONE / residual
- none — honestly

## NEXT
Post-work
'
rc_missing=$(gate_rc)
stage_handoff '## NOT DONE / residual
- none — honestly

## Self-review

## NEXT
Post-work
'
rc_empty=$(gate_rc)
stage_handoff '## NOT DONE / residual
- none — honestly

## Self-review
- clean pass — plan, ledger and diff re-read

## NEXT
Post-work
'
rc_filled=$(gate_rc)
[ "$rc_missing" = "2" ] && [ "$rc_empty" = "2" ] && [ "$rc_filled" = "0" ]
check "5 self-review gate: missing=2 empty=2 filled=0 (got $rc_missing/$rc_empty/$rc_filled)" $?

echo "---"
if [ "$fails" = "0" ]; then echo "battery-b: ALL PASS"; exit 0; fi
echo "battery-b: $fails FAIL"; exit 1
