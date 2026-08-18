#!/usr/bin/env bash
# Scenario battery for the f2 hook batch: rules-gate.sh, selfheal-write-gate.sh,
# the fail-closed rewrites (watchman/harden-marker/dev-ledger-gate), the
# look-back + brain-sync additions to dev-ledger-gate.sh, and the session-start
# doors-parse fix. HOOKS_DIR-parameterized (Clarify 8) — the SAME battery
# proves the STAGED set (others/selfheal-f2-batch/hooks) AND the installed set
# (.claude/hooks, the default). Nothing installed is touched; everything runs
# in a temp sandbox. Run from the repo root:
#   bash tooling/selfheal/batteries/battery-c.sh
#   HOOKS_DIR=others/selfheal-f2-batch/hooks bash tooling/selfheal/batteries/battery-c.sh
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

new_repo() { # new_repo <name> -> echoes path, git-inits it
  local p="$sandbox/$1"
  mkdir -p "$p"
  git init -q "$p"
  git -C "$p" config user.email t@t.test
  git -C "$p" config user.name t
  echo "$p"
}

path_without() { # path_without <dir> <binary...> -> symlinks each into <dir>, omitting the rest
  local dir="$1"; shift
  mkdir -p "$dir"
  for b in "$@"; do
    local p; p=$(command -v "$b" 2>/dev/null) && ln -sf "$p" "$dir/$b"
  done
}

# =============================== rules-gate ===================================
RG="$HOOKS_DIR/rules-gate.sh"

# --- 1. non-commit command -> exit 0 -----------------------------------------
r1=$(new_repo rg1)
rc=$(printf '{"tool_input":{"command":"ls -la"},"cwd":"%s"}' "$r1" | bash "$RG" >/dev/null 2>&1; echo $?)
check "1 rules-gate: non-commit command exit=$rc (want 0)" "$([ "$rc" = 0 ] && echo 0 || echo 1)"

# --- 2. commit, no rule staged -> exit 0 -------------------------------------
r2=$(new_repo rg2)
mkdir -p "$r2/apps"; echo "x=1" > "$r2/apps/x.py"; git -C "$r2" add -A
rc=$(printf '{"tool_input":{"command":"git commit -m x"},"cwd":"%s"}' "$r2" | bash "$RG" >/dev/null 2>&1; echo $?)
check "2 rules-gate: commit, no rule staged exit=$rc (want 0)" "$([ "$rc" = 0 ] && echo 0 || echo 1)"

# --- 3. rule staged, added 'You MUST do X', no guard -> exit 2, names promise -
r3=$(new_repo rg3)
mkdir -p "$r3/.claude/rules"
printf '# Demo\nYou MUST do X.\n' > "$r3/.claude/rules/demo.md"
git -C "$r3" add -A
msg=$(printf '{"tool_input":{"command":"git commit -m x"},"cwd":"%s"}' "$r3" | bash "$RG" 2>&1 >/dev/null)
rc=$?
[ "$rc" = "2" ] && grep -q 'absolute promise' <<<"$msg"
check "3 rules-gate: MUST no guard exit=$rc names-promise=$?" $?

# --- 4. same + staged tests/test_x_guard.py -> exit 0 ------------------------
r4=$(new_repo rg4)
mkdir -p "$r4/.claude/rules" "$r4/tests"
printf '# Demo\nYou MUST do X.\n' > "$r4/.claude/rules/demo.md"
printf 'def test_x(): pass\n' > "$r4/tests/test_x_guard.py"
git -C "$r4" add -A
rc=$(printf '{"tool_input":{"command":"git commit -m x"},"cwd":"%s"}' "$r4" | bash "$RG" >/dev/null 2>&1; echo $?)
check "4 rules-gate: MUST + staged guard exit=$rc (want 0)" "$([ "$rc" = 0 ] && echo 0 || echo 1)"

# --- 5. no staged guard, added line cites an EXISTING tests/…py -> exit 0 ----
r5=$(new_repo rg5)
mkdir -p "$r5/.claude/rules" "$r5/tests"
printf 'def test_y(): pass\n' > "$r5/tests/test_y_guard.py"
git -C "$r5" add -A; git -C "$r5" commit -q -m base
printf '# Demo\nYou MUST do X (guarded by tests/test_y_guard.py).\n' > "$r5/.claude/rules/demo.md"
git -C "$r5" add -A
rc=$(printf '{"tool_input":{"command":"git commit -m x"},"cwd":"%s"}' "$r5" | bash "$RG" >/dev/null 2>&1; echo $?)
check "5 rules-gate: MUST cites existing guard exit=$rc (want 0)" "$([ "$rc" = 0 ] && echo 0 || echo 1)"

# --- 5b. promise on one line, unrelated citation on ANOTHER added line -> exit 2
# (repair 51: whole-file citations must not launder an unguarded promise through)
r5b=$(new_repo rg5b)
mkdir -p "$r5b/.claude/rules" "$r5b/tests"
printf 'def test_y(): pass\n' > "$r5b/tests/test_y_guard.py"
git -C "$r5b" add -A; git -C "$r5b" commit -q -m base
printf '# Demo\nYou MUST do X.\nUnrelated note: see tests/test_y_guard.py for background.\n' \
  > "$r5b/.claude/rules/demo.md"
git -C "$r5b" add .claude/rules/demo.md
rc=$(printf '{"tool_input":{"command":"git commit -m x"},"cwd":"%s"}' "$r5b" | bash "$RG" >/dev/null 2>&1; echo $?)
check "5b rules-gate: promise line uncited, citation elsewhere exit=$rc (want 2)" "$([ "$rc" = 2 ] && echo 0 || echo 1)"

# --- 6. quoted mention 'echo "git commit MUST"' (no real commit) -> exit 0 ---
r6=$(new_repo rg6)
rc=$(printf '{"tool_input":{"command":"echo \\"git commit MUST\\""},"cwd":"%s"}' "$r6" \
  | bash "$RG" >/dev/null 2>&1; echo $?)
