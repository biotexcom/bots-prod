#!/bin/bash
# Shared machinery for the checkout-claim single-writer gate (owner-authorized 2026-07-20).
# One CHECKOUT (main or a linked worktree) has at most ONE writer session. The claim lives
# in the checkout's private git dir (`git rev-parse --git-dir` — per-worktree by construction,
# never committed, dies with the checkout). Claim = 3 lines: session_id / pid / pid_starttime
# (field 22 of /proc/<pid>/stat — makes liveness PID-reuse-proof without depending on the
# undocumented "hook parent is the claude process" detail: if the recorded pair no longer
# matches, we fall back to the TTL).
#
# MODE: "advisory" (warn + journal, never block) or "enforce" (exit 2 on foreign-claim
# writes). ENFORCE since 2026-07-28 on the owner's go — the rollout week (owner 2026-07-20)
# ended, and three separate findings (repairs 21/103/112) recorded live index sweeps that
# advisory mode warned about and let through. Battery before the flip: 9/9 — blocks a
# foreign Edit and a foreign `git commit`, passes the claim holder, and leaves the scratch
# exemptions (others/, worktrees, /tmp) and read-only tools untouched.
# CHECKOUT_CLAIM_MODE env still overrides, for the scenario battery.
CHECKOUT_CLAIM_MODE="${CHECKOUT_CLAIM_MODE:-enforce}"
# TTL bounds EVERY claim, even with a live PID (review #2: one claude process hosts many
# sessions across /clear, so process-liveness alone can wedge a checkout for days). An
# active session refreshes the claim on every write; 2h idle = released.
CHECKOUT_CLAIM_TTL_S="${CHECKOUT_CLAIM_TTL_S:-7200}"

_claim_log() {  # $1 = gitdir of the TARGET checkout, $2 = one-line event.
  # The journal lives in the repo's COMMON git dir: one file for the main checkout and
  # every linked worktree, survives worktree cleanup, never committed. (First home was
  # the session's others/ — a worktree agent's collision record would have died with
  # its worktree; owner-reviewed relocation 2026-07-20.)
  local common="$1"
  case "$common" in */worktrees/*) common="${common%/worktrees/*}" ;; esac
  [ -d "$common" ] && printf '%s %s\n' "$(date -u +%FT%TZ)" "$2" \
    >> "$common/checkout-claim-log.txt"
}

_proc_starttime() {  # $1 = pid; empty when the process is gone
  [ -r "/proc/$1/stat" ] || return 0
  awk '{print $22}' "/proc/$1/stat" 2>/dev/null
}

# The long-lived session process to record in the claim. A hook's direct $PPID proved to
# be an EPHEMERAL wrapper shell (live probe 2026-07-20: recorded pid died instantly, claim
# went stale, gate degraded to always-takeover) — so walk the ancestry until a `claude`
# process is found. Not found → echo nothing; claim_take then records an empty pair and
# claim_state uses the TTL fallback (safe degradation, never a false takeover).
_session_pid() {
  local p=$PPID hops=0 name
  while [ "$p" -gt 1 ] && [ "$hops" -lt 10 ]; do
    # Match the process NAME (comm), not cmdline — a hook wrapper's cmdline contains
    # the ".claude/hooks/..." path and false-matched a substring check (live probe #2).
    name=$(cat "/proc/$p/comm" 2>/dev/null)
    [ "$name" = "claude" ] && { echo "$p"; return; }
    p=$(awk '{print $4}' "/proc/$p/stat" 2>/dev/null) || return
    [ -n "$p" ] || return
    hops=$((hops + 1))
  done
}

# claim_dir <path> -> the git dir owning <path>, or "" when not inside a git checkout.
# Walks up past not-yet-created parents (review #3: a Write into a NEW nested dir must
# still resolve to its checkout, not silently bypass).
# $HOME/.claude/projects/** is carved out FIRST, before any git lookup: $HOME/.claude is
# itself a real checkout (the owner's personal estate), and per-session memory/transcript
# writes land under projects/ constantly across every parallel session — the single-writer
# gate was never meant to police those, so they must neither take nor trip its claim. The
# sibling $HOME/.claude/skills/** stays UNCARVED and falls through to the git lookup below
# like any other path, so the shared skills estate keeps its single-writer protection.
claim_dir() {
  local dir="$1"
  case "$dir" in "$HOME/.claude/projects"|"$HOME/.claude/projects/"*) return 0 ;; esac
  [ -d "$dir" ] || dir=$(dirname -- "$dir")
  while [ -n "$dir" ] && [ "$dir" != "/" ] && [ ! -d "$dir" ]; do
    dir=$(dirname -- "$dir")
  done
  [ -d "$dir" ] || return 0
  git -C "$dir" rev-parse --absolute-git-dir 2>/dev/null
}

# claim_state <gitdir> <my_session_id> -> echoes: none | mine | foreign-live | stale
claim_state() {
  local file="$1/session-claim" sid pid start now age
  [ -f "$file" ] || { echo none; return; }
  { read -r sid; read -r pid; read -r start; } < "$file"
  [ "$sid" = "$2" ] && { echo mine; return; }
  if [ -n "$pid" ] && [ -n "$start" ] \
    && [ "$(_proc_starttime "$pid")" != "$start" ]; then
    # Complete recording, dead or reused PID -> the checkout is free IMMEDIATELY
    # (a crashed session must not hold the claim for the TTL).
    echo stale; return
  fi
  # Live PID or incomplete recording: the claim holds only while RECENTLY refreshed —
  # process-liveness is not session-liveness (review #2).
  now=$(date +%s); age=$(( now - $(stat -c %Y "$file" 2>/dev/null || echo 0) ))
  [ "$age" -lt "$CHECKOUT_CLAIM_TTL_S" ] && echo foreign-live || echo stale
}

# claim_take <gitdir> <session_id> — atomic write/refresh (flock beats a same-instant race).
claim_take() {
  local file="$1/session-claim" spid
  spid=$(_session_pid)
  (
    flock -n 9 || exit 0
    printf '%s\n%s\n%s\n' "$2" "$spid" "$(_proc_starttime "$spid")" > "$file.tmp" \
      && mv "$file.tmp" "$file"
  ) 9> "$file.lock"
}

claim_release() {  # <gitdir> <session_id> — remove only my own claim
  local file="$1/session-claim" sid
  [ -f "$file" ] && { read -r sid < "$file"; [ "$sid" = "$2" ] && rm -f "$file"; }
}

claim_holder() {  # <gitdir> -> session id currently on record (for messages)
  [ -f "$1/session-claim" ] && head -n1 "$1/session-claim"
}
