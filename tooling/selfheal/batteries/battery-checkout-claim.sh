#!/usr/bin/env bash
# Scenario battery for the checkout-claim single-writer gate:
# checkout-claim-guard.sh + checkout-claim-session-start.sh +
# checkout-claim-session-end.sh + lib-checkout-claim.sh.
#
# The 9 scenarios were written on 2026-07-28 to arm the advisory->enforce flip
# and lived only in that session's scratch; re-authored here so they survive
# (design §4.6: "the 9 scenarios died in session scratch").
#
# HOOKS_DIR-parameterized — the SAME battery proves a candidate set and the
# installed set (.claude/hooks, the default). Nothing installed is touched.
#   bash tooling/selfheal/batteries/battery-checkout-claim.sh
#   HOOKS_DIR=<dir> bash tooling/selfheal/batteries/battery-checkout-claim.sh
#
# FIXTURE RULE — a path-scoped gate's fixture must live where the gate
# actually LOOKS. The guard exempts /tmp/*, */others/* and */.claude/worktrees/*
# (checkout-claim-guard.sh:25-27), so a sandbox in ANY of those makes every
# scenario report a false result: the guard exits 0 before it ever reads the
# claim. /tmp cost a false failure on 2026-07-28; others/ cost a second one
# while this battery was being written. /var/tmp matches no exemption glob.
# Scenario 1 is the standing self-check: it asserts the claim file was really
# created, so a future exemption covering this path fails LOUDLY.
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

sandbox="/var/tmp/battery-checkout-claim-$$"
mkdir -p "$sandbox"
trap 'rm -rf "$sandbox"' EXIT

new_repo() { # new_repo <name> -> echoes path
  local path="$sandbox/$1"
  mkdir -p "$path"
  git -C "$path" init -q
  git -C "$path" config user.email b@b; git -C "$path" config user.name b
  echo "x" > "$path/file.md"
  git -C "$path" add -A >/dev/null 2>&1
  git -C "$path" commit -qm init >/dev/null 2>&1
  echo "$path"
}

gitdir() { git -C "$1" rev-parse --absolute-git-dir; }

# Run the guard with a fake stdin payload; echoes its exit code.
guard() { # guard <session_id> <target_path> [mode]
  local mode="${3:-}"
  local payload
  payload=$(printf '{"session_id":"%s","tool_name":"Write","tool_input":{"file_path":"%s"}}' "$1" "$2")
  if [ -n "$mode" ]; then
    CHECKOUT_CLAIM_MODE="$mode" bash "$HOOKS_DIR/checkout-claim-guard.sh" \
      <<<"$payload" >/dev/null 2>&1
  else
    bash "$HOOKS_DIR/checkout-claim-guard.sh" <<<"$payload" >/dev/null 2>&1
  fi
  echo $?
}

# A claim written by hand, so a scenario can stage any holder/liveness shape.
write_claim() { # write_claim <gitdir> <session_id> <pid> <starttime>
  printf '%s\n%s\n%s\n' "$2" "$3" "$4" > "$1/session-claim"
}

# A PID that is certainly dead: a subshell that has already exited.
dead_pid() { ( echo $BASHPID ) ; }

# --- 1. no claim exists -> a write is allowed, and claims the checkout -------
r1=$(new_repo r1)
state_before=$(
  . "$HOOKS_DIR/lib-checkout-claim.sh"; claim_state "$(gitdir "$r1")" sess-A
)
rc=$(guard sess-A "$r1/file.md")
[ "$state_before" = "none" ] && [ "$rc" = "0" ] && [ -f "$(gitdir "$r1")/session-claim" ]
check "1 no claim: state=none, write allowed (rc=$rc), claim taken" $?

# --- 2. the claim holder writes again -> mine, allowed -----------------------
state2=$(. "$HOOKS_DIR/lib-checkout-claim.sh"; claim_state "$(gitdir "$r1")" sess-A)
rc=$(guard sess-A "$r1/file.md")
[ "$state2" = "mine" ] && [ "$rc" = "0" ]
check "2 same session: state=mine (got $state2), write allowed (rc=$rc)" $?

