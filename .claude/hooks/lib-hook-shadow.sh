#!/usr/bin/env bash
# hook-shadow dispatcher (selfheal-hook-shadow design §4.1) — sourced by every
# DECISION hook through the drift-locked stanza near the top of its file
# (after the shebang and the hook's own header, before its business logic).
#
# WHAT IT IS FOR. A machine-authored hook fix cannot be proven by its scenario
# battery alone: the battery feeds fake stdin to a shell the real event never
# spawns, so a hook that reads its own process context is judged on the one
# thing the battery fakes (process.md §Hard boundaries, repair 258). The fixed
# candidate is therefore installed as a full BUNDLE beside the still-enforcing
# live hook; on every real firing both run on the same live input and the same
# process topology; only the OLD one decides; the exit codes are compared and
# one short JSONL event is logged. Clean real-traffic windows promote the
# candidate shadow -> warn -> enforce; ONE undeclared disagreement disables it
# on the spot.
#
# THE FAIL-OPEN LAW (invariant I1 — the reason this file may be sourced by 12
# gates at once). Ordered, and every branch below obeys it:
#   * BEFORE stdin is read, ANY problem — no bundle, no jq, an unreadable
#     shadow.json, an unresolvable git dir — returns control to the hook's own
#     body with stdin UNTOUCHED. The shadow can never block or break a session.
#   * AFTER stdin is read, the OLD self-exec is authoritative: a candidate that
#     crashes, hangs or disagrees is a logged verdict, never an influence.
#   * A logging failure is swallowed (`|| true`): losing one event costs an
#     event, never a decision.
#   * The ONE fail-closed case is the gate's own law — if the OLD hook cannot
#     be re-executed after stdin was consumed, exit 2 rather than pass an
#     ungated write through.
#
# SHELL OPTIONS ARE SET INSIDE THE FUNCTION AND RESTORED. `.` runs in the
# CALLER's shell, so a top-level `set -u` here would arm every hook that
# sources this file: proven 2026-08-12, such a hook dies with `unbound
# variable` and exit 1 — a non-blocking status — instead of reaching its own
# decision, i.e. the gate silently stops gating. That path is routine, not
# exotic: after a kill the bundle stays on disk with its `.disabled` flag until
# Saturday removes it, so every firing in that window returns through the
# source. Pinned by battery-shadow scenario 14. `set -e` is never used at all.
#
# EXTERNAL TOOLS: jq, git and mktemp are checked BEFORE stdin is read, so
# their absence degrades to the fast path (`command -v jq` first because the
# event, the stage read and the allowlist all need it). cat, timeout,
# sha256sum and date are used AFTER that point: a missing cat while buffering
# stdin is the ONE fail-closed case of the law above; a missing timeout makes
# the candidate's run a `cand_error` (budgeted, never a kill); sha256sum and
# date only degrade a field inside the event/quarantine writers.
#
# HOUSE RULE (design §4.8, invariant I8): this lib NEVER rides its own ladder —
# its manifest entry carries `shadow: false`. A mechanism must not verify its
# own repair; its changes are battery + hand live-fire, like the gate scripts
# that check the other doors.

hook_shadow_dispatch() { # hook_shadow_dispatch <hook-file-path>
  # Returns (stdin untouched) on every fast path; EXITS the process with the
  # old hook's code when it handled the firing. The caller's `|| true` swallows
  # whatever status a fast path returns.
  local _opts _rc
  _opts=$(set +o)
  set -uo pipefail
  _hook_shadow_main "${1:-}"
  _rc=$?
  eval "$_opts" 2>/dev/null || true
  return "$_rc"
}

