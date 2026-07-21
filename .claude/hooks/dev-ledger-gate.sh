#!/bin/bash
# Dev-cycle ledger gate. Each dev-* stage (design/execute/post-work) writes its per-step
# ledger to `docs/development/ledger.md` (heading `## Step ledger`) and stages it in the stage's
# finish commit; this blocks that commit until the ledger is complete (no `- [ ]` left).
# Extra check (retro P5, owner-authorized 2026-07-04): a commit that DELETES plan/hand-off docs
# must carry `citation-sweep` evidence in the staged ledger — dev-post-work §9 greps every doomed
# filename repo-wide and repoints hits BEFORE deleting; without recorded evidence the sweep is
# presumed skipped. Then delegate to the generic pre-tested commit-ledger-gate.sh.
INPUT=$(cat)
CMD=$(printf '%s' "$INPUT" | jq -r '.tool_input.command // empty')
if printf '%s' "$CMD" | grep -qE 'git[[:space:]]+commit'; then
  ROOT=$(git -C "$(printf '%s' "$INPUT" | jq -r '.cwd // "."')" rev-parse --show-toplevel 2>/dev/null)
  if [ -n "$ROOT" ]; then
    DELETED=$(git -C "$ROOT" diff --cached --name-only --diff-filter=D 2>/dev/null \
              | grep -E '^docs/development/(plans|handoff)/.+\.md$' || true)
    if [ -n "$DELETED" ]; then
      LEDGER=$(git -C "$ROOT" show :docs/development/ledger.md 2>/dev/null || true)
      if ! printf '%s' "$LEDGER" | grep -qi 'citation-sweep'; then
        {
          echo "BLOCKED — this commit deletes plan/hand-off docs, but the staged ledger has no 'citation-sweep' evidence."
          echo "dev-post-work §9: grep each doomed filename across docs/ .claude/ ai/ apps/ libs/, repoint every hit,"
          echo "then record it in the Step 9 ledger line as 'citation-sweep: <files> → <hits repointed>'. Doomed docs:"
          echo "$DELETED"
        } >&2
        exit 2
      fi
    fi
    # NOT-DONE gate (owner-authorized 2026-07-05): every added/modified hand-off must carry the
    # honest '## NOT DONE / residual' section (dev-hand-off §Integrity). Deletions are exempt
    # (diff-filter=AM) — they are covered by the citation-sweep check above.
    CHANGED=$(git -C "$ROOT" diff --cached --name-only --diff-filter=AM 2>/dev/null \
              | grep -E '^docs/development/handoff/.+\.md$' || true)
    while IFS= read -r F; do
      [ -n "$F" ] || continue
      if ! git -C "$ROOT" show ":$F" 2>/dev/null | grep -qE '^## NOT DONE / residual'; then
        {
          echo "BLOCKED — hand-off '$F' has no '## NOT DONE / residual' section."
          echo "dev-hand-off §Integrity: list what was NOT done / not verified, or 'none — honestly'."
          echo "Add the section, restage, recommit."
        } >&2
        exit 2
      fi
      # Self-review gate (selfheal f1, design D3): the stage closes with a fresh-eyes pass —
      # what did I miss · what did I do twice · what could be simpler · where did time leak.
      # The section must exist AND carry content (an empty heading is not a review).
      FILLED=$(git -C "$ROOT" show ":$F" 2>/dev/null \
               | awk '/^## Self-review/{f=1;next} /^## /{f=0} f' \
               | grep -c '[^[:space:]]')
      if [ "$FILLED" = "0" ]; then
        {
          echo "BLOCKED — hand-off '$F' has no non-empty '## Self-review' section."
          echo "dev-hand-off: run the D3 ruler §9 pass (what did I miss · what did I do twice ·"
          echo "what could be simpler · where did time leak) and record >=1 finding, or"
          echo "'clean pass — <what was checked>'. Add the section, restage, recommit."
        } >&2
        exit 2
      fi
      # Self-review gate (selfheal f1, design D3): the stage closes with a fresh-eyes pass —
      # what did I miss · what did I do twice · what could be simpler · where did time leak.
      # The section must exist AND carry content (an empty heading is not a review).
      FILLED=$(git -C "$ROOT" show ":$F" 2>/dev/null \
               | awk '/^## Self-review/{f=1;next} /^## /{f=0} f' \
               | grep -c '[^[:space:]]')
      if [ "$FILLED" = "0" ]; then
        {
          echo "BLOCKED — hand-off '$F' has no non-empty '## Self-review' section."
          echo "dev-hand-off: run the D3 ruler §9 pass (what did I miss · what did I do twice ·"
          echo "what could be simpler · where did time leak) and record >=1 finding, or"
          echo "'clean pass — <what was checked>'. Add the section, restage, recommit."
        } >&2
        exit 2
      fi
    done <<< "$CHANGED"
  fi
fi
export LEDGER_GLOB='^docs/development/ledger\.md$'
export LEDGER_HEADING='Step ledger'
printf '%s' "$INPUT" | "$(dirname "$0")/commit-ledger-gate.sh"
exit $?
