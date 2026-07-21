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
  REP_ID=$(psql -d selfheal -tA -c \
    "INSERT INTO repairs (found_by, artifact_id, status) VALUES
     ('checker', $ART_ID, 'open') RETURNING id" | head -1)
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
else
  echo "SKIP  10-13c live selfheal DB absent"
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

# --- 15. match / tampered parity (battery-b §3) ------------------------------
w15="$sandbox/wm15"; mkdir -p "$w15/.claude/hooks"; git init -q "$w15"
printf '{"a":1}\n' > "$w15/.claude/settings.json"
printf '{"b":2}\n' > "$w15/.claude/settings.local.json"
printf '#!/bin/bash\nexit 0\n' > "$w15/.claude/hooks/some-hook.sh"
cp "$root/.claude/hooks/lib-config-sha.sh" "$w15/.claude/hooks/lib-config-sha.sh"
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

# ============================== dev-ledger-gate ================================
DLG="$HOOKS_DIR/dev-ledger-gate.sh"

# --- 17. no jq (Plan RED C) -> exit 2 now ------------------------------------
r17=$(new_repo dlg17)
noJqPath3="$sandbox/no-jq-bin3"
path_without "$noJqPath3" bash git grep sed awk basename dirname cat printf
rc=$(printf '{"tool_input":{"command":"git commit -m x"},"cwd":"%s"}' "$r17" \
  | PATH="$noJqPath3" bash "$DLG" >/dev/null 2>&1; echo $?)
check "17 ledger-gate: jq missing exit=$rc (want 2, fail-closed)" "$([ "$rc" = 2 ] && echo 0 || echo 1)"

# --- 18. ledger staged, a step without look-back -> exit 2 now --------------
r18=$(new_repo dlg18)
mkdir -p "$r18/docs/development"
printf '## Step ledger\n- [x] Step 1: DONE — evidence, no lookback line\n' \
  > "$r18/docs/development/ledger.md"
git -C "$r18" add -A
rc=$(printf '{"tool_input":{"command":"git commit -m x"},"cwd":"%s"}' "$r18" \
  | bash "$DLG" >/dev/null 2>&1; echo $?)
check "18 ledger-gate: step missing look-back exit=$rc (want 2)" "$([ "$rc" = 2 ] && echo 0 || echo 1)"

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

# ================================ session-start ================================
SS="$HOOKS_DIR/session-start.sh"

# --- 23. stub psql printing '|5|2' -> doors=? open=5 unreviewed-fixed=2 -----
stubPath="$sandbox/stub-psql-bin"; mkdir -p "$stubPath"
for b in bash date; do p=$(command -v "$b" 2>/dev/null) && ln -sf "$p" "$stubPath/$b"; done
cat > "$stubPath/psql" <<'STUB'
#!/bin/bash
printf '|5|2\n'
STUB
chmod +x "$stubPath/psql"
out=$(PATH="$stubPath" bash "$SS" 2>/dev/null)
grep -qx 'selfheal: doors=? open=5 unreviewed-fixed=2' <<<"$out"
check "23 session-start: NULL-doors tuple parses correctly [$(grep '^selfheal:' <<<"$out")]" $?

# --- 24. live DB parity (battery-b §2) --------------------------------------
if psql -d selfheal -tAc 'select 1' >/dev/null 2>&1; then
  out=$(bash "$SS" 2>/dev/null)
  grep -qE '^selfheal: doors=[a-z]+ open=[0-9]+ unreviewed-fixed=[0-9]+$' <<<"$out"
  check "24 session-start: live DB numbers line [$(grep '^selfheal:' <<<"$out")]" $?
else
  echo "SKIP  24 live selfheal DB absent"
fi

echo "---"
if [ "$fails" = "0" ]; then echo "battery-c: ALL PASS"; exit 0; fi
echo "battery-c: $fails FAIL"; exit 1