_hook_shadow_main() { # _hook_shadow_main <hook-file-path>
  local hook=$1 dir name bundle cand common run stage
  [ -n "$hook" ] || return 0
  # `${0%/*}` equals `$0` when the path carries no slash — the -d test below is
  # then false and the hook falls through (battery-shadow §10).
  dir=${hook%/*}
  [ "$dir" = "$hook" ] && dir=.
  name=${hook##*/}
  name=${name%.sh}
  # Feature-absent degrades, cheapest first. Each is a `return`, never a block.
  [ -n "${HOOK_SHADOW_INNER:-}${HOOK_SHADOW_SKIP:-}" ] && return 0
  command -v jq >/dev/null 2>&1 || return 0
  bundle="$dir/shadows/$name"
  cand="$bundle/$name.sh"
  [ -f "$cand" ] && [ -f "$bundle/shadow.json" ] || return 0
  # The runtime records live in the COMMON git dir — ONE home for the main
  # checkout and every linked worktree, so a kill flag written by any session
  # stops the candidate park-wide (design §5 grill 5, the checkout-claim
  # journal precedent).
  common=$(git -C "$dir" rev-parse --path-format=absolute --git-common-dir 2>/dev/null) \
    || return 0
  [ -n "$common" ] && [ -d "$common" ] || return 0
  run="$common/hook-shadow"
  [ -e "$run/$name.disabled" ] && return 0
  stage=$(jq -r '.stage // empty' "$bundle/shadow.json" 2>/dev/null) || return 0
  case "$stage" in
    shadow | warn) ;;
    *) return 0 ;;   # `enforce` is not an on-disk stage: the engine swaps, never the lib
  esac
  _hook_shadow_live "$hook" "$name" "$cand" "$bundle" "$run" "$stage"
}

_hook_shadow_live() { # <hook> <name> <candidate> <bundle> <run-dir> <stage>
  local hook=$1 name=$2 cand=$3 bundle=$4 run=$5 stage=$6
  local tmp old_rc cand_rc verdict tag started cand_ms
  tmp=$(mktemp -d 2>/dev/null) || return 0          # still before stdin: degrade
  # From here stdin is consumed, so every exit below replays the old result.
  cat > "$tmp/in" \
    || { rm -rf "$tmp"
         echo "BLOCKED - hook-shadow: cannot buffer hook input (fail-closed)" >&2
         exit 2; }
  if [ ! -r "$hook" ]; then
    rm -rf "$tmp"
    echo "BLOCKED - hook-shadow: cannot re-exec $hook (fail-closed)" >&2
    exit 2
  fi
  HOOK_SHADOW_INNER=1 bash "$hook" < "$tmp/in" > "$tmp/o.out" 2> "$tmp/o.err"
  old_rc=$?
  started=$(_hook_shadow_ms)
  HOOK_SHADOW_INNER=1 HOOK_SHADOW_EXEC=1 timeout 2 bash "$cand" < "$tmp/in" \
    > "$tmp/c.out" 2> "$tmp/c.err"
  cand_rc=$?
  cand_ms=$(($(_hook_shadow_ms) - started))
  [ "$cand_ms" -ge 0 ] || cand_ms=0
  tag=$(_hook_shadow_tag "$tmp/c.err")
  verdict=$(_hook_shadow_verdict "$old_rc" "$cand_rc" "$tag" "$bundle/shadow.json")
  if [ "$verdict" = "disagree" ]; then
    mkdir -p "$run" 2>/dev/null
    : > "$run/$name.disabled" 2>/dev/null || true
    _hook_shadow_quarantine "$run" "$name" "$tmp" "$old_rc" "$cand_rc" || true
  fi
  _hook_shadow_event "$run" "$name" "$stage" "$old_rc" "$cand_rc" "$verdict" "$tag" \
    "$cand_ms" "$tmp/in" || true
  # WARN-stage visibility: stage `shadow` is always silent; at `warn` a
  # non-agreement is surfaced to the session — as a systemMessage when the old
  # hook printed nothing (the checkout-claim advisory precedent, and then it is
  # the ONLY thing on stdout), else on stderr so the replayed stdout stays pure.
  if [ "$stage" = "warn" ] && [ "$verdict" != "agree" ]; then
    if [ -s "$tmp/o.out" ]; then
      printf '⚠️ hook-shadow (warn): %s %s\n' "$name" "$verdict" >&2
    else
      printf '{"systemMessage": "⚠️ hook-shadow (warn): %s %s"}\n' "$name" "$verdict"
    fi
  fi
  cat "$tmp/o.out"
  cat "$tmp/o.err" >&2
  rm -rf "$tmp"
  exit "$old_rc"
}

_hook_shadow_verdict() { # <old-rc> <cand-rc> <tag> <shadow.json>
  # design §4.4. Errors are never excusable by a tag (they are not values) and
  # never a kill (noise, not semantics); only an UNDECLARED exit-code change is.
  local old=$1 cand=$2 tag=$3 manifest=$4
  if [ "$old" -eq "$cand" ]; then
    printf 'agree'
  elif [ "$cand" -eq 124 ]; then
    printf 'cand_timeout'
  elif [ "$cand" -ne 0 ] && [ "$cand" -ne 2 ]; then
    printf 'cand_error'
  elif [ -n "$tag" ] && _hook_shadow_tag_declared "$manifest" "$tag"; then
    printf 'intended'
  else
    printf 'disagree'
  fi
}

