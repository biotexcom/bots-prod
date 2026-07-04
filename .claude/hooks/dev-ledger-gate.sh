#!/bin/bash
# Dev-cycle ledger gate. Each dev-* stage (design/execute/post-work) writes its per-step
# ledger to `docs/development/ledger.md` (heading `## Step ledger`) and stages it in the stage's
# finish commit; this blocks that commit until the ledger is complete (no `- [ ]` left).
# Extra check (retro P5, owner-authorized 2026-07-04): a commit that DELETES plan/hand-off docs
# must carry `citation-sweep` evidence in the staged ledger — dev-post-work §8 greps every doomed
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
          echo "dev-post-work §8: grep each doomed filename across docs/ .claude/ ai/ apps/ libs/, repoint every hit,"
          echo "then record it in the Step 8 ledger line as 'citation-sweep: <files> → <hits repointed>'. Doomed docs:"
          echo "$DELETED"
        } >&2
        exit 2
      fi
    fi
  fi
fi
export LEDGER_GLOB='^docs/development/ledger\.md$'
export LEDGER_HEADING='Step ledger'
printf '%s' "$INPUT" | "$(dirname "$0")/commit-ledger-gate.sh"
exit $?