# --- 3. a live FOREIGN pid holds the claim -> BLOCKED in enforce mode --------
r3=$(new_repo r3)
sleep 300 & live_pid=$!
live_start=$(awk '{print $22}' "/proc/$live_pid/stat")
write_claim "$(gitdir "$r3")" sess-OTHER "$live_pid" "$live_start"
state3=$(. "$HOOKS_DIR/lib-checkout-claim.sh"; claim_state "$(gitdir "$r3")" sess-MINE)
# NO explicit mode: this scenario proves the INSTALLED DEFAULT is enforce
# (the owner's 2026-07-28 flip). Passing enforce here would keep passing even
# if the default were reverted to advisory — which is the regression to catch.
rc=$(guard sess-MINE "$r3/file.md")
msg=$(printf '{"session_id":"sess-MINE","tool_name":"Write","tool_input":{"file_path":"%s"}}' "$r3/file.md" \
  | bash "$HOOKS_DIR/checkout-claim-guard.sh" 2>&1 >/dev/null)
[ "$state3" = "foreign-live" ] && [ "$rc" = "2" ] \
  && grep -q "EnterWorktree" <<<"$msg"
check "3 foreign-live: state=$state3, DEFAULT mode blocks (rc=$rc, want 2), routes to EnterWorktree" $?

# --- 4. the claiming pid is DEAD -> stale, write allowed and taken over ------
r4=$(new_repo r4)
dp=$(dead_pid)
write_claim "$(gitdir "$r4")" sess-GHOST "$dp" 999999999
state4=$(. "$HOOKS_DIR/lib-checkout-claim.sh"; claim_state "$(gitdir "$r4")" sess-MINE)
rc=$(guard sess-MINE "$r4/file.md")
holder=$(head -n1 "$(gitdir "$r4")/session-claim")
[ "$state4" = "stale" ] && [ "$rc" = "0" ] && [ "$holder" = "sess-MINE" ]
check "4 dead pid: state=$state4, allowed (rc=$rc), taken over (holder=$holder)" $?

# --- 5. the claim is older than the TTL -> stale, same as 4 -----------------
r5=$(new_repo r5)
write_claim "$(gitdir "$r5")" sess-OLD "$live_pid" "$live_start"
touch -d "3 hours ago" "$(gitdir "$r5")/session-claim"
state5=$(
  . "$HOOKS_DIR/lib-checkout-claim.sh"
  CHECKOUT_CLAIM_TTL_S=7200 claim_state "$(gitdir "$r5")" sess-MINE
)
rc=$(guard sess-MINE "$r5/file.md")
[ "$state5" = "stale" ] && [ "$rc" = "0" ]
check "5 TTL expired: state=$state5 even with a live pid, allowed (rc=$rc)" $?

# --- 6. advisory mode -> a foreign-live write WARNS and is allowed -----------
r6=$(new_repo r6)
write_claim "$(gitdir "$r6")" sess-OTHER "$live_pid" "$live_start"
rc=$(guard sess-MINE "$r6/file.md" advisory)
out=$(printf '{"session_id":"sess-MINE","tool_name":"Write","tool_input":{"file_path":"%s"}}' "$r6/file.md" \
  | CHECKOUT_CLAIM_MODE=advisory bash "$HOOKS_DIR/checkout-claim-guard.sh" 2>/dev/null)
[ "$rc" = "0" ] && grep -q "advisory" <<<"$out"
check "6 advisory mode: allowed (rc=$rc) with a systemMessage warning" $?

# --- 7. ENV IMMUNITY: CHECKOUT_CLAIM_MODE written INSIDE the Bash payload -----
#        does not reach the hook. The hook runs in its OWN process and reads
#        the var from ITS environment, so text in the command string is inert.
#        This refuted an asserted hole on 2026-07-28; kept as standing proof.
#        NB: the command must be one the classifier RECOGNISES — an env-prefix
#        form (`VAR=x git add`) is not command-initial git and is not
#        classified at all (a documented limit, guard header), so it would
#        exit 0 for an unrelated reason and prove nothing.
r7=$(new_repo r7)
write_claim "$(gitdir "$r7")" sess-OTHER "$live_pid" "$live_start"
payload7=$(printf '{"session_id":"sess-MINE","tool_name":"Bash","tool_input":{"command":"git add -A # CHECKOUT_CLAIM_MODE=advisory"},"cwd":"%s"}' "$r7")
bash "$HOOKS_DIR/checkout-claim-guard.sh" <<<"$payload7" >/dev/null 2>&1
rc_payload=$?
# positive control: the SAME payload with the var in the HOOK's environment
CHECKOUT_CLAIM_MODE=advisory bash "$HOOKS_DIR/checkout-claim-guard.sh" \
  <<<"$payload7" >/dev/null 2>&1
