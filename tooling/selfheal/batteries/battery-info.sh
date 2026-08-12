#!/usr/bin/env bash
# Smoke battery for the INFO-class hook: skill-eval.sh.
#
# skill-eval.sh injects the skill catalogue into a prompt. It decides nothing
# and blocks nothing, so there is no block/pass pair to assert — the failure
# mode is different: it either stops emitting (the catalogue silently vanishes
# from every prompt) or it starts exiting non-zero (which would break the
# UserPromptSubmit path). Both are smoke-detectable, and that is what this
# battery is for. It stays deliberately thin: asserting the CONTENT of the
# catalogue would just re-implement the hook.
#
# HOOKS_DIR-parameterized; nothing installed is touched.
#   bash tooling/selfheal/batteries/battery-info.sh
#   HOOKS_DIR=<dir> bash tooling/selfheal/batteries/battery-info.sh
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

payload='{"session_id":"battery","prompt":"do a thing","cwd":"'"$root"'"}'

out=$(printf '%s' "$payload" | bash "$HOOKS_DIR/skill-eval.sh" 2>/dev/null)
rc=$?
[ "$rc" = "0" ]
check "1 skill-eval: exits 0 on a normal prompt (rc=$rc)" $?

[ -n "$out" ]
check "2 skill-eval: emits a non-empty prompt block ($(printf '%s' "$out" | wc -c) bytes)" $?

grep -q "GLOBAL SKILLS" <<<"$out"
check "3 skill-eval: the block names its GLOBAL SKILLS section" $?

# The catalogue is only useful if it actually lists skills with their paths;
# an empty enumeration is the silent-death mode this smoke test exists for.
[ "$(grep -c 'Path:' <<<"$out")" -gt 0 ]
check "4 skill-eval: at least one skill is listed with its Path ($(grep -c 'Path:' <<<"$out") found)" $?

# A syntax error would break EVERY prompt, so parse-check the file itself.
bash -n "$HOOKS_DIR/skill-eval.sh" 2>/dev/null
check "5 skill-eval: the script parses (bash -n)" $?

echo
if [ "$fails" -eq 0 ]; then
  echo "battery-info: ALL PASS"
  exit 0
fi
echo "battery-info: $fails FAILED"
exit 1
