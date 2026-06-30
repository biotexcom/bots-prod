#!/bin/bash
# Generic commit-gate (bundled, parameterized — copy verbatim, never hand-edit).
# Blocks `git commit` when a STAGED file matching $LEDGER_GLOB lacks a complete
# "## $LEDGER_HEADING" ledger (any '- [ ]' left = incomplete). Config via env, set
# in the settings.json registration: LEDGER_GLOB (ERE for staged paths), LEDGER_HEADING.
GLOB="${LEDGER_GLOB:?LEDGER_GLOB unset}"
HEAD="${LEDGER_HEADING:?LEDGER_HEADING unset}"
INPUT=$(cat)
CMD=$(printf '%s' "$INPUT" | jq -r '.tool_input.command // empty')
printf '%s' "$CMD" | grep -qE 'git[[:space:]]+commit' || exit 0
ROOT=$(git -C "$(printf '%s' "$INPUT" | jq -r '.cwd // "."')" rev-parse --show-toplevel 2>/dev/null) || exit 0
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