_hook_shadow_tag_declared() { # <shadow.json> <tag>
  # The allowlist is HARNESS-held (Scientist's model): the candidate emits the
  # tag because only it knows the state, but it can only spend a DECLARED one.
  jq -e --arg t "$2" 'any(.expected_divergences[]?; .tag == $t)' "$1" >/dev/null 2>&1
}

_hook_shadow_tag() { # <candidate-stderr-file> -> the first declared-shaped tag, <=64 chars
  local raw
  raw=$(grep -m1 -oE 'HOOK_SHADOW_INTENDED: [A-Za-z0-9._-]+' "$1" 2>/dev/null) || return 0
  raw=${raw#HOOK_SHADOW_INTENDED: }
  printf '%s' "${raw:0:64}"
}

_hook_shadow_ms() { # milliseconds since the epoch; 0 when the clock is unavailable
  # Fork-free: EPOCHREALTIME is a bash builtin variable. Its radix character is
  # the locale's, so both `.` and `,` are accepted.
  local s=${EPOCHREALTIME:-}
  case "$s" in
    *[.,]*) printf '%s' "$(( ${s%%[.,]*} * 1000 + 10#${s##*[.,]} / 1000 ))" ;;
    *) printf '0' ;;
  esac
}

_hook_shadow_event() { # <run-dir> <name> <stage> <old> <cand> <verdict> <tag> <ms> <input-file>
  # Invariant I7: the raw hook input NEVER enters the log — only its sha
  # prefix, plus two fields re-derived from it under a strict shape. The line
  # must stay far under PIPE_BUF (4096 here) so concurrent O_APPEND writes from
  # parallel sessions can never interleave.
  local run=$1 name=$2 stage=$3 old=$4 cand=$5 verdict=$6 tag=$7 ms=$8 infile=$9
  local line sha tool sid
  mkdir -p "$run" 2>/dev/null || return 0
  sha=$(sha256sum < "$infile" 2>/dev/null | cut -c1-12) || sha=""
  tool=$(jq -r '.tool_name // empty' "$infile" 2>/dev/null \
    | grep -oE '^[A-Za-z]{1,32}$') || tool=""
  sid=$(jq -r '.session_id // empty' "$infile" 2>/dev/null \
    | grep -oE '^[0-9a-fA-F-]{1,64}$') || sid=""
  line=$(jq -cn --arg ts "$(date -u +%FT%TZ)" --arg hook "${name:0:64}" \
    --arg stage "$stage" --argjson old "$old" --argjson cand "$cand" \
    --arg verdict "$verdict" --arg tag "$tag" --argjson ms "$ms" --arg sha "$sha" \
    --arg tool "$tool" --arg sid "$sid" \
    '{ts: $ts, hook: $hook, stage: $stage, old_exit: $old, cand_exit: $cand,
      verdict: $verdict, tag: $tag, cand_ms: $ms, input_sha: $sha, tool: $tool,
      sid: $sid}') || return 0
  [ "${#line}" -lt 1024 ] || return 0
  printf '%s\n' "$line" >> "$run/events.jsonl" 2>/dev/null || return 0
}

_hook_shadow_quarantine() { # <run-dir> <name> <tmp> <old-rc> <cand-rc>
  # The full input and both outputs, for a human or a diagnosing fixer to open
  # with Read as a FOREIGN file — never spliced into any prompt (design §4.3).
  local run=$1 name=$2 tmp=$3 old=$4 cand=$5 stamp
  stamp=$(date -u +%Y%m%dT%H%M%SZ) || stamp="unknown"
  jq -n --rawfile input "$tmp/in" --rawfile old_out "$tmp/o.out" \
    --rawfile old_err "$tmp/o.err" --rawfile cand_out "$tmp/c.out" \
    --rawfile cand_err "$tmp/c.err" --argjson old "$old" --argjson cand "$cand" \
    '{input: $input, old_exit: $old, old_stdout: $old_out, old_stderr: $old_err,
      cand_exit: $cand, cand_stdout: $cand_out, cand_stderr: $cand_err}' \
    > "$run/disagree-$stamp-$name.json" 2>/dev/null || return 0
}
