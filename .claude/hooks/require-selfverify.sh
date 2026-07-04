#!/bin/bash
# PreToolUse(Bash) gate — block a Plan-stage commit unless the staged plan doc
# carries a COMPLETE `## Self-verify` block: no unchecked `- [ ]`, AND the six
# always-required gates are present (OBSERVABILITY, ERROR-SURFACING, GROUND-TRUTH,
# GEMINI-REVIEW — recorded as either `- [x] … ran …` or `- [skip] … SKIPPED
# — <reason>`, so the cross-vendor run is a conscious, recorded ran/skip decision —
# plus CROSS-REFS + RED-FIXTURES, owner-authorized 2026-07-04: stale Task-N pointers
# and already-green "failing" fixtures survived a first self-verify pass; plus
# PATH-PIN + BLAST-GREP, owner-authorized retro P2 2026-07-04: unpinned paths and
# un-enumerated DI construction sites survived the same pass).
# exit 2 is the only mechanism immune to the git-commit allow-list bypass.
REQUIRED_GATES="OBSERVABILITY ERROR-SURFACING GROUND-TRUTH GEMINI-REVIEW CROSS-REFS RED-FIXTURES PATH-PIN BLAST-GREP"
INPUT=$(cat)
CMD=$(printf '%s' "$INPUT" | jq -r '.tool_input.command // empty')
printf '%s' "$CMD" | grep -qE 'git[[:space:]]+commit' || exit 0      # only commits

ROOT=$(git -C "$(printf '%s' "$INPUT" | jq -r '.cwd // "."')" rev-parse --show-toplevel 2>/dev/null) || exit 0

# Bypass guard (retro P3, owner-authorized 2026-07-04): a combined `git add … && git commit`
# (or `git commit -a…`) stages the plan AFTER this hook reads --cached → the gate sees
# nothing. If any plan doc is dirty/untracked while the command both stages and commits,
# force separate calls so the staged plan is inspectable.
if printf '%s' "$CMD" | grep -qE 'git[[:space:]]+add|git[[:space:]]+commit[[:space:]]+-[A-Za-z]*a'; then
  DIRTY_PLANS=$( { git -C "$ROOT" diff --name-only; git -C "$ROOT" ls-files --others --exclude-standard; } 2>/dev/null \
        | grep -E '^docs/development/plans/.+\.md$' | grep -vE '\-(design|archive)\.md$' || true)
  if [ -n "$DIRTY_PLANS" ]; then
    {
      echo "BLOCKED — combined stage+commit hides plan docs from this gate."
      echo "Stage (git add) and commit in SEPARATE Bash calls so the staged plan can be inspected. Dirty plans:"
      echo "$DIRTY_PLANS"
    } >&2
    exit 2
  fi
fi

# plan docs staged for THIS commit, excluding *-design.md (designs have no plan gate)
# and *-archive.md (frozen reference docs — no Self-verify block to maintain)
PLANS=$(git -C "$ROOT" diff --cached --name-only 2>/dev/null \
        | grep -E '^docs/development/plans/.+\.md$' | grep -vE '\-(design|archive)\.md$' || true)
[ -z "$PLANS" ] && exit 0      # not a Plan-stage commit → allow

PROBLEMS=""
while IFS= read -r f; do
  [ -z "$f" ] && continue
  BLOB=$(git -C "$ROOT" show ":$f" 2>/dev/null) || continue          # the STAGED version
  if ! printf '%s' "$BLOB" | grep -q '^## Self-verify'; then
    PROBLEMS="${PROBLEMS}
  - ${f}: missing '## Self-verify' block"
    continue
  fi
  # scope the unchecked-box scan to the Self-verify section only
  SECTION=$(printf '%s\n' "$BLOB" | awk '/^## Self-verify/{i=1;print;next} i&&/^## /{i=0} i{print}')
  if printf '%s' "$SECTION" | grep -qE '^[[:space:]]*- \[ \]'; then
    PROBLEMS="${PROBLEMS}
  - ${f}: Self-verify still has unchecked '- [ ]' items"
  fi
  # the three always-required gates must be PRESENT (not just complete) — a plan
  # that omits them entirely would otherwise pass the unchecked-box scan.
  for kw in $REQUIRED_GATES; do
    printf '%s' "$SECTION" | grep -q "$kw" || PROBLEMS="${PROBLEMS}
  - ${f}: Self-verify missing required gate '${kw}'"
  done
done <<EOF
$PLANS
EOF

[ -z "$PROBLEMS" ] && exit 0      # gate satisfied → allow silently
{
  echo "BLOCKED — Plan commit without a complete Self-verify gate:"
  echo "$PROBLEMS"
  echo
  echo "This is an AUTOMATED QUALITY GATE, not a user denial. Continue autonomously:"
  echo "1. Run dev-plan §6 — one todo per checklist item."
  echo "2. Fix every finding; write the '## Self-verify (gate — Plan)' block into the plan."
  echo "3. git add the plan and re-run the exact same commit."
} >&2
exit 2