check "6 rules-gate: quoted mention exit=$rc (want 0)" "$([ "$rc" = 0 ] && echo 0 || echo 1)"

# --- 7. commit deletes a tests file still cited by a rule -> exit 2 ----------
r7=$(new_repo rg7)
mkdir -p "$r7/.claude/rules" "$r7/tests"
printf 'def test_z(): pass\n' > "$r7/tests/test_z_guard.py"
printf '# Demo\nGuarded by tests/test_z_guard.py.\n' > "$r7/.claude/rules/demo.md"
git -C "$r7" add -A; git -C "$r7" commit -q -m base
git -C "$r7" rm -q tests/test_z_guard.py
rc=$(printf '{"tool_input":{"command":"git commit -m x"},"cwd":"%s"}' "$r7" | bash "$RG" >/dev/null 2>&1; echo $?)
check "7 rules-gate: delete cited guard test exit=$rc (want 2)" "$([ "$rc" = 2 ] && echo 0 || echo 1)"

# --- 8. jq removed from PATH -> exit 2 (fail-closed) -------------------------
r8=$(new_repo rg8)
noJqPath="$sandbox/no-jq-bin"
path_without "$noJqPath" bash git grep sed awk basename dirname cat printf
rc=$(printf '{"tool_input":{"command":"git commit -m x"},"cwd":"%s"}' "$r8" \
  | PATH="$noJqPath" bash "$RG" >/dev/null 2>&1; echo $?)
check "8 rules-gate: jq missing exit=$rc (want 2, fail-closed)" "$([ "$rc" = 2 ] && echo 0 || echo 1)"

# --- 8b. lib-git-classify.sh MISSING beside the hook -> exit 2 (repair 48) ---
# (a lone copy of the hook: source fails, is_git_commit undefined -> must block,
#  never silently allow the commit)
r8b=$(new_repo rg8b)
mkdir -p "$r8b/.claude/rules"
printf 'You MUST do X.\n' > "$r8b/.claude/rules/demo.md"
git -C "$r8b" add -A
loneRG="$sandbox/lone-rg"; mkdir -p "$loneRG"; cp "$RG" "$loneRG/"
rc=$(printf '{"tool_input":{"command":"git commit -m x"},"cwd":"%s"}' "$r8b" \
  | bash "$loneRG/rules-gate.sh" >/dev/null 2>&1; echo $?)
check "8b rules-gate: sourced lib missing exit=$rc (want 2, fail-closed)" "$([ "$rc" = 2 ] && echo 0 || echo 1)"

# --- 8c/8d/8e: the f5 extension - root CLAUDE.md is gated like a rule file ----
# (numbered 8c+ and NOT 9+: cases 9-16 already belong to the other hooks below.)
# 8c. CLAUDE.md adds a promise, no guard staged -> exit 2 -----------------------
r8c=$(new_repo rg8c)
printf '# Brain\nYou MUST do X.\n' > "$r8c/CLAUDE.md"
git -C "$r8c" add -A
rc=$(printf '{"tool_input":{"command":"git commit -m x"},"cwd":"%s"}' "$r8c" | bash "$RG" >/dev/null 2>&1; echo $?)
check "8c rules-gate: CLAUDE.md MUST no guard exit=$rc (want 2)" "$([ "$rc" = 2 ] && echo 0 || echo 1)"

# 8d. same + staged tests/x.py -> exit 0 ---------------------------------------
r8d=$(new_repo rg8d)
mkdir -p "$r8d/tests"
printf '# Brain\nYou MUST do X.\n' > "$r8d/CLAUDE.md"
printf 'def test_x(): pass\n' > "$r8d/tests/x.py"
git -C "$r8d" add -A
rc=$(printf '{"tool_input":{"command":"git commit -m x"},"cwd":"%s"}' "$r8d" | bash "$RG" >/dev/null 2>&1; echo $?)
check "8d rules-gate: CLAUDE.md MUST + staged guard exit=$rc (want 0)" "$([ "$rc" = 0 ] && echo 0 || echo 1)"

# 8e. CLAUDE.md edit that adds NO promise -> exit 0 ----------------------------
r8e=$(new_repo rg8e)
printf '# Brain\nPlain guidance, no absolutes.\n' > "$r8e/CLAUDE.md"
git -C "$r8e" add -A
rc=$(printf '{"tool_input":{"command":"git commit -m x"},"cwd":"%s"}' "$r8e" | bash "$RG" >/dev/null 2>&1; echo $?)
check "8e rules-gate: CLAUDE.md non-promise edit exit=$rc (want 0)" "$([ "$rc" = 0 ] && echo 0 || echo 1)"

# 8f. delete a tests file cited ONLY by root CLAUDE.md -> exit 2 ---------------
# (guard-strip via the f5 second grep target "$ROOT/CLAUDE.md"; mirror of case 7,
#  which proves the same law via a .claude/rules/ citation)
r8f=$(new_repo rg8f)
mkdir -p "$r8f/tests"
printf 'def test_z(): pass\n' > "$r8f/tests/test_z_guard.py"
printf '# Brain\nGuarded by tests/test_z_guard.py.\n' > "$r8f/CLAUDE.md"
git -C "$r8f" add -A; git -C "$r8f" commit -q -m base
git -C "$r8f" rm -q tests/test_z_guard.py
rc=$(printf '{"tool_input":{"command":"git commit -m x"},"cwd":"%s"}' "$r8f" | bash "$RG" >/dev/null 2>&1; echo $?)
check "8f rules-gate: delete guard cited only by CLAUDE.md exit=$rc (want 2)" "$([ "$rc" = 2 ] && echo 0 || echo 1)"

# ============================ selfheal-write-gate ==============================
WG="$HOOKS_DIR/selfheal-write-gate.sh"

