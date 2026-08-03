#!/bin/bash
# PreToolUse(Bash) gate — block a Plan-stage commit unless the staged plan doc
# carries a COMPLETE `## Self-verify` block: no unchecked `- [ ]`, AND the
# always-required gates are present (OBSERVABILITY, ERROR-SURFACING, GROUND-TRUTH,
# plus CROSS-REFS + RED-FIXTURES, owner-authorized 2026-07-04: stale Task-N pointers
# and already-green "failing" fixtures survived a first self-verify pass; plus
# PATH-PIN + BLAST-GREP, owner-authorized retro P2 2026-07-04: unpinned paths and
# un-enumerated DI construction sites survived the same pass).
# plus REUSE-CATALOG, owner-authorized 2026-07-08 (dry design §4.8 — Plan catalog-check gate).
# exit 2 is the only mechanism immune to the git-commit allow-list bypass.
REQUIRED_GATES="OBSERVABILITY ERROR-SURFACING GROUND-TRUTH CROSS-REFS RED-FIXTURES PATH-PIN BLAST-GREP REUSE-CATALOG"
INPUT=$(cat)
CMD=$(printf '%s' "$INPUT" | jq -r '.tool_input.command // empty')
# Shared classifier (repair 366/split-245a): quote/heredoc stripping + command-initial
# anchoring live in the lib, not here (repair-48 pattern — fail closed if it's missing/broken).
. "$(dirname "$0")/lib-git-classify.sh"
declare -F is_git_commit >/dev/null \
  || { echo "BLOCKED - require-selfverify: lib-git-classify.sh missing/broken (fail-closed, repair 48)" >&2; exit 2; }
# `git -C <dir> commit` counts as a commit too, and ROOT follows the -C target (retro P1,
# owner-applied 2026-07-12: a worktree commit otherwise resolved ROOT from the session cwd,
# read the WRONG index — no staged plans there — and passed silently).
is_git_commit "$CMD" || exit 0      # only commits

CD=$(printf '%s' "$CMD" | grep -oE '(^|[;&|[:space:]])git[[:space:]]+-C[[:space:]]+[^[:space:];&|]+' | head -1 | awk '{print $NF}' | sed -e "s/^['\"]//" -e "s/['\"]\$//")
ROOT=$(git -C "${CD:-$(printf '%s' "$INPUT" | jq -r '.cwd // "."')}" rev-parse --show-toplevel 2>/dev/null) || exit 0

# Bypass guard (retro P3, owner-authorized 2026-07-04; extended to design docs 2026-07-09):
# a combined `git add … && git commit` (or `git commit -a…`) stages the doc AFTER this hook
# reads --cached → the gate sees nothing. If any plan OR design doc is dirty/untracked while
# the command both stages and commits, force separate calls so the staged docs are inspectable.
if printf '%s' "$CMD" | grep -qE '(^|[;&|])[[:space:]]*git([[:space:]]+-C[[:space:]]+[^[:space:]]+)?[[:space:]]+(add|commit[[:space:]]+-[A-Za-z]*a)'; then
  DIRTY_PLANS=$( { git -C "$ROOT" diff --name-only; git -C "$ROOT" ls-files --others --exclude-standard; } 2>/dev/null \
        | grep -E '^docs/development/plans/.+\.md$' | grep -vE '\-(design|archive)\.md$' || true)
  # untracked (would-be-added) design docs also hide from the reuse-verdict gate below
  DIRTY_DESIGNS=$(git -C "$ROOT" ls-files --others --exclude-standard 2>/dev/null \
        | grep -E '^docs/development/plans/.+-design\.md$' || true)
  if [ -n "$DIRTY_PLANS$DIRTY_DESIGNS" ]; then
    {
      echo "BLOCKED — combined stage+commit hides plan/design docs from this gate."
      echo "Stage (git add) and commit in SEPARATE Bash calls so the staged docs can be inspected. Dirty docs:"
      echo "$DIRTY_PLANS"
      echo "$DIRTY_DESIGNS"
    } >&2
    exit 2
  fi
fi

