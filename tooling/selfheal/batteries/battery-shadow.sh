#!/usr/bin/env bash
# Scenario battery for .claude/hooks/lib-hook-shadow.sh — the shadow dispatcher.
#
# The dispatcher is the highest-blast-radius file in the estate: every decision
# hook sources it, so a bug in it breaks 12 gates at once (design §5 grill 9).
# These scenarios therefore prove the four things it must never get wrong:
#   FAIL-OPEN   — any problem before stdin is read hands control back to the
#                 hook's own body with stdin untouched (invariant I1);
#   FIDELITY    — on the live path the session sees the OLD hook's stdout,
#                 stderr and exit code, byte for byte (grill 9);
#   NO LEAK     — the lib never arms shell options in the hook that sourced it,
#                 and never writes raw hook input into the event log (I7);
#   THE VERDICT — agree / intended / disagree / cand_error / cand_timeout, and
#                 ONLY an undeclared disagreement kills the candidate (§4.4).
#
# Everything runs inside a throwaway git repo under the sandbox — this battery
# NEVER installs a bundle into the real .claude/hooks/.
#   bash tooling/selfheal/batteries/battery-shadow.sh
#   HOOKS_DIR=<dir> bash tooling/selfheal/batteries/battery-shadow.sh
set -uo pipefail

# THE ONE battery that does not export HOOK_SHADOW_SKIP=1 (the C7 law): the
# variable is the thing under test here, so it is managed per scenario. All
# three shadow variables are cleared up front so an engine-launched run
# (batteries.py::_base_env exports HOOK_SHADOW_SKIP=1) tests what a hand run
# tests.
unset HOOK_SHADOW_SKIP HOOK_SHADOW_INNER HOOK_SHADOW_EXEC

here="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
root="$(git -C "$here" rev-parse --show-toplevel)"
HOOKS_DIR="${HOOKS_DIR:-$root/.claude/hooks}"
LIB="$HOOKS_DIR/lib-hook-shadow.sh"
fails=0

check() { # check <name> <condition-result>
  if [ "$2" = "0" ]; then echo "PASS  $1"; else echo "FAIL  $1"; fails=$((fails + 1)); fi
}

# Fixtures live outside every gate's scratch exemption (the battery-c lesson).
sandbox="/var/tmp/battery-shadow-$$"
mkdir -p "$sandbox"
trap 'rm -rf "$sandbox"' EXIT

# The dispatch stanza VERBATIM as the 12 decision hooks carry it. Scenario 2
# fails if the trailing `|| true` is dropped from it.
STANZA=$(cat <<'STANZA_EOF'
# hook-shadow dispatch (selfheal-hook-shadow; drift-locked — do not edit)
_hook_shadow_name=${0##*/}; _hook_shadow_name=${_hook_shadow_name%.sh}
if [ -z "${HOOK_SHADOW_INNER:-}${HOOK_SHADOW_SKIP:-}" ] \
   && [ -d "${0%/*}/shadows/$_hook_shadow_name" ]; then
  . "${0%/*}/lib-hook-shadow.sh" 2>/dev/null && hook_shadow_dispatch "$0" || true
fi
STANZA_EOF
)

write_gate() { # write_gate <path> [set-line] [tail-line]
  # A synthetic decision gate that needs NO external tool but `cat`, so the
  # jq-absent scenario can tell the LIB's degradation from the body's.
  # It echoes its stdin back verbatim — that is how "stdin arrives intact" and
  # "the replay is byte-identical" are asserted.
  local path=$1 setline=${2:-} tail=${3:-}
  {
    echo '#!/bin/bash'
    echo '# synthetic decision gate — battery-shadow fixture'
    [ -n "$setline" ] && echo "$setline"
    printf '%s\n' "$STANZA"
    echo 'INPUT=$(cat)'
    echo 'printf "demo-in:%s\n" "$INPUT"'
    echo 'case "$INPUT" in *blockme*) echo "demo-err: blocked" >&2; exit 2 ;; esac'
    [ -n "$tail" ] && echo "$tail"
    echo 'exit 0'
  } > "$path"
  chmod +x "$path"
}

fresh_repo() { # fresh_repo <name> [set-line] [tail-line] -> echoes repo path
  local name=$1 path="$sandbox/$1"
  mkdir -p "$path/.claude/hooks"
  git -C "$path" init -q
  git -C "$path" config user.email b@b
  git -C "$path" config user.name b
  cp "$LIB" "$path/.claude/hooks/lib-hook-shadow.sh" 2>/dev/null
  write_gate "$path/.claude/hooks/gate.sh" "${2:-}" "${3:-}"
  echo "$path"
}

install_bundle() { # install_bundle <repo> <candidate-kind> <stage> [declared-tags-json]
  local repo=$1 kind=$2 stage=$3 declared=${4:-[]}
  local b="$repo/.claude/hooks/shadows/gate"
  mkdir -p "$b"
  case "$kind" in
    same) write_gate "$b/gate.sh" ;;
    tagged)
      {
        echo '#!/bin/bash'
        echo 'cat >/dev/null'
        echo '[ -n "${HOOK_SHADOW_EXEC:-}" ] \'
        echo '  && echo "HOOK_SHADOW_INTENDED: demo-tag" >&2'
        echo 'echo "demo-err: candidate blocked" >&2'
        echo 'exit 2'
      } > "$b/gate.sh" ;;
    untagged)
      printf '#!/bin/bash\ncat >/dev/null\nexit 2\n' > "$b/gate.sh" ;;
    hanger)
      printf '#!/bin/bash\ncat >/dev/null\nsleep 5\n' > "$b/gate.sh" ;;
    errorer)
      printf '#!/bin/bash\ncat >/dev/null\nexit 3\n' > "$b/gate.sh" ;;
  esac
  chmod +x "$b/gate.sh"
  jq -n --arg s "$stage" --argjson d "$declared" \
    '{stage: $s, repair_id: 1, expected_divergences: $d}' > "$b/shadow.json"
}