# --- 9. env unset -> exit 0 ---------------------------------------------------
rc=$(printf '{}' | env -u SELFHEAL_REPAIR_ID bash "$WG" >/dev/null 2>&1; echo $?)
check "9 write-gate: env unset exit=$rc (want 0)" "$([ "$rc" = 0 ] && echo 0 || echo 1)"

# --- 10-13: need a live selfheal DB + a synthetic repairs/artifacts row ------
r10=$(new_repo wg10)
if psql -d selfheal -tAc 'select 1' >/dev/null 2>&1; then
  TEMP_PATH="others/selfheal-f2-battery-c-temp-$$"
  psql -d selfheal -c "DELETE FROM repairs WHERE artifact_id IN (SELECT id FROM artifacts WHERE path='$TEMP_PATH')" >/dev/null 2>&1
  psql -d selfheal -c "DELETE FROM artifacts WHERE path='$TEMP_PATH'" >/dev/null 2>&1
  ART_ID=$(psql -d selfheal -tA -c \
    "INSERT INTO artifacts (path, world, kind) VALUES
     ('$TEMP_PATH', 'dev', 'hook') RETURNING id" | head -1)
  # action + probe are MANDATORY for an `open` row since f5a migration 003
  # (chk_open_launchable). Without them the INSERT is refused, REP_ID comes
  # back EMPTY, and every scenario below degrades silently: the write-gate
  # exits 0 on an empty SELFHEAL_REPAIR_ID, so the want-0 scenarios pass
  # VACUOUSLY and the want-2 ones fail. Found exactly that way on 2026-07-28.
  REP_ID=$(psql -d selfheal -tA -c \
    "INSERT INTO repairs (found_by, artifact_id, status, action, probe) VALUES
     ('checker', $ART_ID, 'open', 'battery-c fixture row',
      'cmd: true') RETURNING id" | head -1)
  [ -n "$REP_ID" ] || { echo "FAIL  write-gate fixture: could not insert the lease row (does it satisfy chk_open_launchable?)"; fails=$((fails + 1)); }
  cleanup_db() {
    psql -d selfheal -c "DELETE FROM repairs WHERE id=$REP_ID" >/dev/null 2>&1
    psql -d selfheal -c "DELETE FROM artifacts WHERE id=$ART_ID" >/dev/null 2>&1
  }
  trap 'cleanup_db; rm -rf "$sandbox"' EXIT

  # --- 10. env set, write to declared dir path -> exit 0 ---------------------
  target="$r10/$TEMP_PATH/x.md"
  mkdir -p "$(dirname "$target")"
  rc=$(printf '{"tool_input":{"file_path":"%s"},"cwd":"%s"}' "$target" "$r10" \
    | SELFHEAL_REPAIR_ID="$REP_ID" bash "$WG" >/dev/null 2>&1; echo $?)
  check "10 write-gate: declared path exit=$rc (want 0)" "$([ "$rc" = 0 ] && echo 0 || echo 1)"

  # --- 11. env set, write outside lease -> exit 2, names declared path -------
  outside="$r10/apps/x.py"; mkdir -p "$(dirname "$outside")"
  msg=$(printf '{"tool_input":{"file_path":"%s"},"cwd":"%s"}' "$outside" "$r10" \
    | SELFHEAL_REPAIR_ID="$REP_ID" bash "$WG" 2>&1 >/dev/null)
  rc=$?
  [ "$rc" = "2" ] && grep -q "$TEMP_PATH" <<<"$msg"
  check "11 write-gate: outside lease exit=$rc names-path=$?" $?

  # --- 12. env set, write to tests/ and others/ -> exit 0 both --------------
  t12a="$r10/tests/x.py"; mkdir -p "$(dirname "$t12a")"
  rc_t=$(printf '{"tool_input":{"file_path":"%s"},"cwd":"%s"}' "$t12a" "$r10" \
    | SELFHEAL_REPAIR_ID="$REP_ID" bash "$WG" >/dev/null 2>&1; echo $?)
  t12b="$r10/others/scratch.md"; mkdir -p "$(dirname "$t12b")"
  rc_o=$(printf '{"tool_input":{"file_path":"%s"},"cwd":"%s"}' "$t12b" "$r10" \
    | SELFHEAL_REPAIR_ID="$REP_ID" bash "$WG" >/dev/null 2>&1; echo $?)
  [ "$rc_t" = "0" ] && [ "$rc_o" = "0" ]
  check "12 write-gate: tests/ + others/ exit=$rc_t/$rc_o (want 0/0)" $?

  # --- 13. env set, psql removed from PATH -> exit 2 -------------------------
  noPsqlPath="$sandbox/no-psql-bin"
  path_without "$noPsqlPath" bash git grep sed jq basename dirname cat printf
  rc=$(printf '{"tool_input":{"file_path":"%s"},"cwd":"%s"}' "$target" "$r10" \
    | PATH="$noPsqlPath" SELFHEAL_REPAIR_ID="$REP_ID" bash "$WG" >/dev/null 2>&1; echo $?)
  check "13 write-gate: psql missing exit=$rc (want 2, fail-closed)" "$([ "$rc" = 2 ] && echo 0 || echo 1)"

  # --- 13b. env set to a NONEXISTENT repair id -> exit 2 even for tests/ -----
  # (no declared path resolves -> total lockout, incl. the otherwise-free zones)
  rc=$(printf '{"tool_input":{"file_path":"%s"},"cwd":"%s"}' "$t12a" "$r10" \
    | SELFHEAL_REPAIR_ID="999999999" bash "$WG" >/dev/null 2>&1; echo $?)
  check "13b write-gate: nonexistent repair id exit=$rc (want 2, fail-closed)" "$([ "$rc" = 2 ] && echo 0 || echo 1)"

  # --- 13c. env set to a NON-NUMERIC repair id -> exit 2 (malformed) ---------
  rc=$(printf '{"tool_input":{"file_path":"%s"},"cwd":"%s"}' "$target" "$r10" \
    | SELFHEAL_REPAIR_ID="abc;DROP" bash "$WG" >/dev/null 2>&1; echo $?)
  check "13c write-gate: malformed repair id exit=$rc (want 2)" "$([ "$rc" = 2 ] && echo 0 || echo 1)"

  # --- 13d. repair row exists but is NOT open -> exit 2 (repair 52) ----------
  # (a stale SELFHEAL_REPAIR_ID after an owner-close must not keep its lease)
  psql -d selfheal -c "UPDATE repairs SET status='fixed' WHERE id=$REP_ID" >/dev/null 2>&1
  rc=$(printf '{"tool_input":{"file_path":"%s"},"cwd":"%s"}' "$target" "$r10" \
    | SELFHEAL_REPAIR_ID="$REP_ID" bash "$WG" >/dev/null 2>&1; echo $?)
  psql -d selfheal -c "UPDATE repairs SET status='open' WHERE id=$REP_ID" >/dev/null 2>&1
  check "13d write-gate: closed repair id keeps no lease exit=$rc (want 2)" "$([ "$rc" = 2 ] && echo 0 || echo 1)"
  # --- 13e/13f: the SHADOW LANE's lease (selfheal-hook-shadow §4.6/C6) ------
  # A kind='hook' repair on the shadow lane writes its candidate BUNDLE and
  # the ONE battery that judges it — never the live hook, which the LANDING
  # check refuses. Both arms are DERIVED from $DECLARED, the DB's own value.
  HOOK_PATH=".claude/hooks/demo-gate.sh"
  psql -d selfheal -c "DELETE FROM repairs WHERE artifact_id IN (SELECT id FROM artifacts WHERE path='$HOOK_PATH')" >/dev/null 2>&1
  psql -d selfheal -c "DELETE FROM artifacts WHERE path='$HOOK_PATH'" >/dev/null 2>&1
  HOOK_ART=$(psql -d selfheal -tA -c \
    "INSERT INTO artifacts (path, world, kind) VALUES
     ('$HOOK_PATH', 'dev', 'hook') RETURNING id" | head -1)
  HOOK_REP=$(psql -d selfheal -tA -c \
    "INSERT INTO repairs (found_by, artifact_id, status, action, probe) VALUES
     ('checker', $HOOK_ART, 'open', 'battery-c shadow fixture',
      'cmd: true') RETURNING id" | head -1)
  cleanup_db() {
    psql -d selfheal -c "DELETE FROM repairs WHERE id=$REP_ID" >/dev/null 2>&1
    psql -d selfheal -c "DELETE FROM artifacts WHERE id=$ART_ID" >/dev/null 2>&1
    psql -d selfheal -c "DELETE FROM repairs WHERE id=$HOOK_REP" >/dev/null 2>&1
    psql -d selfheal -c "DELETE FROM artifacts WHERE id=$HOOK_ART" >/dev/null 2>&1
  }
  mkdir -p "$r10/tooling/selfheal/batteries"
  printf '{"version":1,"batteries":{"%s":{"battery":"battery-demo.sh","scenarios":1,"shadow":true}},"uncovered":[]}\n' \
    "$HOOK_PATH" > "$r10/tooling/selfheal/batteries/manifest.json"

  bundle="$r10/.claude/hooks/shadows/demo-gate/demo-gate.sh"
  mkdir -p "$(dirname "$bundle")"
  rc=$(printf '{"tool_input":{"file_path":"%s"},"cwd":"%s"}' "$bundle" "$r10" \
    | SELFHEAL_REPAIR_ID="$HOOK_REP" bash "$WG" >/dev/null 2>&1; echo $?)
  check "13e write-gate: a hook lease admits its shadow bundle exit=$rc (want 0)" \
    "$([ "$rc" = 0 ] && echo 0 || echo 1)"

  mine="$r10/tooling/selfheal/batteries/battery-demo.sh"
  rc_mine=$(printf '{"tool_input":{"file_path":"%s"},"cwd":"%s"}' "$mine" "$r10" \
    | SELFHEAL_REPAIR_ID="$HOOK_REP" bash "$WG" >/dev/null 2>&1; echo $?)
  theirs="$r10/tooling/selfheal/batteries/battery-gates.sh"
  rc_theirs=$(printf '{"tool_input":{"file_path":"%s"},"cwd":"%s"}' "$theirs" "$r10" \
    | SELFHEAL_REPAIR_ID="$HOOK_REP" bash "$WG" >/dev/null 2>&1; echo $?)
  [ "$rc_mine" = "0" ] && [ "$rc_theirs" = "2" ]
  check "13f write-gate: a hook lease admits ONLY its own battery exit=$rc_mine/$rc_theirs (want 0/2)" $?
else
  echo "SKIP  10-13f live selfheal DB absent"
fi

# ================================ watchman =====================================
WM="$HOOKS_DIR/config-change-watchman.sh"

# --- 14. broken sha-lib (Plan RED A) -> exit 2 now (was 0) -------------------
w14="$sandbox/wm14"; mkdir -p "$w14/.claude/hooks"; git init -q "$w14"
printf '{"a":1}\n' > "$w14/.claude/settings.json"
printf '#!/bin/bash\nexit 1\n' > "$w14/.claude/hooks/lib-config-sha.sh"
chmod +x "$w14/.claude/hooks/lib-config-sha.sh"
echo "deadbeef" > "$w14/.claude/approved-config.sha256"
rc=$(printf '{"source":"project_settings"}' \
  | CLAUDE_PROJECT_DIR="$w14" bash "$WM" >/dev/null 2>&1; echo $?)
check "14 watchman: broken sha-lib exit=$rc (want 2, fail-closed)" "$([ "$rc" = 2 ] && echo 0 || echo 1)"

# --- 14b. manifest present, sha-lib MISSING -> exit 2 (repair 49) ------------
# (deleting the checker is a stronger attack than crashing it)
w14b="$sandbox/wm14b"; mkdir -p "$w14b/.claude/hooks"; git init -q "$w14b"
printf '{"a":1}\n' > "$w14b/.claude/settings.json"
echo "deadbeef" > "$w14b/.claude/approved-config.sha256"
rc=$(printf '{"source":"project_settings"}' \
  | CLAUDE_PROJECT_DIR="$w14b" bash "$WM" >/dev/null 2>&1; echo $?)
check "14b watchman: sha-lib MISSING exit=$rc (want 2, fail-closed)" "$([ "$rc" = 2 ] && echo 0 || echo 1)"

# --- 15. match / tampered parity (battery-b §3) ------------------------------
w15="$sandbox/wm15"; mkdir -p "$w15/.claude/hooks"; git init -q "$w15"
printf '{"a":1}\n' > "$w15/.claude/settings.json"
printf '{"b":2}\n' > "$w15/.claude/settings.local.json"
printf '#!/bin/bash\nexit 0\n' > "$w15/.claude/hooks/some-hook.sh"
cp "$HOOKS_DIR/lib-config-sha.sh" "$w15/.claude/hooks/lib-config-sha.sh"
CLAUDE_PROJECT_DIR="$w15" bash "$w15/.claude/hooks/lib-config-sha.sh" \
  > "$w15/.claude/approved-config.sha256"
rc_ok=$(printf '{"source":"project_settings"}' \
  | CLAUDE_PROJECT_DIR="$w15" bash "$WM" >/dev/null 2>&1; echo $?)
printf '{"a":2}\n' > "$w15/.claude/settings.json"
rc_bad=$(printf '{"source":"project_settings"}' \
  | CLAUDE_PROJECT_DIR="$w15" bash "$WM" >/dev/null 2>&1; echo $?)
[ "$rc_ok" = "0" ] && [ "$rc_bad" = "2" ]
check "15 watchman: match/tampered exit=$rc_ok/$rc_bad (want 0/2)" $?

# ============================= harden-marker ===================================
HM="$HOOKS_DIR/require-harden-marker.sh"

# --- 16. broken jq (Plan RED E) -> exit 2 now --------------------------------
r16=$(new_repo hm16)
gated="$r16/.claude/skills/s/SKILL.md"; mkdir -p "$(dirname "$gated")"
noJqPath2="$sandbox/no-jq-bin2"
path_without "$noJqPath2" bash git grep sed basename dirname cat printf
rc=$(printf '{"tool_input":{"file_path":"%s"},"cwd":"%s"}' "$gated" "$r16" \
  | PATH="$noJqPath2" bash "$HM" >/dev/null 2>&1; echo $?)
check "16 harden-marker: jq missing exit=$rc (want 2, fail-closed)" "$([ "$rc" = 2 ] && echo 0 || echo 1)"

# --- 16b. TAG-PIN stale-marker-expiry: marker complete but >24h old ----------
# (repair 457) TAG-PIN pattern: if the candidate emits the tag, assert the NEW
# outcome; if it doesn't (the still-installed hook has no expiry logic), assert
# the OLD one. Green against BOTH the installed hook and the repaired candidate.
r16b=$(new_repo hm16b)
gated16b="$r16b/.claude/skills/s/SKILL.md"; mkdir -p "$(dirname "$gated16b")"
mkdir -p "$r16b/others/harden"
printf 'target: x\ndate: 2026-01-01\ndocs-fetch: https://example.test\nform: test — reason\n' \
  > "$r16b/others/harden/marker.md"
touch -d '25 hours ago' "$r16b/others/harden/marker.md"
out=$(printf '{"tool_input":{"file_path":"%s"},"cwd":"%s"}' "$gated16b" "$r16b" \
  | HOOK_SHADOW_EXEC=1 bash "$HM" 2>&1 1>/dev/null); rc=$?
if printf '%s' "$out" | grep -q 'HOOK_SHADOW_INTENDED: stale-marker-expiry'; then
  check "16b harden-marker: TAG-PIN stale marker (candidate) exit=$rc (want 2)" \
    "$([ "$rc" = 2 ] && echo 0 || echo 1)"
else
  check "16b harden-marker: TAG-PIN stale marker (installed) exit=$rc (want 0)" \
    "$([ "$rc" = 0 ] && echo 0 || echo 1)"
fi

# --- 16c. negative control: SAME complete marker, FRESH mtime -> tag absent -
r16c=$(new_repo hm16c)
gated16c="$r16c/.claude/skills/s/SKILL.md"; mkdir -p "$(dirname "$gated16c")"
mkdir -p "$r16c/others/harden"
printf 'target: x\ndate: 2026-01-01\ndocs-fetch: https://example.test\nform: test — reason\n' \
  > "$r16c/others/harden/marker.md"
out=$(printf '{"tool_input":{"file_path":"%s"},"cwd":"%s"}' "$gated16c" "$r16c" \
  | HOOK_SHADOW_EXEC=1 bash "$HM" 2>&1 1>/dev/null); rc=$?
tag_absent=1
printf '%s' "$out" | grep -q 'HOOK_SHADOW_INTENDED: stale-marker-expiry' && tag_absent=0
[ "$tag_absent" = 1 ] && [ "$rc" = 0 ]
check "16c harden-marker: negative control fresh marker, tag absent, exit=$rc (want 0)" $?

# --- 16d. TAG-PIN marker-bypass-wording: gated edit, marker fully absent ----
# (repair 457) NOT declared in shadow.json — the exit code (2) never moves, so
# this pin checks WORDING, not outcome: NEW wording when the tag fires, OLD
# wording when it doesn't. An undeclared exit-code move here stays killable.
r16d=$(new_repo hm16d)
gated16d="$r16d/.claude/skills/s/SKILL.md"; mkdir -p "$(dirname "$gated16d")"
out=$(printf '{"tool_input":{"file_path":"%s"},"cwd":"%s"}' "$gated16d" "$r16d" \
  | HOOK_SHADOW_EXEC=1 bash "$HM" 2>&1 1>/dev/null); rc=$?
if printf '%s' "$out" | grep -q 'HOOK_SHADOW_INTENDED: marker-bypass-wording'; then
  [ "$rc" = 2 ] && printf '%s' "$out" | grep -q 'CONTENT-FREE restructure'
  check "16d harden-marker: TAG-PIN bypass wording (candidate) exit=$rc, new wording" $?
else
  [ "$rc" = 2 ] && printf '%s' "$out" | grep -q 'create the marker manually, citing the authorization'
  check "16d harden-marker: TAG-PIN bypass wording (installed) exit=$rc, old wording" $?
fi

# --- 16e. negative control: marker present w/ docs-fetch, no form -> no tag -
r16e=$(new_repo hm16e)
gated16e="$r16e/.claude/skills/s/SKILL.md"; mkdir -p "$(dirname "$gated16e")"
mkdir -p "$r16e/others/harden"
printf 'target: x\ndate: 2026-01-01\ndocs-fetch: https://example.test\n' \
  > "$r16e/others/harden/marker.md"
out=$(printf '{"tool_input":{"file_path":"%s"},"cwd":"%s"}' "$gated16e" "$r16e" \
  | HOOK_SHADOW_EXEC=1 bash "$HM" 2>&1 1>/dev/null); rc=$?
tag_absent=1
printf '%s' "$out" | grep -q 'HOOK_SHADOW_INTENDED: marker-bypass-wording' && tag_absent=0
[ "$tag_absent" = 1 ] && [ "$rc" = 2 ] && printf '%s' "$out" | grep -q "no 'form:' line"
check "16e harden-marker: negative control missing-form branch, no bypass tag, exit=$rc" $?

# ============================== dev-ledger-gate ================================
DLG="$HOOKS_DIR/dev-ledger-gate.sh"

# --- 17. no jq (Plan RED C) -> exit 2 now ------------------------------------
r17=$(new_repo dlg17)
noJqPath3="$sandbox/no-jq-bin3"
path_without "$noJqPath3" bash git grep sed awk basename dirname cat printf
rc=$(printf '{"tool_input":{"command":"git commit -m x"},"cwd":"%s"}' "$r17" \
  | PATH="$noJqPath3" bash "$DLG" >/dev/null 2>&1; echo $?)
check "17 ledger-gate: jq missing exit=$rc (want 2, fail-closed)" "$([ "$rc" = 2 ] && echo 0 || echo 1)"

# --- 17b. dev-ledger-gate: lib-git-classify.sh MISSING -> exit 2 (repair 48) -
r17b=$(new_repo dlg17b)
mkdir -p "$r17b/docs/development"
printf '## Step ledger\n- [ ] Step 1: open\n' > "$r17b/docs/development/ledger.md"
git -C "$r17b" add -A
loneDLG="$sandbox/lone-dlg"; mkdir -p "$loneDLG"; cp "$DLG" "$loneDLG/"
rc=$(printf '{"tool_input":{"command":"git commit -m x"},"cwd":"%s"}' "$r17b" \
  | bash "$loneDLG/dev-ledger-gate.sh" >/dev/null 2>&1; echo $?)
check "17b ledger-gate: sourced lib missing exit=$rc (want 2, fail-closed)" "$([ "$rc" = 2 ] && echo 0 || echo 1)"

# --- 17c. commit-ledger-gate: lib-git-classify.sh MISSING -> exit 2 (repair 48)
CLG="$HOOKS_DIR/commit-ledger-gate.sh"
loneCLG="$sandbox/lone-clg"; mkdir -p "$loneCLG"; cp "$CLG" "$loneCLG/"
rc=$(printf '{"tool_input":{"command":"git commit -m x"},"cwd":"%s"}' "$r17b" \
  | LEDGER_GLOB='^docs/development/ledger\.md$' LEDGER_HEADING='Step ledger' \
    bash "$loneCLG/commit-ledger-gate.sh" >/dev/null 2>&1; echo $?)
check "17c commit-ledger-gate: sourced lib missing exit=$rc (want 2, fail-closed)" "$([ "$rc" = 2 ] && echo 0 || echo 1)"

# --- 18. ledger staged, a step without look-back -> exit 2 now --------------
r18=$(new_repo dlg18)
mkdir -p "$r18/docs/development"
printf '## Step ledger\n- [x] Step 1: DONE — evidence, no lookback line\n' \
  > "$r18/docs/development/ledger.md"
git -C "$r18" add -A
rc=$(printf '{"tool_input":{"command":"git commit -m x"},"cwd":"%s"}' "$r18" \
  | bash "$DLG" >/dev/null 2>&1; echo $?)
check "18 ledger-gate: step missing look-back exit=$rc (want 2)" "$([ "$rc" = 2 ] && echo 0 || echo 1)"

# --- 18b. TWO look-backs on step 1, NONE on step 2 -> exit 2 (repair 50) -----
# (total-count masking: duplicated look-back must not cover another step)
r18b=$(new_repo dlg18b)
mkdir -p "$r18b/docs/development"
printf '## Step ledger\n- [x] Step 1: DONE — evidence\n  look-back: checked A\n  look-back: checked B\n- [x] Step 2: DONE — evidence, no lookback here\n' \
  > "$r18b/docs/development/ledger.md"
git -C "$r18b" add -A
rc=$(printf '{"tool_input":{"command":"git commit -m x"},"cwd":"%s"}' "$r18b" \
  | bash "$DLG" >/dev/null 2>&1; echo $?)
check "18b ledger-gate: duplicated look-back masks a bare step exit=$rc (want 2)" "$([ "$rc" = 2 ] && echo 0 || echo 1)"

# --- 19. ledger staged, every step has look-back -> exit 0 -------------------
r19=$(new_repo dlg19)
mkdir -p "$r19/docs/development"
printf '## Step ledger\n- [x] Step 1: DONE — evidence\n  look-back: re-checked everything\n' \
  > "$r19/docs/development/ledger.md"
git -C "$r19" add -A
rc=$(printf '{"tool_input":{"command":"git commit -m x"},"cwd":"%s"}' "$r19" \
  | bash "$DLG" >/dev/null 2>&1; echo $?)
check "19 ledger-gate: every step has look-back exit=$rc (want 0)" "$([ "$rc" = 0 ] && echo 0 || echo 1)"

# --- 20. commit NOT staging the ledger -> exit 0 (look-back scoped) ---------
r20=$(new_repo dlg20)
mkdir -p "$r20/apps"; echo "x=1" > "$r20/apps/x.py"; git -C "$r20" add -A
rc=$(printf '{"tool_input":{"command":"git commit -m x"},"cwd":"%s"}' "$r20" \
  | bash "$DLG" >/dev/null 2>&1; echo $?)
check "20 ledger-gate: not staging ledger exit=$rc (want 0)" "$([ "$rc" = 0 ] && echo 0 || echo 1)"

# --- 21. stages ai/surfaces/x/CLAUDE.md, -m without brain-sync -> exit 2 ----
r21=$(new_repo dlg21)
mkdir -p "$r21/ai/surfaces/x"; printf '# Role\n' > "$r21/ai/surfaces/x/CLAUDE.md"
git -C "$r21" add -A
rc=$(printf '{"tool_input":{"command":"git commit -m x"},"cwd":"%s"}' "$r21" \
  | bash "$DLG" >/dev/null 2>&1; echo $?)
check "21 ledger-gate: brain file, no brain-sync exit=$rc (want 2)" "$([ "$rc" = 2 ] && echo 0 || echo 1)"

# --- 22. same with -m "… brain-sync: tone line" -> exit 0 -------------------
r22=$(new_repo dlg22)
mkdir -p "$r22/ai/surfaces/x"; printf '# Role\n' > "$r22/ai/surfaces/x/CLAUDE.md"
git -C "$r22" add -A
rc=$(printf '{"tool_input":{"command":"git commit -m \\"x brain-sync: tone line\\""},"cwd":"%s"}' "$r22" \
  | bash "$DLG" >/dev/null 2>&1; echo $?)
check "22 ledger-gate: brain file + brain-sync exit=$rc (want 0)" "$([ "$rc" = 0 ] && echo 0 || echo 1)"

# --- 22b. TAG-PIN brain-sync-message-from-file: token lives in the -F file ---
# (repair 1001) TAG-PIN pattern: if the candidate emits the tag, assert the NEW
# outcome; if it doesn't (the installed hook greps the COMMAND LINE), assert the
# OLD one. Green against BOTH the installed hook and the repaired candidate.
r22b=$(new_repo dlg22b)
mkdir -p "$r22b/ai/surfaces/x"; printf '# Role\n' > "$r22b/ai/surfaces/x/CLAUDE.md"
git -C "$r22b" add -A
printf 'long message body\n\nbrain-sync: tone line\n' > "$r22b/msg.txt"
out=$(printf '{"tool_input":{"command":"git commit -F msg.txt"},"cwd":"%s"}' "$r22b" \
  | HOOK_SHADOW_EXEC=1 bash "$DLG" 2>&1 1>/dev/null); rc=$?
if printf '%s' "$out" | grep -q 'HOOK_SHADOW_INTENDED: brain-sync-message-from-file'; then
  check "22b ledger-gate: TAG-PIN -F message carries the token (candidate) exit=$rc (want 0)" \
    "$([ "$rc" = 0 ] && echo 0 || echo 1)"
else
  check "22b ledger-gate: TAG-PIN -F message carries the token (installed) exit=$rc (want 2)" \
    "$([ "$rc" = 2 ] && echo 0 || echo 1)"
fi

# --- 22c. negative control: SAME -F form, file WITHOUT the token -> no tag ---
r22c=$(new_repo dlg22c)
mkdir -p "$r22c/ai/surfaces/x"; printf '# Role\n' > "$r22c/ai/surfaces/x/CLAUDE.md"
git -C "$r22c" add -A
printf 'long message body, no declaration\n' > "$r22c/msg.txt"
out=$(printf '{"tool_input":{"command":"git commit -F msg.txt"},"cwd":"%s"}' "$r22c" \
  | HOOK_SHADOW_EXEC=1 bash "$DLG" 2>&1 1>/dev/null); rc=$?
tag_absent=1
printf '%s' "$out" | grep -q 'HOOK_SHADOW_INTENDED: brain-sync-message-from-file' && tag_absent=0
[ "$tag_absent" = 1 ] && [ "$rc" = 2 ] && printf '%s' "$out" | grep -q 'the message has no'
check "22c ledger-gate: negative control -F file without the token, no tag, exit=$rc" $?

# --- 22d. TAG-PIN brain-sync-token-outside-message: token beside the message -
r22d=$(new_repo dlg22d)
mkdir -p "$r22d/ai/surfaces/x"; printf '# Role\n' > "$r22d/ai/surfaces/x/CLAUDE.md"
git -C "$r22d" add -A
out=$(printf '{"tool_input":{"command":"git commit -m \\"x\\" && echo brain-sync: done"},"cwd":"%s"}' "$r22d" \
  | HOOK_SHADOW_EXEC=1 bash "$DLG" 2>&1 1>/dev/null); rc=$?
if printf '%s' "$out" | grep -q 'HOOK_SHADOW_INTENDED: brain-sync-token-outside-message'; then
  check "22d ledger-gate: TAG-PIN token outside the message (candidate) exit=$rc (want 2)" \
    "$([ "$rc" = 2 ] && echo 0 || echo 1)"
else
  check "22d ledger-gate: TAG-PIN token outside the message (installed) exit=$rc (want 0)" \
    "$([ "$rc" = 0 ] && echo 0 || echo 1)"
fi

# --- 22e. negative control: the SAME token really inside the -m message -----
r22e=$(new_repo dlg22e)
mkdir -p "$r22e/ai/surfaces/x"; printf '# Role\n' > "$r22e/ai/surfaces/x/CLAUDE.md"
git -C "$r22e" add -A
out=$(printf '{"tool_input":{"command":"git commit -m \\"x brain-sync: tone line\\""},"cwd":"%s"}' "$r22e" \
  | HOOK_SHADOW_EXEC=1 bash "$DLG" 2>&1 1>/dev/null); rc=$?
tag_absent=1
printf '%s' "$out" | grep -q 'HOOK_SHADOW_INTENDED: brain-sync-token-outside-message' && tag_absent=0
[ "$tag_absent" = 1 ] && [ "$rc" = 0 ]
check "22e ledger-gate: negative control token inside -m, no tag, exit=$rc (want 0)" $?

# --- 22f. TAG-PIN brain-sync-message-unreadable: -F names a missing file -----
# NOT declared in shadow.json — the exit code (2) never moves, so this pin
# checks WORDING, not outcome: the fail-closed text must NAME the path tried and
# must not be reused from the no-token branch. An undeclared exit-code move here
# stays killable.
r22f=$(new_repo dlg22f)
mkdir -p "$r22f/ai/surfaces/x"; printf '# Role\n' > "$r22f/ai/surfaces/x/CLAUDE.md"
git -C "$r22f" add -A
out=$(printf '{"tool_input":{"command":"git commit -F missing.txt"},"cwd":"%s"}' "$r22f" \
  | HOOK_SHADOW_EXEC=1 bash "$DLG" 2>&1 1>/dev/null); rc=$?
if printf '%s' "$out" | grep -q 'HOOK_SHADOW_INTENDED: brain-sync-message-unreadable'; then
  [ "$rc" = 2 ] && printf '%s' "$out" | grep -q 'could not be read' \
    && printf '%s' "$out" | grep -q "$r22f/missing.txt"
  check "22f ledger-gate: TAG-PIN unreadable message (candidate) exit=$rc, names the path" $?
else
  [ "$rc" = 2 ] && printf '%s' "$out" | grep -q 'the message has no'
  check "22f ledger-gate: TAG-PIN unreadable message (installed) exit=$rc, old wording" $?
fi

# --- 22g. negative control: -F file that READS fine -> unreadable tag absent -
out=$(printf '{"tool_input":{"command":"git commit -F msg.txt"},"cwd":"%s"}' "$r22c" \
  | HOOK_SHADOW_EXEC=1 bash "$DLG" 2>&1 1>/dev/null); rc=$?
tag_absent=1
printf '%s' "$out" | grep -q 'HOOK_SHADOW_INTENDED: brain-sync-message-unreadable' && tag_absent=0
[ "$tag_absent" = 1 ] && [ "$rc" = 2 ] && printf '%s' "$out" | grep -q 'the message has no'
check "22g ledger-gate: negative control readable -F file, no unreadable tag, exit=$rc" $?

# ================================ session-start ================================
SS="$HOOKS_DIR/session-start.sh"

# --- 23. stub psql -> doors=? open=5 unreported-fixed=2, no pending line ----
# The hook now makes MORE than one query, so the stub answers by CONTENT:
# a stub that replied identically to every call would make the pending-run
# lookup return the numbers tuple and fake a pending report.
stubPath="$sandbox/stub-psql-bin"; mkdir -p "$stubPath"
for b in bash date; do p=$(command -v "$b" 2>/dev/null) && ln -sf "$p" "$stubPath/$b"; done
cat > "$stubPath/psql" <<'STUB'
#!/bin/bash
q="$*"
case "$q" in
  *report_pending_run*) printf '%s\n' "${STUB_PENDING:-}" ;;
  *"run_id="*)          printf '3|1|1|4\n' ;;
  *)                    printf '|5|2\n' ;;
esac
STUB
chmod +x "$stubPath/psql"
out=$(PATH="$stubPath" bash "$SS" 2>/dev/null)
grep -qx 'selfheal: doors=? open=5 unreported-fixed=2' <<<"$out" \
  && ! grep -q 'report pending' <<<"$out"
check "23 session-start: NULL-doors tuple parses, no pending line [$(grep '^selfheal:' <<<"$out" | head -1)]" $?

# --- 23b. the pending flag NAGS with numbers only (f5a §4.8) ----------------
out=$(PATH="$stubPath" STUB_PENDING=7 bash "$SS" 2>/dev/null)
grep -qx 'selfheal: run 7 report pending — done 3 failed 1 reverted 1 skipped 4' <<<"$out"
check "23b session-start: pending line [$(grep 'report pending' <<<"$out")]" $?

# --- 23c. the pending line carries NO free text (D27.3 injection law) -------
out=$(PATH="$stubPath" STUB_PENDING=7 bash "$SS" 2>/dev/null)
! grep -qE '^selfheal:.*[a-z]{4,} [a-z]{4,} [a-z]{4,} [a-z]{4,} [a-z]{4,}' \
  <<<"$(grep 'report pending' <<<"$out")"
check "23c session-start: pending line is numbers+enums only" $?

# --- 24. live DB parity (battery-b §2) --------------------------------------
if psql -d selfheal -tAc 'select 1' >/dev/null 2>&1; then
  out=$(bash "$SS" 2>/dev/null)
  grep -qE '^selfheal: doors=[a-z]+ open=[0-9]+ unreported-fixed=[0-9]+$' <<<"$out"
  check "24 session-start: live DB numbers line [$(grep '^selfheal:' <<<"$out")]" $?
else
  echo "SKIP  24 live selfheal DB absent"
fi

echo "---"
if [ "$fails" = "0" ]; then echo "battery-c: ALL PASS"; exit 0; fi
echo "battery-c: $fails FAIL"; exit 1