rc_env=$?
[ "$rc_payload" = "2" ] && [ "$rc_env" = "0" ]
check "7 env immunity: in-payload blocked (rc=$rc_payload, want 2); in-hook-env allowed (rc=$rc_env, want 0)" $?

# --- 8. a read-only session never creates a claim ----------------------------
r8=$(new_repo r8)
printf '{"session_id":"sess-READER","source":"startup","cwd":"%s"}' "$r8" \
  | bash "$HOOKS_DIR/checkout-claim-session-start.sh" >/dev/null 2>&1
rc8_read=$(printf '{"session_id":"sess-READER","tool_name":"Read","tool_input":{"file_path":"%s"}}' "$r8/file.md" \
  | bash "$HOOKS_DIR/checkout-claim-guard.sh" >/dev/null 2>&1; echo $?)
[ ! -f "$(gitdir "$r8")/session-claim" ] && [ "$rc8_read" = "0" ]
check "8 read-only session: no claim file created (rc=$rc8_read)" $?

# --- 9. SessionEnd releases the claim ---------------------------------------
r9=$(new_repo r9)
guard sess-END "$r9/file.md" >/dev/null
had_claim=$([ -f "$(gitdir "$r9")/session-claim" ] && echo yes || echo no)
printf '{"session_id":"sess-END","cwd":"%s"}' "$r9" \
  | bash "$HOOKS_DIR/checkout-claim-session-end.sh" >/dev/null 2>&1
state9=$(. "$HOOKS_DIR/lib-checkout-claim.sh"; claim_state "$(gitdir "$r9")" sess-NEXT)
[ "$had_claim" = "yes" ] && [ "$state9" = "none" ]
check "9 SessionEnd: claim released (had=$had_claim, now state=$state9)" $?

# --- 10. TAG-PIN payload-text-not-target: a `git -C` that is only PAYLOAD ----
# (repair 776) The path text sits inside a QUOTED commit message, so it names
# nothing the command mutates — the write belongs to cwd. TAG-PIN pattern: if
# the candidate emits the tag, assert the NEW outcome (allowed, cwd claimed);
# if it does not (the installed hook `sed`s the whole command string and takes
# the quoted path as its target), assert the OLD one — a block against the
# foreign claim it mis-attributed the write to. Green against BOTH.
r10=$(new_repo r10)              # cwd: unclaimed, the session's own checkout
r10o=$(new_repo r10other)        # merely NAMED in the message: foreign-live
write_claim "$(gitdir "$r10o")" sess-OTHER "$live_pid" "$live_start"
q="'"
payload10=$(printf '{"session_id":"sess-MINE","tool_name":"Bash","tool_input":{"command":"git commit -m %ssee git -C %s for the fix%s"},"cwd":"%s"}' \
  "$q" "$r10o" "$q" "$r10")
# HOOK_SHADOW_EXEC=1 so the tag CAN be emitted — without it no candidate ever
# announces itself and the pin below would silently assert the old outcome twice.
out10=$(HOOK_SHADOW_EXEC=1 bash "$HOOKS_DIR/checkout-claim-guard.sh" \
  <<<"$payload10" 2>&1 1>/dev/null)
rc=$?
# WHERE the write was attributed, not merely how it exited: exit 0 alone would be
# green too if the candidate had stopped classifying the command as a mutation at
# all. `own` = the session's own checkout (cwd), `named` = the one the message
# only MENTIONS — its foreign claim must survive untouched under both outcomes.
own10=$(head -n1 "$(gitdir "$r10")/session-claim" 2>/dev/null || echo none)
named10=$(head -n1 "$(gitdir "$r10o")/session-claim")
if printf '%s' "$out10" | grep -q 'HOOK_SHADOW_INTENDED: payload-text-not-target'; then
  check "10 checkout-claim: TAG-PIN quoted payload (candidate) exit=$rc (want 0), cwd claimed (own=$own10), named checkout left to $named10" \
    "$([ "$rc" = 0 ] && [ "$own10" = "sess-MINE" ] && [ "$named10" = "sess-OTHER" ] && echo 0 || echo 1)"