# Reuse-verdict gate (owner-authorized 2026-07-09, closes the unenforced dev-design reuse gate):
# a NEWLY ADDED design doc must carry a literal 'Reuse verdict:' line (dev-design §3 —
# extend existing X / compose X+Y / build new + the ladder rung). Modified older designs are
# exempt (--diff-filter=A) so a later phase can touch a shared multi-phase design without
# retrofitting the line.
NEW_DESIGNS=$(git -C "$ROOT" diff --cached --name-only --diff-filter=A 2>/dev/null \
        | grep -E '^docs/development/plans/.+-design\.md$' || true)
while IFS= read -r f; do
  [ -z "$f" ] && continue
  BLOB=$(git -C "$ROOT" show ":$f" 2>/dev/null) || continue
  # (1) R4 verdict floor — the line must exist, be line-anchored (the 2026-07-04
  #     string-literal rake: indented/quoted verdict-like text no longer satisfies),
  #     and name >=1 backticked catalog key OR the honest build-new hatch.
  VERDICT_LINE=$(printf '%s\n' "$BLOB" | grep -m1 -E '^\*{0,2}Reuse verdict:' || true)
  if [ -z "$VERDICT_LINE" ]; then
    {
      echo "BLOCKED — new design doc '$f' has no 'Reuse verdict:' line."
      echo "dev-design §3 reuse gate: invoke the dry skill + docs/system/dry-registry.md, then state"
      echo "'Reuse verdict: extend <X> / compose <X+Y> / build new (ladder rung — why)' in the design."
    } >&2
    exit 2
  fi
  if ! printf '%s' "$VERDICT_LINE" | grep -qE '`[^`]+`|build new \(no catalog neighbour'; then
    {
      echo "BLOCKED — '$f' Reuse verdict names no catalog key."
      echo "R4 floor: cite >=1 concrete key in backticks (an index symbol / a registry module / a card)"
      echo "OR the honest hatch: 'build new (no catalog neighbour — <why>)'."
    } >&2
    exit 2
  fi
  # (2) R2 probe-report gate — a non-empty '## New components/concepts' section.
  SECTION=$(printf '%s\n' "$BLOB" | awk '/^## New components\/concepts/{i=1;next} i&&/^## /{i=0} i{print}')
  if ! printf '%s' "$SECTION" | grep -qE '[^[:space:]]'; then
    {
      echo "BLOCKED — '$f' is missing a non-empty '## New components/concepts' section."
      echo "R2: list the design's new components/concepts and paste the reuse-probe report under it"
      echo "(tooling/dry/probe/reuse_probe.py). 'Nothing found' output is a valid report."
    } >&2
    exit 2
  fi
done <<EOF
$NEW_DESIGNS
EOF

# plan docs staged for THIS commit, excluding *-design.md (designs have no plan gate)
# and *-archive.md (frozen reference docs — no Self-verify block to maintain)
PLANS=$(git -C "$ROOT" diff --cached --name-only 2>/dev/null \
        | grep -E '^docs/development/plans/.+\.md$' | grep -vE '\-(design|archive)\.md$' || true)
[ -z "$PLANS" ] && exit 0      # not a Plan-stage commit → allow

PROBLEMS=""
while IFS= read -r f; do
  [ -z "$f" ] && continue
  BLOB=$(git -C "$ROOT" show ":$f" 2>/dev/null) || continue          # the STAGED version
  if ! printf '%s' "$BLOB" | grep -qE '^## *[0-9.]* *Self-verify'; then
    PROBLEMS="${PROBLEMS}
  - ${f}: missing '## Self-verify' block"
    continue
  fi
  # scope the unchecked-box scan to the Self-verify section only
  SECTION=$(printf '%s\n' "$BLOB" | awk '/^## *[0-9.]* *Self-verify/{i=1;print;next} i&&/^## /{i=0} i{print}')
  if printf '%s' "$SECTION" | grep -qE '^[[:space:]]*- \[ \]'; then
    PROBLEMS="${PROBLEMS}
  - ${f}: Self-verify still has unchecked '- [ ]' items"
  fi
  # the always-required gates (REQUIRED_GATES — eight as of 2026-07-08) must be PRESENT
  # (not just complete) — a plan that omits them would otherwise pass the unchecked-box scan.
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
