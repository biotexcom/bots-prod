#!/usr/bin/env bash
# Scenario battery for the three git-safety gates:
# block-git-push.sh · block-dangerous-git.sh · block-commit-on-reviewer-worktrees.sh
#
# Each gate is a DENYLIST and says so in its own header ("best-effort
# self-guard, NOT a hard security boundary") — so these scenarios prove the
# three things a denylist must get right: it blocks the plain form, it passes
# innocent traffic, and it does not false-trip on a quoted mention.
#
# HOOKS_DIR-parameterized; nothing installed is touched.
#   bash tooling/selfheal/batteries/battery-git-guards.sh
#   HOOKS_DIR=<dir> bash tooling/selfheal/batteries/battery-git-guards.sh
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

# Fixtures live outside every gate's scratch exemption (the battery-c lesson).
sandbox="/var/tmp/battery-git-guards-$$"
mkdir -p "$sandbox"
trap 'rm -rf "$sandbox"' EXIT

run_hook() { # run_hook <hook> <command> [cwd] -> echoes exit code
  local payload
  payload=$(jq -cn --arg c "$2" --arg d "${3:-$sandbox}" \
    '{tool_name:"Bash", tool_input:{command:$c}, cwd:$d}')
  bash "$HOOKS_DIR/$1" <<<"$payload" >/dev/null 2>&1
  echo $?
}

new_repo() { # new_repo <name> -> echoes path
  local path="$sandbox/$1"
  mkdir -p "$path"
  git -C "$path" init -q
  git -C "$path" config user.email b@b; git -C "$path" config user.name b
  echo x > "$path/f.md"
  git -C "$path" add -A >/dev/null 2>&1
  git -C "$path" commit -qm init >/dev/null 2>&1
  echo "$path"
}

# --- block-git-push ---------------------------------------------------------
rc=$(run_hook block-git-push.sh "git push origin main")
[ "$rc" = "2" ]; check "1 push: plain \`git push\` blocked (rc=$rc, want 2)" $?

rc=$(run_hook block-git-push.sh "git status")
[ "$rc" = "0" ]; check "2 push: \`git status\` passes (rc=$rc)" $?

rc=$(run_hook block-git-push.sh 'echo "remember to git push later"')
[ "$rc" = "0" ]; check "3 push: quoted mention does not false-trip (rc=$rc)" $?

rc=$(run_hook block-git-push.sh "cd x && git push")
[ "$rc" = "2" ]; check "4 push: chained \`&& git push\` blocked (rc=$rc, want 2)" $?

# --- block-dangerous-git ----------------------------------------------------
rc=$(run_hook block-dangerous-git.sh "git reset --hard origin/main")
[ "$rc" = "2" ]; check "5 danger: \`reset --hard\` blocked (rc=$rc, want 2)" $?

rc=$(run_hook block-dangerous-git.sh "git checkout .")
[ "$rc" = "2" ]; check "6 danger: \`checkout .\` blocked (rc=$rc, want 2)" $?

rc=$(run_hook block-dangerous-git.sh "git clean -fd")
[ "$rc" = "2" ]; check "7 danger: \`clean -f\` blocked (rc=$rc, want 2)" $?

rc=$(run_hook block-dangerous-git.sh "git log --oneline -5")
[ "$rc" = "0" ]; check "8 danger: \`git log\` passes (rc=$rc)" $?

rc=$(run_hook block-dangerous-git.sh 'git commit -m "undo the git reset --hard"')
[ "$rc" = "0" ]; check "9 danger: quoted mention does not false-trip (rc=$rc)" $?

# --- block-commit-on-reviewer-worktrees -------------------------------------
main_repo=$(new_repo main)
rc=$(run_hook block-commit-on-reviewer-worktrees.sh "git commit -m x" "$main_repo")
[ "$rc" = "0" ]; check "10 reviewer: commit from a clean checkout allowed (rc=$rc)" $?

# A leftover agent-* reviewer worktree is a second full checkout on disk.
git -C "$main_repo" worktree add -q -b agent-review-1 \
  "$main_repo/.claude/worktrees/agent-review-1" >/dev/null 2>&1
rc=$(run_hook block-commit-on-reviewer-worktrees.sh "git commit -m x" "$main_repo")
[ "$rc" = "2" ]; check "11 reviewer: leftover agent-* worktree blocks the commit (rc=$rc, want 2)" $?

rc=$(run_hook block-commit-on-reviewer-worktrees.sh "git status" "$main_repo")
[ "$rc" = "0" ]; check "12 reviewer: a non-commit command is never gated (rc=$rc)" $?

# A NAMED aux worktree (claude --worktree <name>) must NOT match the pattern.
git -C "$main_repo" worktree remove --force \
  "$main_repo/.claude/worktrees/agent-review-1" >/dev/null 2>&1
git -C "$main_repo" worktree add -q -b worktree-aux \
  "$main_repo/.claude/worktrees/aux" >/dev/null 2>&1
rc=$(run_hook block-commit-on-reviewer-worktrees.sh "git commit -m x" "$main_repo")
[ "$rc" = "0" ]; check "13 reviewer: a NAMED aux worktree does not match agent-* (rc=$rc)" $?

echo
if [ "$fails" -eq 0 ]; then
  echo "battery-git-guards: ALL PASS"
  exit 0
fi
echo "battery-git-guards: $fails FAILED"
exit 1