else
  check "10 checkout-claim: TAG-PIN quoted payload (installed) exit=$rc (want 2), cwd left unclaimed (own=$own10) because the write was aimed at $named10" \
    "$([ "$rc" = 2 ] && [ "$own10" = "none" ] && [ "$named10" = "sess-OTHER" ] && echo 0 || echo 1)"
fi

# --- 11. negative control: the SAME -C path, this time REALLY running --------
# The neighbouring case scenario 10 must not have widened: a command-initial
# `git -C <dir> add` genuinely mutates <dir>, so it still BLOCKS under both the
# installed hook and the candidate, and the tag must never fire on it.
r11=$(new_repo r11)
r11o=$(new_repo r11other)
write_claim "$(gitdir "$r11o")" sess-OTHER "$live_pid" "$live_start"
payload11=$(printf '{"session_id":"sess-MINE","tool_name":"Bash","tool_input":{"command":"git -C %s add -A"},"cwd":"%s"}' \
  "$r11o" "$r11")
# HOOK_SHADOW_EXEC=1 so the tag CAN be emitted — without it no candidate ever
# announces itself and the pin below would silently assert the old outcome twice.
out11=$(HOOK_SHADOW_EXEC=1 bash "$HOOKS_DIR/checkout-claim-guard.sh" \
  <<<"$payload11" 2>&1 1>/dev/null)
rc=$?
tag_absent=1
printf '%s' "$out11" | grep -q 'HOOK_SHADOW_INTENDED: payload-text-not-target' && tag_absent=0
# Same attribution read as scenario 10, so the control proves the target itself
# did not move: the `-C` checkout keeps its foreign claim (nobody took it over)
# and cwd stays unclaimed, under the installed hook and the candidate alike.
own11=$(head -n1 "$(gitdir "$r11")/session-claim" 2>/dev/null || echo none)
named11=$(head -n1 "$(gitdir "$r11o")/session-claim")
[ "$tag_absent" = 1 ] && [ "$rc" = 2 ] && [ "$own11" = "none" ] && [ "$named11" = "sess-OTHER" ]
check "11 checkout-claim: negative control real -C target blocked (rc=$rc, want 2), tag absent, holder still $named11, cwd $own11" $?

# --- 12. $HOME/.claude/projects/** is carved out: a foreign home claim neither
#         blocks the write NOR gets taken (repair 974). $r12 stands in for
#         $HOME itself — a real git checkout, mirroring $HOME/.claude — with
#         another session's live claim already on record.
r12=$(new_repo r12)
mkdir -p "$r12/.claude/projects/some-project"
write_claim "$(gitdir "$r12")" sess-OTHER "$live_pid" "$live_start"
dir12=$(. "$HOOKS_DIR/lib-checkout-claim.sh"; HOME="$r12" claim_dir "$r12/.claude/projects/some-project/memory.md")
rc12=$(HOME="$r12" guard sess-MINE "$r12/.claude/projects/some-project/memory.md")
holder12=$(head -n1 "$(gitdir "$r12")/session-claim")
[ -z "$dir12" ] && [ "$rc12" = "0" ] && [ "$holder12" = "sess-OTHER" ]
check "12 home projects carve-out: claim_dir empty (got '$dir12'), write allowed under foreign claim (rc=$rc12), claim left untouched (holder=$holder12)" $?

# --- 13. $HOME/.claude/skills/** stays guarded — same foreign claim on the
#         SAME $HOME checkout still refuses it exactly as before (repair 974).
mkdir -p "$r12/.claude/skills/some-skill"
rc13=$(HOME="$r12" guard sess-MINE "$r12/.claude/skills/some-skill/SKILL.md")
holder13=$(head -n1 "$(gitdir "$r12")/session-claim")
[ "$rc13" = "2" ] && [ "$holder13" = "sess-OTHER" ]
check "13 home skills still guarded: foreign claim blocks (rc=$rc13, want 2), holder unchanged ($holder13)" $?

kill "$live_pid" 2>/dev/null
wait "$live_pid" 2>/dev/null

echo
if [ "$fails" -eq 0 ]; then
  echo "battery-checkout-claim: ALL PASS"
  exit 0
fi
echo "battery-checkout-claim: $fails FAILED"
exit 1