payload() { # payload <command-text>
  jq -cn --arg c "$1" '{tool_name: "Bash", session_id: "s-1", tool_input: {command: $c}}'
}

fire() { # fire <repo> <payload> -> echoes rc; stdout -> $sandbox/out, stderr -> $sandbox/err
  bash "$1/.claude/hooks/gate.sh" <<<"$2" > "$sandbox/out" 2> "$sandbox/err"
  echo $?
}

runtime_dir() { # runtime_dir <repo>
  echo "$1/.git/hook-shadow"
}

events() { # events <repo> -> echoes the event count (0 when the log is absent)
  local log; log="$(runtime_dir "$1")/events.jsonl"
  [ -f "$log" ] && wc -l < "$log" | tr -d ' ' || echo 0
}

verdict_of() { # verdict_of <repo> [line-number]
  local log; log="$(runtime_dir "$1")/events.jsonl"
  sed -n "${2:-1}p" "$log" 2>/dev/null | jq -r '.verdict // "none"' 2>/dev/null
}

# --- 1 no bundle: the body decides, stdin is intact, nothing is written ------
r=$(fresh_repo one)
rc=$(fire "$r" "$(payload 'git status')")
[ "$rc" = "0" ] && [ "$(cat "$sandbox/out")" = "demo-in:$(payload 'git status')" ] \
  && [ ! -d "$(runtime_dir "$r")" ]
check "1 fast path: no bundle -> body decides (rc=$rc), stdin intact, nothing written" $?

# --- 2a a `set -e` hook whose lib is missing still decides ------------------
r=$(fresh_repo two-a 'set -euo pipefail')
rm -f "$r/.claude/hooks/lib-hook-shadow.sh"
install_bundle "$r" same shadow
rc=$(fire "$r" "$(payload 'blockme now')")
[ "$rc" = "2" ]
check "2a fail-open: set -e hook + missing lib still blocks (rc=$rc, want 2)" $?

# --- 2b the stanza is `set -e`-safe when the dispatcher RETURNS non-zero ----
# THE C3(a) RED, and the scenario that pins the stanza's trailing `|| true`.
# 2a does NOT pin it: a failing `.` is not the LAST command of the `&&` list, so
# `set -e` exempts it. Only a dispatcher that returns non-zero — the last
# command of that list — reaches the clause. The lib as shipped returns 0 on
# every fast path, so the fixture is a STUB: what is under test here is the
# stanza the 12 decision hooks carry, which must stay safe against ANY future
# return. Without `|| true` the hook exits 1 — a NON-blocking status — and the
# gate silently stops gating.
r=$(fresh_repo two-b 'set -euo pipefail')
printf 'hook_shadow_dispatch() { return 1; }\n' > "$r/.claude/hooks/lib-hook-shadow.sh"
install_bundle "$r" same shadow
rc=$(fire "$r" "$(payload 'blockme now')")
[ "$rc" = "2" ]
check "2b fail-open: set -e hook + a non-zero dispatcher return still blocks (rc=$rc, want 2)" $?

# --- 3 HOOK_SHADOW_SKIP=1 writes no event -----------------------------------
r=$(fresh_repo three)
install_bundle "$r" same shadow
rc=$(HOOK_SHADOW_SKIP=1 bash "$r/.claude/hooks/gate.sh" <<<"$(payload 'git status')" \
  >/dev/null 2>&1; echo $?)
