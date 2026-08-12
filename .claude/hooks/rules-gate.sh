#!/bin/bash
# rules-gate (selfheal f2, D18/§3-J): opens the rules door. A commit that ADDS
# an absolute promise (MUST/NEVER/ALWAYS/FORBIDDEN/MANDATORY, uppercase whole
# words) to .claude/rules/*.md must CARRY its guard: stage a tests/**.py or
# .claude/hooks/*.sh change in the same commit, or the promise LINE itself
# cites an EXISTING guard file (repair 51: whole-file citations don't count). It also blocks deleting a tests file a rule still cites
# (guard-strip). f5: the gate ALSO covers the root CLAUDE.md - the same
# promise-carries-its-guard law, so the CLAUDE.md door can open (D18).
# Honest ceiling: presence only — GREEN-ness of the guard is the
# verifier's job, not checkable in a 5s hook.
# Fail-closed (repair-31 law): jq/git tooling failure blocks; a non-commit or
# a commit staging no rule file passes untouched.
# hook-shadow dispatch (selfheal-hook-shadow; drift-locked — do not edit)
_hook_shadow_name=${0##*/}; _hook_shadow_name=${_hook_shadow_name%.sh}
if [ -z "${HOOK_SHADOW_INNER:-}${HOOK_SHADOW_SKIP:-}" ] \
   && [ -d "${0%/*}/shadows/$_hook_shadow_name" ]; then
  . "${0%/*}/lib-hook-shadow.sh" 2>/dev/null && hook_shadow_dispatch "$0" || true
fi
command -v jq >/dev/null 2>&1 \
  || { echo "BLOCKED - rules-gate: jq unavailable (fail-closed)" >&2; exit 2; }
INPUT=$(cat)
. "$(dirname "$0")/lib-git-classify.sh"
declare -F is_git_commit >/dev/null \
  || { echo "BLOCKED - rules-gate: lib-git-classify.sh missing/broken (fail-closed, repair 48)" >&2; exit 2; }
CMD=$(printf '%s' "$INPUT" | jq -r '.tool_input.command // empty') \
  || { echo "BLOCKED - rules-gate: cannot parse hook input (fail-closed)" >&2; exit 2; }
is_git_commit "$CMD" || exit 0
CWD=$(printf '%s' "$INPUT" | jq -r '.cwd // "."')
ROOT=$(git -C "$CWD" rev-parse --show-toplevel 2>/dev/null) \
  || { echo "BLOCKED - rules-gate: not a git repo (fail-closed)" >&2; exit 2; }
STAGED=$(git -C "$ROOT" diff --cached --name-only 2>/dev/null) \
  || { echo "BLOCKED - rules-gate: git diff failed (fail-closed)" >&2; exit 2; }
RULES=$(printf '%s\n' "$STAGED" | grep -E '^(\.claude/rules/.+\.md|CLAUDE\.md)$' || true)
DELETED=$(git -C "$ROOT" diff --cached --name-only --diff-filter=D 2>/dev/null \
  | grep -E '^tests/.+\.py$' || true)
while IFS= read -r f; do
  [ -n "$f" ] || continue
  base=$(basename "$f")
  if grep -rql -- "$base" "$ROOT/.claude/rules/" "$ROOT/CLAUDE.md" 2>/dev/null; then
    { echo "BLOCKED - rules-gate: commit deletes guard test '$f' still cited by"
      echo "a rule. Repoint or retire the citing rule in the SAME commit."; } >&2
    exit 2
  fi
done <<< "$DELETED"
[ -z "$RULES" ] && exit 0
GUARD_STAGED=$(printf '%s\n' "$STAGED" \
  | grep -E '^(tests/.+\.py|\.claude/hooks/.+\.sh)$' || true)
while IFS= read -r f; do
  [ -n "$f" ] || continue
  ADDED=$(git -C "$ROOT" diff --cached -U0 -- "$f" | grep -E '^\+[^+]' || true)
  PROMISES=$(printf '%s' "$ADDED" \
    | grep -wE 'MUST|NEVER|ALWAYS|FORBIDDEN|MANDATORY' || true)
  [ -n "$PROMISES" ] || continue
  [ -n "$GUARD_STAGED" ] && continue
  # repair 51: citations count only on the promise lines themselves - an
  # unrelated added line elsewhere in the file naming a guard must not
  # launder an unguarded promise through.
  CITED=$(printf '%s' "$PROMISES" \
    | grep -oE 'tests/[A-Za-z0-9_/.-]+\.py|[A-Za-z0-9._-]+\.sh' || true)
  FOUND=""
  while IFS= read -r c; do
    [ -n "$c" ] || continue
    if [ -f "$ROOT/$c" ] || [ -f "$ROOT/.claude/hooks/$c" ]; then FOUND=1; fi
  done <<< "$CITED"
  [ -n "$FOUND" ] && continue
  { echo "BLOCKED - rules-gate: '$f' adds an absolute promise (MUST/NEVER/"
    echo "ALWAYS/FORBIDDEN/MANDATORY) with no guard: stage its drift-lock test"
    echo "or hook in this commit, or cite an existing guard file ON the promise"
    echo "line - or reword the promise into guidance (rules.md recipe)."; } >&2
  exit 2
done <<< "$RULES"
exit 0
