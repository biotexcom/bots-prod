#!/usr/bin/env bash
# Scenario battery for the three accountability gates beyond battery-c's reach:
# require-selfverify.sh · require-selfcheck-stamp.sh · require-agent-model-tag.sh
#
# All three are ACCOUNTABILITY bars, not truth bars: they make skipping a step
# a conscious act with a trail. So each scenario pair proves the gate blocks
# the silent skip and passes the honest path.
#
# HOOKS_DIR-parameterized; nothing installed is touched.
#   bash tooling/selfheal/batteries/battery-gates.sh
#   HOOKS_DIR=<dir> bash tooling/selfheal/batteries/battery-gates.sh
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

sandbox="/var/tmp/battery-gates-$$"
mkdir -p "$sandbox"
trap 'rm -rf "$sandbox"' EXIT

new_repo() { # new_repo <name> -> echoes path
  local path="$sandbox/$1"
  mkdir -p "$path"
  git -C "$path" init -q
  git -C "$path" config user.email b@b; git -C "$path" config user.name b
  echo x > "$path/seed.md"
  git -C "$path" add -A >/dev/null 2>&1
  git -C "$path" commit -qm init >/dev/null 2>&1
  echo "$path"
}

run_bash_hook() { # run_bash_hook <hook> <command> <cwd> -> echoes exit code
  local payload
  payload=$(jq -cn --arg c "$2" --arg d "$3" \
    '{tool_name:"Bash", tool_input:{command:$c}, cwd:$d}')
  bash "$HOOKS_DIR/$1" <<<"$payload" >/dev/null 2>&1
  echo $?
}

run_agent_hook() { # run_agent_hook <description> [model] -> echoes exit code
  local payload
  if [ -n "${2:-}" ]; then
    payload=$(jq -cn --arg d "$1" --arg m "$2" \
      '{tool_name:"Agent", tool_input:{description:$d, model:$m}}')
  else
    payload=$(jq -cn --arg d "$1" '{tool_name:"Agent", tool_input:{description:$d}}')
  fi
  bash "$HOOKS_DIR/require-agent-model-tag.sh" <<<"$payload" >/dev/null 2>&1
  echo $?
}

# A COMPLETE block names every gate require-selfverify.sh demands. Keeping the
# full list here is the point: if dev-plan gains a gate and the hook learns it,
# this fixture goes red and the battery says so.
_COMPLETE_SELFVERIFY=$(cat <<'EOF'
# A plan

## Self-verify (gate — Plan)

- [x] CONSISTENCY: PASS — everything agrees.
- [x] COMPLETENESS: PASS — no orphans.
- [x] GRANULARITY: PASS — tasks are bite-sized.
- [x] DEPENDENCY: PASS — the graph is topological.
- [x] TESTABILITY: PASS — every task names its test.
- [x] FRESH-EXECUTOR: PASS — nothing is left to guess.
- [x] SAFETY: PASS — every step rolls back.
- [x] OBSERVABILITY: PASS — paired events named.
- [x] ERROR-SURFACING: PASS — every failure path logs.
- [x] GROUND-TRUTH: PASS — every dep cited.
- [x] CROSS-REFS: PASS — every pointer resolves.
- [x] RED-FIXTURES: PASS — every RED claim proven.
- [x] PATH-PIN: PASS — every cited path exists.
- [x] BLAST-GREP: PASS — every invalidated count named.
- [x] REUSE-CATALOG: PASS — cards read, neighbours named.
EOF
)

# --- require-selfverify -----------------------------------------------------
r1=$(new_repo selfverify)
mkdir -p "$r1/docs/development/plans"
printf '# A plan\n\n## Self-verify (gate — Plan)\n\n- [ ] CONSISTENCY: not done\n' \
  > "$r1/docs/development/plans/2026-01-01-x-plan.md"
git -C "$r1" add -A >/dev/null 2>&1
rc=$(run_bash_hook require-selfverify.sh "git commit -m x" "$r1")
[ "$rc" = "2" ]; check "1 selfverify: an unchecked '- [ ]' blocks the commit (rc=$rc, want 2)" $?

printf '%s\n' "$_COMPLETE_SELFVERIFY" > "$r1/docs/development/plans/2026-01-01-x-plan.md"
git -C "$r1" add -A >/dev/null 2>&1
rc=$(run_bash_hook require-selfverify.sh "git commit -m x" "$r1")
[ "$rc" = "0" ]; check "2 selfverify: a complete block passes (rc=$rc)" $?

printf '# A plan\n\nNo self-verify heading at all.\n' \
  > "$r1/docs/development/plans/2026-01-01-x-plan.md"
git -C "$r1" add -A >/dev/null 2>&1
rc=$(run_bash_hook require-selfverify.sh "git add -A && git commit -m x" "$r1")
[ "$rc" != "0" ]; check "3 selfverify: a combined add+commit is still gated (rc=$rc, want non-0)" $?

# --- require-selfcheck-stamp ------------------------------------------------
r2=$(new_repo selfcheck)
mkdir -p "$r2/.claude/skills/harden-skill"
echo "x" > "$r2/.claude/skills/harden-skill/SKILL.md"
git -C "$r2" add -A >/dev/null 2>&1
rc=$(run_bash_hook require-selfcheck-stamp.sh "git commit -m x" "$r2")
[ "$rc" = "2" ]; check "4 selfcheck: harden-skill staged without the stamp blocks (rc=$rc, want 2)" $?

mkdir -p "$r2/others/harden"; touch "$r2/others/harden/selfcheck-pass"
rc=$(run_bash_hook require-selfcheck-stamp.sh "git commit -m x" "$r2")
[ "$rc" = "0" ]; check "5 selfcheck: with the stamp present it passes (rc=$rc)" $?

r3=$(new_repo selfcheck-unrelated)
echo y > "$r3/other.md"; git -C "$r3" add -A >/dev/null 2>&1
rc=$(run_bash_hook require-selfcheck-stamp.sh "git commit -m x" "$r3")
[ "$rc" = "0" ]; check "6 selfcheck: a commit touching no harden-skill file is never gated (rc=$rc)" $?

# --- require-agent-model-tag ------------------------------------------------
rc=$(run_agent_hook "Find the stale citations")
[ "$rc" = "2" ]; check "7 model-tag: an untagged dispatch blocks (rc=$rc, want 2)" $?

rc=$(run_agent_hook "Find the stale citations [sonnet]")
[ "$rc" = "0" ]; check "8 model-tag: a tagged dispatch passes (rc=$rc)" $?

rc=$(run_agent_hook "Deep review [sonnet]" "opus")
[ "$rc" = "2" ]; check "9 model-tag: tag contradicting the model param blocks (rc=$rc, want 2)" $?

rc=$(run_agent_hook "Deep review [opus]" "opus")
[ "$rc" = "0" ]; check "10 model-tag: tag matching the model param passes (rc=$rc)" $?

echo
if [ "$fails" -eq 0 ]; then
  echo "battery-gates: ALL PASS"
  exit 0
fi
echo "battery-gates: $fails FAILED"
exit 1