[ "$rc" = "0" ] && [ "$(events "$r")" = "0" ]
check "3 skip: HOOK_SHADOW_SKIP=1 runs no candidate and writes no event (rc=$rc)" $?

# --- 4 replay fidelity: stdout, stderr and exit are byte-identical -----------
r=$(fresh_repo four)
install_bundle "$r" same shadow
p=$(payload 'blockme please')
bash "$r/.claude/hooks/gate.sh" <<<"$p" > "$sandbox/shadow.out" 2> "$sandbox/shadow.err"
rc_shadow=$?
HOOK_SHADOW_INNER=1 bash "$r/.claude/hooks/gate.sh" <<<"$p" \
  > "$sandbox/bare.out" 2> "$sandbox/bare.err"
rc_bare=$?
cmp -s "$sandbox/shadow.out" "$sandbox/bare.out" \
  && cmp -s "$sandbox/shadow.err" "$sandbox/bare.err" \
  && [ "$rc_shadow" = "$rc_bare" ]
check "4 fidelity: stdout/stderr/exit identical through the dispatcher (rc=$rc_shadow)" $?

# --- 5 agreement ------------------------------------------------------------
r=$(fresh_repo five)
install_bundle "$r" same shadow
rc=$(fire "$r" "$(payload 'git status')")
v=$(verdict_of "$r")
[ "$rc" = "0" ] && [ "$v" = "agree" ] && [ "$(events "$r")" = "1" ]
check "5 verdict: matching exit codes -> agree (rc=$rc, verdict=$v)" $?

# --- 6 a DECLARED divergence is counted, never a kill ------------------------
r=$(fresh_repo six)
install_bundle "$r" tagged shadow '[{"tag":"demo-tag","description":"declared"}]'
rc=$(fire "$r" "$(payload 'git status')")
v=$(verdict_of "$r")
[ "$rc" = "0" ] && [ "$v" = "intended" ] \
  && [ ! -e "$(runtime_dir "$r")/gate.disabled" ]
check "6 verdict: a declared tag -> intended, no kill (rc=$rc, verdict=$v)" $?

# --- 7 an UNDECLARED divergence kills on the spot ---------------------------
r=$(fresh_repo seven)
install_bundle "$r" tagged shadow '[]'
rc=$(fire "$r" "$(payload 'git status')")
v=$(verdict_of "$r")
[ "$rc" = "0" ] && [ "$v" = "disagree" ] \
  && [ -e "$(runtime_dir "$r")/gate.disabled" ] \
  && ls "$(runtime_dir "$r")"/disagree-*-gate.json >/dev/null 2>&1
check "7 verdict: an undeclared tag -> disagree + flag + quarantine, old still decides (rc=$rc, verdict=$v)" $?

# --- 8 a flagged hook stops running its candidate ----------------------------
rc=$(fire "$r" "$(payload 'blockme now')")
[ "$rc" = "2" ] && [ "$(events "$r")" = "1" ]
check "8 kill: after the flag the candidate stops, the hook still decides (rc=$rc)" $?

# --- 9 candidate timeout and candidate error are budgeted, never kills -------
r=$(fresh_repo nine)
install_bundle "$r" hanger shadow
rc=$(fire "$r" "$(payload 'git status')")
v=$(verdict_of "$r")
[ "$rc" = "0" ] && [ "$v" = "cand_timeout" ] \
  && [ ! -e "$(runtime_dir "$r")/gate.disabled" ]
check "9a verdict: a hanging candidate -> cand_timeout, no kill (rc=$rc, verdict=$v)" $?

r=$(fresh_repo nine-b)
install_bundle "$r" errorer shadow
rc=$(fire "$r" "$(payload 'git status')")
v=$(verdict_of "$r")
[ "$rc" = "0" ] && [ "$v" = "cand_error" ] \
  && [ ! -e "$(runtime_dir "$r")/gate.disabled" ]
check "9b verdict: a crashing candidate -> cand_error, no kill (rc=$rc, verdict=$v)" $?

# --- 10 `$0` with no slash falls through ------------------------------------
r=$(fresh_repo ten)
install_bundle "$r" untagged shadow
rc=$(cd "$r/.claude/hooks" && bash gate.sh <<<"$(payload 'git status')" >/dev/null 2>&1; echo $?)
[ "$rc" = "0" ] && [ "$(events "$r")" = "0" ]
check "10 fast path: a slash-less \$0 falls through, no event (rc=$rc)" $?

