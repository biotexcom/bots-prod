#!/bin/bash
# Generic commit-gate (bundled, parameterized — copy verbatim, never hand-edit).
# installed beside lib-git-classify.sh — the source line below requires it.
# Blocks `git commit` when a STAGED file matching $LEDGER_GLOB lacks a complete
# "## $LEDGER_HEADING" ledger (any '- [ ]' left = incomplete). Config via env, set
# in the settings.json registration: LEDGER_GLOB (ERE for staged paths), LEDGER_HEADING.
# Fail-closed (repair-31 law): jq/git tooling failure blocks; a non-commit or a commit
# staging no matching file passes untouched.
GLOB="${LEDGER_GLOB:?LEDGER_GLOB unset}"
HEAD="${LEDGER_HEADING:?LEDGER_HEADING unset}"
command -v jq >/dev/null 2>&1 \
  || { echo "BLOCKED - ledger gate: jq unavailable (fail-closed)" >&2; exit 2; }
INPUT=$(cat)
. "$(dirname "$0")/lib-git-classify.sh"
declare -F is_git_commit >/dev/null \
  || { echo "BLOCKED - ledger gate: lib-git-classify.sh missing/broken (fail-closed, repair 48)" >&2; exit 2; }
CMD=$(printf '%s' "$INPUT" | jq -r '.tool_input.command // empty') \
  || { echo "BLOCKED - ledger gate: cannot parse hook input (fail-closed)" >&2; exit 2; }
is_git_commit "$CMD" || exit 0
ROOT=$(git -C "$(printf '%s' "$INPUT" | jq -r '.cwd // "."')" rev-parse --show-toplevel 2>/dev/null) \
  || { echo "BLOCKED - ledger gate: not a git repo (fail-closed)" >&2; exit 2; }
FILES=$(git -C "$ROOT" diff --cached --name-only 2>/dev/null | grep -E "$GLOB" || true)
[ -z "$FILES" ] && exit 0
probs=""
while IFS= read -r f; do
  [ -z "$f" ] && continue
  blob=$(git -C "$ROOT" show ":$f" 2>/dev/null) || continue
  if ! printf '%s' "$blob" | grep -qF "## $HEAD"; then probs="$probs $f:no-ledger"; continue; fi
  sec=$(printf '%s\n' "$blob" | awk -v h="## $HEAD" 'index($0,h)==1{i=1;print;next} i&&/^## /{i=0} i{print}')
  printf '%s' "$sec" | grep -qE '^[[:space:]]*- \[ \]' && probs="$probs $f:unchecked"
done <<EOF
$FILES
EOF
[ -z "$probs" ] && exit 0
echo "BLOCKED — incomplete ledger ($probs). Fill every step (DONE+evidence / SKIP+reason), git add, re-run the same commit." >&2
exit 2