# --- 11 no recursion: one firing writes exactly one event -------------------
r=$(fresh_repo eleven)
install_bundle "$r" same shadow
rc=$(fire "$r" "$(payload 'git status')")
[ "$(events "$r")" = "1" ]
check "11 no recursion: one firing -> exactly 1 event (got $(events "$r"))" $?

# --- 12 the event carries no raw input and stays under PIPE_BUF -------------
r=$(fresh_repo twelve)
install_bundle "$r" same shadow
rc=$(fire "$r" "$(payload 'git status --porcelain SECRETVALUE')")
log="$(runtime_dir "$r")/events.jsonl"
! grep -q SECRETVALUE "$log" \
  && awk 'length($0) >= 1024 { bad = 1 } END { exit bad + 0 }' "$log"
check "12 no raw input: the event omits the payload and stays < 1024 bytes" $?

# --- 13 jq absent: degrade to the body, never a block -----------------------
mkdir -p "$sandbox/bin"
for b in bash cat cmp cut date git grep head ls mkdir mktemp rm sed sha256sum \
         sleep timeout touch tr wc; do
  p=$(command -v "$b") && ln -sf "$p" "$sandbox/bin/$b"
done
r=$(fresh_repo thirteen)
install_bundle "$r" untagged shadow
p=$(payload 'blockme now')
rc=$(env -i PATH="$sandbox/bin" HOME="$sandbox" bash "$r/.claude/hooks/gate.sh" \
  <<<"$p" >/dev/null 2>&1; echo $?)
[ "$rc" = "2" ] && [ "$(events "$r")" = "0" ]
check "13 degrade: no jq on PATH -> the body decides, no event (rc=$rc, want 2)" $?

# --- 14 the lib never arms shell options in the hook that sourced it --------
# A sourced `set -u` runs in the CALLER's shell. After a kill the bundle stays
# on disk with the flag set until Saturday removes it, so this fast-path return
# — through the source — is the common state for up to a week.
r=$(fresh_repo fourteen '' 'echo "tail=[$SOME_UNSET_VAR]"')
install_bundle "$r" same shadow
mkdir -p "$(runtime_dir "$r")"
touch "$(runtime_dir "$r")/gate.disabled"
rc=$(fire "$r" "$(payload 'git status')")
[ "$rc" = "0" ] && grep -q 'tail=\[\]' "$sandbox/out"
check "14 no leak: a fast-path return leaves set -u unarmed in the caller (rc=$rc)" $?

# --- 15a warn visibility: old stdout non-empty -> the warning rides stderr ---
# The warn rung is the ladder's ONE user-visible feature before enforce; a
# declared (intended) divergence must surface WITHOUT touching the replayed
# stdout, or the session would read a corrupted hook reply.
r=$(fresh_repo fifteen_a)
install_bundle "$r" tagged warn '[{"tag":"demo-tag","description":"declared"}]'
p=$(payload 'git status')
bash "$r/.claude/hooks/gate.sh" <<<"$p" > "$sandbox/warn_a.out" 2> "$sandbox/warn_a.err"
rc=$?
HOOK_SHADOW_INNER=1 bash "$r/.claude/hooks/gate.sh" <<<"$p" \
  > "$sandbox/warn_bare.out" 2>/dev/null
grep -q 'hook-shadow (warn)' "$sandbox/warn_a.err" \
  && cmp -s "$sandbox/warn_a.out" "$sandbox/warn_bare.out" \
  && [ "$rc" = "0" ]
check "15a warn: a non-agree surfaces on stderr, stdout stays the old hook's (rc=$rc)" $?

# --- 15b warn visibility: silent old stdout -> ONE systemMessage line --------
r=$(fresh_repo fifteen_b)
{
  echo '#!/bin/bash'
  printf '%s\n' "$STANZA"
  echo 'cat >/dev/null'
  echo 'exit 0'
} > "$r/.claude/hooks/gate.sh"
chmod +x "$r/.claude/hooks/gate.sh"
install_bundle "$r" tagged warn '[{"tag":"demo-tag","description":"declared"}]'
out=$(bash "$r/.claude/hooks/gate.sh" <<<"$(payload 'git status')" 2>/dev/null)
printf '%s\n' "$out" | grep -q '"systemMessage"' \
  && [ "$(printf '%s\n' "$out" | wc -l)" = "1" ]
check "15b warn: silent old stdout -> the systemMessage is the only stdout line" $?

echo
if [ "$fails" -eq 0 ]; then
  echo "battery-shadow: ALL PASS"
  exit 0
fi
echo "battery-shadow: $fails FAILED"
exit 1
